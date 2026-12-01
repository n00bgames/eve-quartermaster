"""Explicitly opted-in, owner-only, cache-aware undock sampler."""
import asyncio
from datetime import timedelta
from hashlib import sha256
import logging
from uuid import uuid4
from sqlalchemy import or_, select, update
from app.db.session import SessionLocal
from app.domain.intel import utc
from app.models import EsiToken, EveCharacter, EveType, User
from app.models.notification_delivery import UndockRule as Rule, UndockTracker as Tracker
from app.services.esi_client import EsiClient
from app.services.esi_scope_policy import effective_token_scopes
from app.services.esi_refresh import authorization_refresh_lock
from app.services.journey_worker import cache_seconds, refresh_access
from app.services.notification_delivery import now, queue, reporter_access

SCOPES = {'esi-location.read_location.v1', 'esi-location.read_online.v1', 'esi-location.read_ship_type.v1'}
_task = None
_access = {}
_online = {}


def character_token(db, user_id, character_id):
    user = db.get(User, user_id, populate_existing=True)
    character = db.get(EveCharacter, character_id, populate_existing=True)
    if not reporter_access(user, db) or not character or character.owner_user_id != user_id or character.sync_opt_out:
        return None
    return next((t for t in db.scalars(select(EsiToken).where(EsiToken.user_id == user_id,
        EsiToken.character_id == character_id, EsiToken.revoked_at.is_(None)).order_by(EsiToken.created_at.desc(), EsiToken.id.desc()))
        if SCOPES <= effective_token_scopes(t, db)), None)


def reset(tracker, state):
    tracker.state = state; tracker.episode = None; tracker.undocked_since = None
    tracker.ship_type_id = None; tracker.last_seen_at = None


def reconcile(db, user_id):
    # Serialize tracker enrollment across API processes; rules never enroll another owner.
    user = db.scalar(select(User).where(User.id == user_id).with_for_update())
    rules = db.scalars(select(Rule).where(Rule.user_id == user_id, Rule.enabled.is_(True))).all() if reporter_access(user, db) else []
    characters = db.scalars(select(EveCharacter).where(EveCharacter.owner_user_id == user_id)).all()
    trackers = {t.character_id: t for t in db.scalars(select(Tracker).where(Tracker.user_id == user_id))}
    for character in characters:
        interested = any(r.character_id is None or r.character_id == character.id for r in rules)
        tracker = trackers.get(character.id)
        if not interested and tracker is None:
            continue
        if tracker is None:
            tracker = Tracker(user_id=user_id, character_id=character.id, enabled=False, state='paused', failures=0)
            db.add(tracker)
        enabled = interested and character_token(db, user_id, character.id) is not None
        if enabled != tracker.enabled:
            reset(tracker, 'waiting' if enabled else 'authorization_needed' if interested else 'paused')
            tracker.next_poll_at = now() if enabled else None
            tracker.lease_token = None; tracker.lease_until = None
        tracker.enabled = enabled
    for character_id, tracker in trackers.items():
        if character_id not in {c.id for c in characters}:
            tracker.enabled = False; reset(tracker, 'paused'); tracker.lease_token = None; tracker.lease_until = None
    db.commit()


async def fetch_sample(access, eve_id, key):
    client = EsiClient(access_token=access)
    try:
        cached = _online.get(key)
        if not cached or cached[1] <= now():
            online, headers = await asyncio.wait_for(client.get_with_headers(f'/characters/{eve_id}/online/'), 15)
            if not isinstance(online, dict) or type(online.get('online')) is not bool:
                raise ValueError('Malformed online response')
            cached = (online['online'], now()+timedelta(seconds=cache_seconds(headers, 60)))
            if len(_online) >= 1000:
                _online.clear()
            _online[key] = cached
        if not cached[0]:
            return {'state': 'offline', 'delay': max(15, (cached[1]-now()).total_seconds())}
        location, headers = await asyncio.wait_for(client.get_with_headers(f'/characters/{eve_id}/location/'), 15)
        if not isinstance(location, dict) or type(location.get('solar_system_id')) is not int:
            raise ValueError('Malformed location response')
        delay = cache_seconds(headers, 5)
        if any(type(location.get(k)) is int and location[k] > 0 for k in ['station_id', 'structure_id']):
            return {'state': 'docked', 'delay': delay}
        ship, ship_headers = await asyncio.wait_for(client.get_with_headers(f'/characters/{eve_id}/ship/'), 15)
        if not isinstance(ship, dict) or type(ship.get('ship_type_id')) is not int or not 0 < ship['ship_type_id'] < 2**31:
            raise ValueError('Malformed ship response')
        # Station IDs, structures, solar systems, ship item IDs/names are not retained.
        return {'state': 'undocked', 'ship_type_id': ship['ship_type_id'], 'delay': max(delay, cache_seconds(ship_headers, 5))}
    finally:
        await client.close()


def observe(db, tracker, sample, at):
    if tracker.checked_at and at <= utc(tracker.checked_at):
        return
    if sample['state'] != 'undocked':
        reset(tracker, sample['state']); tracker.checked_at = at
        return
    tid = sample['ship_type_id']
    continuous = bool(tracker.episode and tracker.ship_type_id == tid and tracker.last_seen_at
        and (at-utc(tracker.last_seen_at)).total_seconds() <= 120)
    if not continuous:
        tracker.episode = str(uuid4()); tracker.undocked_since = at
    tracker.state = 'undocked'; tracker.ship_type_id = tid; tracker.last_seen_at = at; tracker.checked_at = at
    db.flush()
    ship = db.get(EveType, tid)
    elapsed = max(0, int((at-utc(tracker.undocked_since)).total_seconds()))
    for rule in db.scalars(select(Rule).where(Rule.user_id == tracker.user_id, Rule.enabled.is_(True),
        or_(Rule.character_id.is_(None), Rule.character_id == tracker.character_id))):
        if elapsed < rule.duration_seconds:
            continue
        if rule.filter_kind == 'hull' and rule.filter_id != tid:
            continue
        if rule.filter_kind == 'class' and (not ship or rule.filter_id != ship.group_id):
            continue
        queue(db, tracker.user_id, 'undocked', rule.id, f'{rule.id}:{tracker.episode}',
            {'episode': tracker.episode, 'character_id': tracker.character_id, 'ship_type_id': tid,
             'minutes': elapsed//60, 'expires_at': (at+timedelta(minutes=5)).isoformat()}, rule.browser, rule.email)


def owned(db, tracker_id, lease):
    return db.scalar(select(Tracker).where(Tracker.id == tracker_id, Tracker.enabled.is_(True),
        Tracker.lease_token == lease, Tracker.lease_until > now()).with_for_update().execution_options(populate_existing=True))


async def poll(tracker_id, factory=SessionLocal, fetch=fetch_sample, refresh=refresh_access):
    lease = str(uuid4()); at = now()
    with factory() as db:
        claimed = db.execute(update(Tracker).where(Tracker.id == tracker_id, Tracker.enabled.is_(True),
            or_(Tracker.next_poll_at.is_(None), Tracker.next_poll_at <= at),
            or_(Tracker.lease_until.is_(None), Tracker.lease_until <= at)).values(lease_token=lease, lease_until=at+timedelta(seconds=90)))
        db.commit()
        if claimed.rowcount != 1:
            return
        tracker = owned(db, tracker_id, lease)
        token = character_token(db, tracker.user_id, tracker.character_id) if tracker else None
        if not token:
            if tracker:
                tracker.enabled = False; reset(tracker, 'authorization_needed'); tracker.lease_token = None; tracker.lease_until = None; db.commit()
            return
        token_id, encrypted, user_id, character_id = token.id, token.encrypted_refresh_token, tracker.user_id, tracker.character_id
        bind = db.get_bind().engine
        eve_id = db.get(EveCharacter, character_id).character_id
        db.commit()
    try:
        async with authorization_refresh_lock(bind, token_id):
            # A sync/sampler may have rotated the credential while we waited.
            # Re-read consent and the saved credential only after owning the lock.
            with factory() as db:
                current = character_token(db, user_id, character_id)
                if not current or current.id != token_id:
                    return
                encrypted = current.encrypted_refresh_token
                db.commit()
            fingerprint = sha256(encrypted.encode()).hexdigest(); cached = _access.get(token_id)
            if not cached or cached[0] != fingerprint or cached[2] <= now():
                access, rotated, expires = await asyncio.wait_for(refresh(encrypted, include_ship=True), 25)
                with factory() as db:
                    token = character_token(db, user_id, character_id)
                    if not token or token.id != token_id:
                        return
                    saved = db.execute(update(EsiToken).where(EsiToken.id == token_id, EsiToken.encrypted_refresh_token == encrypted,
                        EsiToken.revoked_at.is_(None)).values(encrypted_refresh_token=rotated, access_token_expires_at=expires))
                    db.commit()
                    if saved.rowcount != 1:
                        return
                fingerprint = sha256(rotated.encode()).hexdigest()
                if len(_access) >= 1000:
                    _access.clear()
                _access[token_id] = (fingerprint, access, expires)
            else:
                access = cached[1]
        # Recheck enrollment immediately before reading ESI, including a pause in flight.
        with factory() as db:
            tracker = owned(db, tracker_id, lease)
            if not tracker or not character_token(db, user_id, character_id):
                return
            db.commit()
        sample = await asyncio.wait_for(fetch(access, eve_id, (token_id, fingerprint)), 50)
        with factory() as db:
            tracker = owned(db, tracker_id, lease); token = character_token(db, user_id, character_id)
            if not tracker or not token or token.id != token_id or sha256(token.encrypted_refresh_token.encode()).hexdigest() != fingerprint:
                return
            observe(db, tracker, sample, now())
            tracker.failures = 0; tracker.next_poll_at = now()+timedelta(seconds=max(15, min(86400, sample['delay'])))
            tracker.lease_token = None; tracker.lease_until = None; db.commit()
    except asyncio.CancelledError:
        raise
    except Exception as error:
        logging.getLogger(__name__).warning('Undock sampler interrupted (%s)', type(error).__name__)
        _access.pop(token_id, None)
        with factory() as db:
            tracker = owned(db, tracker_id, lease)
            if tracker:
                reset(tracker, 'unavailable'); tracker.failures += 1; tracker.checked_at = now()
                tracker.next_poll_at = now()+timedelta(seconds=min(1800, 30*2**min(tracker.failures, 6)))
                tracker.lease_token = None; tracker.lease_until = None; db.commit()


async def loop():
    next_reconcile = now()
    while True:
        try:
            with SessionLocal() as db:
                if now() >= next_reconcile:
                    owners = set(db.scalars(select(Rule.user_id).distinct())) | set(db.scalars(select(Tracker.user_id).distinct()))
                    for user_id in owners:
                        reconcile(db, user_id)
                    next_reconcile = now()+timedelta(seconds=30)
                ids = db.scalars(select(Tracker.id).where(Tracker.enabled.is_(True),
                    or_(Tracker.next_poll_at.is_(None), Tracker.next_poll_at <= now()),
                    or_(Tracker.lease_until.is_(None), Tracker.lease_until <= now())).order_by(Tracker.next_poll_at, Tracker.id).limit(4)).all()
            if ids:
                await asyncio.gather(*(poll(i) for i in ids))
        except asyncio.CancelledError:
            raise
        except Exception:
            logging.getLogger(__name__).warning('Undock scheduler unavailable; retrying')
        await asyncio.sleep(2)


def start_worker():
    global _task
    if _task is None or _task.done():
        _task = asyncio.create_task(loop())


async def stop_worker():
    global _task
    if _task:
        _task.cancel()
        try:
            await _task
        except asyncio.CancelledError:
            pass
        _task = None
    _access.clear(); _online.clear()
