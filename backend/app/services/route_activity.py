"""Public route activity: reported-hour ESI history and bounded zKill observations.

No private locations, notes, sightings, character tokens or staff report joins.
"""
import asyncio
import logging
from datetime import datetime, timedelta, timezone
from uuid import uuid4
from types import SimpleNamespace

from sqlalchemy import delete, select
from app.domain.intel import utc
from app.models import EveType, Killmail, KillboardEntityName, ZkillEnrichment
from app.models.intel import IntelSourceCache
from app.models.intel_activity import IntelActivitySample
from app.models.navigation import SystemPvpKillObservation
from app.services.atlas_esi import activity_snapshot
from app.services.character_notes import conflict_insert
from app.services.intel_sources import PublicSource

_task = None
MAX_REFRESH_SYSTEMS = 24
REFRESH_SECONDS = 35


def now():
    return datetime.now(timezone.utc)


def hour(at):
    return utc(at).replace(minute=0, second=0, microsecond=0)


def cache_key(sid):
    return f'route-recent-kills:v1:{sid}'


def put(db, key, payload, expires):
    stmt = conflict_insert(db, IntelSourceCache).values(key=key, payload=payload, expires_at=expires)
    db.execute(stmt.on_conflict_do_update(index_elements=['key'], set_={
        'payload': stmt.excluded.payload, 'expires_at': stmt.excluded.expires_at}))


def lease(db, key, seconds, previous=None):
    token = uuid4().hex
    stmt = conflict_insert(db, IntelSourceCache).values(key=key,
        payload={**(previous or {}), 'lease': token}, expires_at=now()+timedelta(seconds=seconds))
    result = db.scalar(stmt.on_conflict_do_update(index_elements=['key'], set_={
        'payload': stmt.excluded.payload, 'expires_at': stmt.excluded.expires_at},
        where=IntelSourceCache.expires_at <= now()).returning(IntelSourceCache.key))
    db.commit()
    return token if result else None


def save_snapshot(db, snapshot):
    """Keep compact global snapshots for a day; preserve existing intel-report history."""
    at = now()
    written = 0
    for feed in ('jumps','kills'):
        part = snapshot.get(feed, {})
        try:
            observed = utc(part['observed_at'])
        except (ValueError, TypeError, KeyError, AttributeError):
            continue
        if part.get('stale') or not isinstance(part.get('data'), dict) or not at-timedelta(hours=2) <= observed <= at:
            continue
        marker = f'route-activity-hour:{feed}:{observed.isoformat()}'
        if db.scalar(select(IntelSourceCache.key).where(IntelSourceCache.key==marker)):
            continue
        put(db, marker, dict(feed=feed, observed_at=observed.isoformat(), data=part['data']), observed+timedelta(days=1))
        written += 1
    db.execute(delete(IntelSourceCache).where(IntelSourceCache.key.like('route-activity-hour:%'), IntelSourceCache.expires_at<at))
    db.commit()
    return written


async def collect_once(factory=None):
    from app.db.session import SessionLocal
    factory = factory or SessionLocal
    with factory() as db:
        token = lease(db, 'route-activity-collector', 120)
    if not token:
        return
    try:
        snapshot = await asyncio.wait_for(activity_snapshot(), 25)
        def save():
            with factory() as db:
                save_snapshot(db, snapshot)
                row = db.get(IntelSourceCache, 'route-activity-collector', populate_existing=True)
                if row and row.payload.get('lease') == token:
                    put(db, row.key, {}, now()+timedelta(minutes=5))
                    db.commit()
        await asyncio.to_thread(save)
    except asyncio.CancelledError:
        raise
    except Exception:
        logging.getLogger(__name__).warning('Public route activity collection unavailable; retrying')


async def loop():
    while True:
        try:
            await collect_once()
        except asyncio.CancelledError:
            raise
        except Exception:
            logging.getLogger(__name__).warning('Public route activity collector unavailable; retrying')
        await asyncio.sleep(300)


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


def route_systems(data, jump=False):
    rows = [data.get('origin', {}), *[leg.get('to_system', {}) for leg in data.get('jumps', [])]] if jump else data.get('systems', [])
    return list({r['system_id']: {'system_id':r['system_id'], 'name':r.get('name', str(r['system_id']))}
                 for r in rows if isinstance(r, dict) and type(r.get('system_id')) is int}.values())


def totals(rows, field, at):
    selected = {}
    for r in rows:
        if utc(r.observed_at) <= at and getattr(r, field) is not None:
            selected[hour(r.observed_at)] = r  # Ordered oldest first: newest revision wins.
    latest = max((utc(r.observed_at) for r in selected.values()), default=None)
    if latest is None:
        return dict(total=None, observed_total=None, hours_observed=0, expected_hours=3,
                    status='unavailable', window_start=None, window_end=None)
    end = hour(latest)
    samples = [selected[h] for h in (end-timedelta(hours=i) for i in range(2,-1,-1)) if h in selected]
    value = sum(getattr(r, field) for r in samples)
    stale = at-latest > timedelta(minutes=90)
    # Consecutive reported hours must also describe contiguous (not overlapping) intervals.
    contiguous = len(samples) == 3 and all(abs((utc(r.observed_at)-latest).total_seconds()+3600*(2-i)) < 300 for i,r in enumerate(samples))
    status = 'stale' if stale else 'complete' if contiguous else 'partial'
    return dict(total=value if status=='complete' else None, observed_total=value,
        hours_observed=len(samples), expected_hours=3, status=status,
        window_start=(latest-timedelta(hours=3)).isoformat(), window_end=latest.isoformat())


def kill_row(kid, at, hull, victim, value):
    return dict(killmail_id=kid, time=utc(at).isoformat(), hull_name=hull or 'Unknown hull',
        victim_name=victim or 'Unknown pilot', value=float(value) if value is not None else None,
        url=f'https://zkillboard.com/kill/{kid}/')


def retained_kills(db, sid):
    # Select only explicitly public columns. Never read location metadata or staff names.
    canonical = db.execute(select(Killmail.killmail_id, Killmail.killmail_time, EveType.name,
        KillboardEntityName.name, ZkillEnrichment.estimated_total_value)
        .outerjoin(EveType, EveType.type_id==Killmail.victim_ship_type_id)
        .outerjoin(KillboardEntityName, (KillboardEntityName.eve_id==Killmail.victim_character_id) & (KillboardEntityName.category=='character'))
        .join(ZkillEnrichment, ZkillEnrichment.killmail_id==Killmail.killmail_id)
        .where(Killmail.solar_system_id==sid, Killmail.killmail_time<=now())
        .order_by(Killmail.killmail_time.desc(), Killmail.killmail_id.desc()).limit(3)).all()
    nav = db.execute(select(SystemPvpKillObservation.killmail_id, SystemPvpKillObservation.killmail_time,
        SystemPvpKillObservation.victim_hull, SystemPvpKillObservation.victim_character_name, SystemPvpKillObservation.total_value)
        .where(SystemPvpKillObservation.system_id==sid, SystemPvpKillObservation.killmail_time<=now())
        .order_by(SystemPvpKillObservation.killmail_time.desc(), SystemPvpKillObservation.killmail_id.desc()).limit(3)).all()
    return [kill_row(*r) for r in [*nav, *canonical]]


def latest_three(rows):
    return sorted({r['killmail_id']:r for r in rows}.values(), key=lambda r:(r['time'],r['killmail_id']), reverse=True)[:3]


def due_systems(db, systems):
    due = []
    for system in systems:
        saved = db.get(IntelSourceCache, cache_key(system['system_id']), populate_existing=True)
        if saved is None or utc(saved.expires_at) <= now():
            due.append((saved.payload.get('fetched_at','') if saved else '', system['system_id']))
    return [sid for _,sid in sorted(due)]


async def fetch_recent(source, sid):
    refs = await source.zget(f'solarSystemID/{sid}/page/1')
    if not isinstance(refs, list) or len(refs)>200:
        raise ValueError('Invalid public killmail list')
    valid = {r['killmail_id']:r for r in refs if isinstance(r,dict) and type(r.get('killmail_id')) is int and r['killmail_id']>0
             and isinstance(r.get('zkb'),dict) and isinstance(r['zkb'].get('hash'),str) and 1<=len(r['zkb']['hash'])<=128}
    if refs and not valid:
        raise ValueError('No valid public killmail references')
    async def canonical(kid):
        ref = valid[kid]
        data = await asyncio.wait_for(source.killmail(kid, ref['zkb']['hash']), 6)
        if not isinstance(data,dict) or data.get('solar_system_id')!=sid or data.get('killmail_id',kid)!=kid:
            raise ValueError('Killmail does not match the requested system')
        at = utc(data['killmail_time'])
        if at>now() or not isinstance(data.get('victim'),dict):
            raise ValueError('Invalid canonical killmail')
        victim = data['victim']
        value = ref['zkb'].get('totalValue')
        return dict(killmail_id=kid, at=at, hull_id=victim.get('ship_type_id'), victim_id=victim.get('character_id'),
                    value=value if type(value) in (int,float) and 0<=value<1e20 else None)
    results = await asyncio.gather(*(canonical(kid) for kid in sorted(valid,reverse=True)[:3]), return_exceptions=True)
    return [r for r in results if isinstance(r,dict)], any(isinstance(r,BaseException) for r in results)


async def refresh_recent(db, ids, authorize):
    """One bounded route refresh, shared per-system cooldowns, no arbitrary URLs."""
    leases = {}
    for sid in ids[:MAX_REFRESH_SYSTEMS]:
        previous = db.get(IntelSourceCache, cache_key(sid), populate_existing=True)
        token = lease(db, cache_key(sid), 60, previous.payload if previous else None)
        if token:
            leases[sid] = token
    if not leases:
        return
    source = PublicSource()
    gate = asyncio.Semaphore(3)
    backoff=0
    async def fetch(sid):
        nonlocal backoff
        async with gate:
            if backoff:return [],True
            try:
                return await fetch_recent(source, sid)
            except Exception as error:
                backoff=max(backoff,int(getattr(error,'retry_after',0)))
                return [], True
    tasks = {asyncio.create_task(fetch(sid)):sid for sid in leases}
    try:
        db.rollback()
        done, pending = await asyncio.wait(tasks, timeout=REFRESH_SECONDS)
        for task in pending:
            task.cancel()
        await asyncio.gather(*pending, return_exceptions=True)
        authorize()  # Recheck effective scopes/revocation after external awaits.
        if backoff:put(db,'route-recent-kills:backoff',{},now()+timedelta(seconds=backoff))
        for task, sid in tasks.items():
            saved = db.get(IntelSourceCache, cache_key(sid), populate_existing=True)
            if not saved or saved.payload.get('lease')!=leases[sid]:
                continue
            fetched, failed = task.result() if task in done else ([],True)
            rows = []
            for r in fetched:
                hull = db.get(EveType,r['hull_id']) if type(r['hull_id']) is int else None
                name = db.scalar(select(KillboardEntityName.name).where(KillboardEntityName.category=='character',KillboardEntityName.eve_id==r['victim_id'])) if type(r['victim_id']) is int else None
                rows.append(kill_row(r['killmail_id'],r['at'],hull.name if hull else None,name,r['value']))
            payload = dict(rows=latest_three([*saved.payload.get('rows',[]),*rows]), status='partial' if failed else 'sampled',
                           fetched_at=now().isoformat())
            put(db, saved.key, payload, now()+timedelta(seconds=60 if failed else 600))
        db.commit()
    finally:
        for task in tasks:
            if not task.done():task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
        await source.close()


def build(db, systems, refresh=None):
    at = now()
    ids = [s['system_id'] for s in systems]
    samples = db.scalars(select(IntelActivitySample).where(IntelActivitySample.system_id.in_(ids),
        IntelActivitySample.observed_at>=at-timedelta(hours=5), IntelActivitySample.observed_at<=at)
        .order_by(IntelActivitySample.observed_at)).all() if ids else []
    # Snapshots are global, so routing through a previously unseen system needs no extra ESI call.
    for saved in db.scalars(select(IntelSourceCache).where(IntelSourceCache.key.like('route-activity-hour:%'),
            IntelSourceCache.expires_at>=at+timedelta(hours=19))):
        part=saved.payload; observed=utc(part['observed_at']); feed=part['feed']
        if not at-timedelta(hours=5)<=observed<=at:continue
        fields={'ship_jumps':'jumps'} if feed=='jumps' else {'ship_kills':'ship_kills','pod_kills':'pod_kills'}
        for sid in ids:
            if not 30000000<=sid<31000000:continue
            values=part['data'].get(str(sid),{})
            if not isinstance(values,dict):continue
            counts={dest:values.get(src,0) for src,dest in fields.items()}
            if any(type(v) is not int or v<0 for v in counts.values()):continue
            samples.append(SimpleNamespace(system_id=sid,feed=feed,observed_at=observed,**counts))
    samples.sort(key=lambda r:utc(r.observed_at))
    grouped = {}
    for row in samples:
        grouped.setdefault((row.system_id,row.feed),[]).append(row)
    rows = []
    for system in systems:
        sid = system['system_id']
        saved = db.get(IntelSourceCache,cache_key(sid),populate_existing=True)
        cached = saved.payload if saved else {}
        supported=30000000<=sid<31000000
        rows.append({**system, 'jumps':totals(grouped.get((sid,'jumps'),[]) if supported else [],'jumps',at),
            'ship_kills':totals(grouped.get((sid,'kills'),[]) if supported else [],'ship_kills',at),
            'pod_kills':totals(grouped.get((sid,'kills'),[]) if supported else [],'pod_kills',at),
            'recent_kills':latest_three([*cached.get('rows',[]),*retained_kills(db,sid)]),
            'recent_kills_status':cached.get('status','cached_only'), 'recent_kills_fetched_at':cached.get('fetched_at'),
            'recent_kills_stale':not saved or utc(saved.expires_at)<=at or cached.get('status')!='sampled'})
    return dict(hours=3, generated_at=at.isoformat(), systems=rows, refresh=refresh or {},
        notice='ESI totals cover the latest three reported hours, ending at each feed timestamp, not a live rolling window. '
               'Missing/stale history stays unknown; collection needs up to three hours after startup. '
               'Latest three known public killmails may predate this window; zKill coverage is incomplete. '
               'ESI does not publish wormhole activity totals.')
