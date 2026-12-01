"""Exercise real API and sampler refresh paths with synthetic OAuth responses."""
import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock, patch

import httpx
import pytest
from sqlalchemy.orm import Session

from app.core import config
from app.core.security import generate_key, encrypt_secret, decrypt_secret
from app.models import EsiToken
from app.services import esi_refresh, journey_worker, undocked
from .test_local_scan import env
from .test_journey import trip, enable
from .test_notification_delivery import alerts, create_rule, tracker
from .test_esi_refresh import linked


@pytest.mark.parametrize('kind', ['journey', 'undocked'])
@pytest.mark.parametrize('first', ['sync', 'sampler'])
def test_sampler_and_sync_wait_and_read_the_saved_rotation(request, monkeypatch, kind, first):
    e = request.getfixturevalue('trip' if kind == 'journey' else 'alerts')
    if kind == 'journey':
        row = enable(e)
        sampler = journey_worker
        fetch = AsyncMock(return_value=(None, 60))
    else:
        create_rule(e)
        row = tracker(e)
        sampler = undocked
        fetch = AsyncMock(return_value={'state': 'docked', 'delay': 60})
    key = generate_key()
    e.token.encrypted_refresh_token = encrypt_secret('original', key)
    e.db.commit()
    settings = SimpleNamespace(token_encryption_key=key, eve_sso_client_id='synthetic', eve_sso_client_secret='synthetic')
    monkeypatch.setattr(config, 'get_settings', lambda: settings)
    monkeypatch.setattr(esi_refresh, 'get_settings', lambda: settings)
    submitted = []

    async def run():
        entered, release = asyncio.Event(), asyncio.Event()
        async def post(*args, **kwargs):
            submitted.append(kwargs['data']['refresh_token'])
            number = len(submitted)
            if number == 1:
                entered.set()
                await release.wait()
            return httpx.Response(200, request=httpx.Request('POST', args[0]), json={
                'access_token': f'access-{number}', 'refresh_token': f'rotation-{number}', 'expires_in': 1200})
        context = AsyncMock()
        context.__aenter__.return_value = SimpleNamespace(post=post)
        with e.factory() as caller, patch.object(httpx, 'AsyncClient', return_value=context):
            token = caller.get(EsiToken, e.token.id)
            async def sync():
                return await esi_refresh.refresh_access_token(token)
            async def poll():
                return await sampler.poll(row.id, e.factory, fetch)
            one = asyncio.create_task(sync() if first == 'sync' else poll())
            try:
                await asyncio.wait_for(entered.wait(), 2)
                two = asyncio.create_task(poll() if first == 'sync' else sync())
                await asyncio.sleep(.08)
                assert len(submitted) == 1, 'The second rotator bypassed the authorization lock'
            finally:
                release.set()
            await asyncio.gather(one, two)
    asyncio.run(run())
    assert submitted == ['original', 'rotation-1']
    with e.factory() as db:
        assert decrypt_secret(db.get(EsiToken, e.token.id).encrypted_refresh_token, key) == 'rotation-2'


def test_cancellation_waits_for_rotation_commit_before_unlocking(linked, monkeypatch):
    import threading
    e = linked
    started, finish = threading.Event(), threading.Event()
    original = esi_refresh.persist
    def persist(*args):
        started.set()
        assert finish.wait(3)
        return original(*args)
    monkeypatch.setattr(esi_refresh, 'persist', persist)
    from .test_esi_refresh import upstream
    async def run():
        with upstream():
            task = asyncio.create_task(esi_refresh.refresh_access_token(e.token))
            while not started.is_set():
                await asyncio.sleep(.005)
            task.cancel()
            await asyncio.sleep(.03)
            assert not task.done(), 'Cancelled refresh abandoned an in-flight commit'
            finish.set()
            with pytest.raises(asyncio.CancelledError):
                await task
    asyncio.run(run())
    with Session(e.engine) as db:
        assert decrypt_secret(db.get(EsiToken, e.token.id).encrypted_refresh_token, e.key) == 'rotated'


@pytest.mark.parametrize('outcome', ['busy', 'unavailable'])
def test_shared_lock_failure_never_falls_back_to_uncoordinated_refresh(monkeypatch, outcome):
    from fastapi import HTTPException
    from redis.exceptions import ConnectionError
    bind = Mock()
    bind.dialect.name = 'postgresql'
    lease = SimpleNamespace(acquire=AsyncMock(return_value=False), release=AsyncMock())
    if outcome == 'unavailable':
        lease.acquire.side_effect = ConnectionError('synthetic private connection detail')
    client = AsyncMock()
    client.__aenter__.return_value = SimpleNamespace(lock=Mock(return_value=lease))
    monkeypatch.setattr(esi_refresh, 'get_settings', lambda: SimpleNamespace(redis_url='redis://synthetic.invalid'))
    monkeypatch.setattr(esi_refresh.Redis, 'from_url', Mock(return_value=client))
    async def run():
        with pytest.raises(HTTPException) as error:
            async with esi_refresh.authorization_refresh_lock(bind, 123):
                pytest.fail('Refresh bypassed failed coordination')
        assert error.value.status_code == 503
        assert error.value.headers == {'Retry-After': '5'}
        assert 'private connection detail' not in str(error.value.detail)
        lease.release.assert_not_awaited()
    asyncio.run(run())
