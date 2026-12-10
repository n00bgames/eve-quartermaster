"""Small public identity projection; never enrolls characters or reads private ESI."""
import asyncio
from datetime import timedelta
from app.domain.intel import utc
from app.models.intel import IntelSourceCache
from app.services import integration_keys as keys
from app.services.character_notes import conflict_insert
from app.services.intel_sources import PublicSource


async def profile(db, principal, kind, eve_id):
    if kind == 'system':
        return {'available': False, 'notice': 'System targets do not have a member count.'}
    cache_key = f'integration-report-profile:{kind}:{eve_id}'
    saved = db.get(IntelSourceCache, cache_key)
    previous = dict(saved.payload) if saved else {}
    if saved and utc(saved.expires_at) > keys.now():
        return previous
    db.rollback()
    source = PublicSource()
    try:
        raw = await asyncio.wait_for(source.profile(kind, eve_id), timeout=6)
        if not isinstance(raw, dict) or not isinstance(raw.get('name'), str):
            raise ValueError('Missing public identity')
        fields = ('name','ticker','birthday','date_founded','security_status','corporation_id','alliance_id','executor_corporation_id','faction_id','member_count','war_eligible')
        data = {k: raw[k] for k in fields if k in raw and isinstance(raw[k], (str,int,float,bool))}
        if type(data.get('member_count')) is not int or data['member_count'] < 0:
            data.pop('member_count', None)
        result = dict(available=True, stale=False, source='public ESI', fetched_at=keys.now().isoformat(), data=data,
            notice='Corporation member count is public ESI membership, not observed combat pilots or currently online pilots.')
        ttl = 600
    except Exception:
        result = {**previous, 'available': bool(previous.get('data')), 'stale': True,
            'notice': 'Public ESI profile unavailable. Any retained profile is stale; missing membership stays unknown.'}
        ttl = 60
    finally:
        await source.close()
    keys.checked(db, principal, 'intel:read')
    value = conflict_insert(db, IntelSourceCache).values(key=cache_key, payload=result, expires_at=keys.now()+timedelta(seconds=ttl))
    db.execute(value.on_conflict_do_update(index_elements=['key'], set_={'payload':value.excluded.payload, 'expires_at':value.excluded.expires_at}))
    db.commit()
    return result
