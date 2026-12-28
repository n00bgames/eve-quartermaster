"""One fixed public feed, bounded transport, durable cross-process cooldown/lease."""
import asyncio
import json
import math
import time
import uuid
import httpx
from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from app.models.pi_resources import PiResourceProvider, PiResourceState
from app.services.pi_resource_catalog import RESOURCE_NAMES, catalog, identity_index, planet_number

PROVIDER_URL="https://eveindustry.net/api/planets"
MAX_BYTES=8*1024*1024
TTL=86400
LEASE_SECONDS=180


def state_row(db,key="community"):
    row=db.get(PiResourceState,key)
    if row is None:
        try:db.add(PiResourceState(key=key));db.commit()
        except IntegrityError:db.rollback()
        row=db.get(PiResourceState,key)
    return row


def provider_status(db):
    row=db.get(PiResourceState,"community");now=time.time()
    return dict(url=PROVIDER_URL,fetched_at=row.fetched_at or None if row else None,
        next_refresh_at=max(row.expires_at,row.retry_at) if row else 0,
        refreshing=bool(row and row.lease_until>now),error=row.error if row else None,
        stale=not row or row.expires_at<=now,summary=row.summary if row else None,
        observation_dates_available=False)


def finite_number(value,maximum):
    return not isinstance(value,bool) and isinstance(value,(int,float)) and math.isfinite(value) and 0<=value<=maximum


def parse_provider(payload,planets):
    if not isinstance(payload,dict) or not isinstance(payload.get("planets"),list) or not 1<=len(payload['planets'])<=100_000:
        raise ValueError("Community feed has an invalid or empty planet list")
    _,by_name=identity_index(planets);result={};skipped=invalid=0;seen=set()
    for raw in payload['planets']:
        if not isinstance(raw,dict):raise ValueError("Community feed contains an invalid planet row")
        system=raw.get('system');number=planet_number(raw.get('planet_num',''))
        if not isinstance(system,str) or not 1<=len(system)<=255 or number is None:raise ValueError("Community feed contains invalid planet identity")
        p=by_name.get((system.casefold(),number))
        if p is None:skipped+=1;continue
        if p['planet_id'] in seen:raise ValueError("Community feed contains duplicate planets")
        seen.add(p['planet_id'])
        # The public feed contains some out-of-range submitted readings. Quarantine
        # the entire row, retaining its old cached timestamp/value, rather than
        # clamping values or preventing all valid planets from being imported.
        if raw.get('planet_type')!=p['planet_type'] or any(
            raw.get(key) is not None and (not finite_number(raw[key],100) or (raw[key] and key not in p['resources']))
            for key in RESOURCE_NAMES):
            invalid+=1;continue
        densities={};measured={}
        for key in RESOURCE_NAMES:
            value=raw.get(key)
            if value is not None and not finite_number(value,100):raise ValueError("Community density must be a finite percentage from 0 to 100")
            if value and key not in p['resources']:raise ValueError("Community resource is not available on the SDE planet type")
            if value and key in p['resources']:densities[key]=float(value)
        raw_measured=raw.get('measured',{})
        if not isinstance(raw_measured,dict):raise ValueError("Invalid measured-yield annotations")
        for key,value in raw_measured.items():
            if key not in RESOURCE_NAMES or key not in p['resources']:continue
            if not isinstance(value,dict) or not finite_number(value.get('pct'),1_000_000) or isinstance(value.get('n'),bool) or not isinstance(value.get('n'),int) or not 1<=value['n']<=10**9:
                raise ValueError("Invalid measured-yield index or sample count")
            measured[key]=dict(index=float(value['pct']),samples=value['n'])
        result[p['planet_id']]=dict(densities=densities,measured=measured)
    if not result:raise ValueError("No community planets matched the local SDE; import planet data first")
    return result,dict(received=len(payload['planets']),matched=len(result),unresolved=skipped,rejected=invalid)


async def download_provider():
    async with httpx.AsyncClient(timeout=httpx.Timeout(25,connect=8),follow_redirects=False,trust_env=False) as client:
        async with client.stream('GET',PROVIDER_URL,headers={'User-Agent':'EVE-Quartermaster/2.7.13 PI-resource-catalog (+https://github.com/n00bgames/eve-quartermaster)','Accept':'application/json'}) as response:
            response.raise_for_status()
            if response.headers.get('content-type','').split(';')[0].strip().lower()!='application/json':raise ValueError("Community feed did not return JSON")
            parts=[];size=0
            async for part in response.aiter_bytes():
                size+=len(part)
                if size>MAX_BYTES:raise ValueError("Community feed exceeds the 8 MiB import limit")
                parts.append(part)
            return json.loads(b''.join(parts))


async def refresh_provider(db):
    state_row(db);now=time.time();lease=str(uuid.uuid4())
    claimed=db.execute(update(PiResourceState).where(PiResourceState.key=='community',
        PiResourceState.lease_until<=now,PiResourceState.expires_at<=now,PiResourceState.retry_at<=now)
        .values(lease=lease,lease_until=now+LEASE_SECONDS)).rowcount
    db.commit()
    if not claimed:return provider_status(db)
    try:
        async with asyncio.timeout(40):
            payload=await download_provider()
        values,summary=parse_provider(payload,catalog(db));now=time.time()
        state=db.scalar(select(PiResourceState).where(PiResourceState.key=='community').with_for_update())
        if state.lease!=lease or state.lease_until<now:db.rollback();return provider_status(db)
        existing={r.planet_id:r for r in db.scalars(select(PiResourceProvider)).all()}
        for planet_id,fields in values.items():
            row=existing.get(planet_id)
            if row is None:row=PiResourceProvider(planet_id=planet_id);db.add(row)
            row.densities=fields['densities'];row.measured=fields['measured'];row.fetched_at=now
        # Planets absent from this snapshot keep their old individual fetched_at, never appear newly surveyed.
        state.fetched_at=now;state.expires_at=now+TTL;state.retry_at=0;state.error=None;state.summary=summary;state.lease=None;state.lease_until=0
        db.commit()
    except Exception as exc:
        db.rollback()
        message=str(exc) if isinstance(exc,ValueError) else 'Community refresh failed; the last good observations are retained.'
        db.execute(update(PiResourceState).where(PiResourceState.key=='community',PiResourceState.lease==lease)
            .values(error=message[:500],retry_at=time.time()+3600,lease=None,lease_until=0));db.commit()
    db.expire_all()
    return provider_status(db)
