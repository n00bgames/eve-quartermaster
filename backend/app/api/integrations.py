"""Versioned, public-data-only integration surface. API keys are not web sessions."""
import asyncio
from datetime import timedelta
import hashlib
import uuid
from typing import Literal
from urllib.parse import urlencode
from fastapi import APIRouter, Depends, Header, HTTPException, Query, Response
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session
from app.api.integration_keys import private
from app.api.intel_reports import target, window
from app.core.config import get_settings
from app.db.session import get_db
from app.models import EveSystem, Killmail
from app.models.intel import IntelSourceCache
from app.schemas.integration_key import Kind, RefreshTarget, ResolveName
from app.services import integration_keys as keys
from app.services import intel_report_builder as builder, intel_report_refresh as refresh
from app.services.audit import record_audit_event
from app.services.character_notes import conflict_insert
from app.services.intel_sources import PublicSource
from app.domain.intel import utc
from app.services import integration_profiles

router = APIRouter(prefix='/integrations/v1', tags=['integration API v1'], dependencies=[Depends(private)])


def scoped(scope):
    def dependency(authorization: str | None = Header(default=None), db: Session = Depends(get_db)):
        return keys.authenticate(db, authorization, scope)
    return dependency


def cache_put(db, key, payload, seconds):
    value = conflict_insert(db, IntelSourceCache).values(key=key, payload=payload, expires_at=keys.now()+timedelta(seconds=seconds))
    db.execute(value.on_conflict_do_update(index_elements=['key'], set_={'payload': value.excluded.payload, 'expires_at': value.excluded.expires_at}))


@router.get('/capabilities')
def capabilities(principal=Depends(scoped(None)), db: Session = Depends(get_db)):
    row, user = keys.checked(db, principal, None)
    return {'version': 'v1', 'scopes': [s for s in row.scopes if s in keys.available_scopes(db, user)],
        'requests_per_minute': row.requests_per_minute, 'heavy_operations_per_hour': row.heavy_per_hour,
        'heavy_scopes': sorted(keys.HEAVY_SCOPES), 'expires_at': row.expires_at,
        'data_policy': 'Public tools plus explicitly scoped personal PI/skills/surveys and private Navigation Keepstar routing; no private notes or internal sightings.'}


@router.post('/intel/resolve')
async def resolve(body: ResolveName, principal=Depends(scoped('intel:resolve')), db: Session = Depends(get_db)):
    name = body.name.strip()
    if not name or any(ord(c) < 32 for c in name):
        raise HTTPException(422, 'Enter an EVE name without control characters')
    cache_key = 'integration-resolve:'+hashlib.sha256(f'{body.kind}:{name.casefold()}'.encode()).hexdigest()
    saved = db.get(IntelSourceCache, cache_key)
    if saved and utc(saved.expires_at) > keys.now():
        return {**saved.payload, 'cached': True}
    rows, notice = [], ''
    if body.kind in ['any', 'system']:
        rows = [dict(kind='system', eve_id=r.system_id, name=r.name) for r in db.scalars(
            select(EveSystem).where(func.lower(EveSystem.name) == name.casefold()).limit(20))]
    if body.kind != 'system':
        db.rollback()
        source = PublicSource()
        try:
            payload = await asyncio.wait_for(source.resolve([name]), timeout=20)
            if not isinstance(payload, dict):
                raise ValueError('Invalid public name result')
            for kind in ['character', 'corporation', 'alliance']:
                if body.kind not in ['any', kind]:
                    continue
                candidates = payload.get(kind+'s', [])
                for r in candidates[:20] if isinstance(candidates, list) else []:
                    if isinstance(r, dict) and type(r.get('id')) is int and 0 < r['id'] <= 2147483647 and isinstance(r.get('name'), str) and r['name'].casefold() == name.casefold():
                        rows.append(dict(kind=kind, eve_id=r['id'], name=r['name']))
        except Exception:
            notice = 'Public ESI name lookup unavailable. Retry later; no match must not be inferred from this failure.'
        finally:
            await source.close()
    keys.checked(db, principal, 'intel:resolve')
    rows = list({(r['kind'], r['eve_id']): r for r in rows}.values())
    result = {'schema_version': 'eqm.integration-resolve.v1', 'rows': rows, 'ambiguous': len(rows) > 1, 'notice': notice}
    for r in rows:
        cache_put(db, f"intel-report-target:{r['kind']}:{r['eve_id']}", {'name': r['name']}, 86400)
    # A transient upstream failure must not be cached as a successful empty lookup.
    if not notice:
        cache_put(db, cache_key, result, 600)
    db.commit()
    return {**result, 'cached': False}


@router.get('/intel/report')
async def report(kind: Kind, eve_id: int = Query(gt=0, le=2147483647), days: int = Query(30, ge=1, le=180),
    refresh_mode: Literal['auto','never','always'] = 'auto', format: Literal['json','discord','pdf'] = 'json',
    fleet_history: bool = False,
    principal=Depends(scoped('intel:read')), db: Session = Depends(get_db)):
    if days>90 and kind not in ("corporation","alliance"):
        raise HTTPException(422, "Only corporation and alliance reports support more than 90 days")
    identity = target(db, kind, eve_id)
    row, user = keys.checked(db, principal, 'intel:read')
    can_refresh = 'intel:refresh' in row.scopes and 'intel:refresh' in keys.available_scopes(db, user)
    saved = db.get(IntelSourceCache, refresh.key(kind,eve_id))
    due = saved is None or utc(saved.expires_at) <= keys.now()
    attempt = {'mode':refresh_mode, 'attempted':False, 'needed_before_request':due}
    if refresh_mode == 'always' and not can_refresh:
        keys.checked(db, principal, 'intel:refresh')
    if refresh_mode != 'never' and due and can_refresh:
        try:
            keys.charge_refresh(db, principal)
            await perform_refresh(RefreshTarget(kind=kind, eve_id=eve_id), principal, db)
            attempt['attempted'] = True
        except HTTPException as exc:
            if exc.status_code not in (409,429,504):raise
            attempt.update(blocked_status=exc.status_code, notice=str(exc.detail), retry_after=(exc.headers or {}).get('Retry-After'))
    elif due:
        attempt['notice'] = 'Refresh required. Grant intel:refresh to collect new evidence.' if not can_refresh else 'Automatic refresh disabled for this request.'
    profile = await integration_profiles.profile(db, principal, kind, eve_id)
    if profile.get('data',{}).get('name'):
        identity = {**identity, 'name':profile['data']['name']}
    end = keys.now()
    start, end = window(end-timedelta(days=days), end, kind)
    # Explicit public projection only: never return the staff /intel-reports/report envelope.
    result = builder.build_public(db, identity, start, end)
    from app.services.intel_organization_names import hydrate
    profile=dict(profile)
    profile_data=dict(profile['data']) if isinstance(profile.get('data'),dict) else None
    if profile_data is not None:profile['data']=profile_data
    result=await hydrate(db,result,lambda:keys.checked(db,principal,'intel:read'),profile=profile_data,source_factory=PublicSource)
    # A current organization profile with a ticker takes precedence over an older combat-name cache.
    from app.services.intel_organization_names import valid_name
    if (kind in ("corporation","alliance") and profile_data and not profile.get("stale")
            and profile_data.get("ticker") and valid_name(profile_data.get("name"),kind,eve_id)):
        result["target"]["name"]=profile_data["name"]
    keys.checked(db, principal, 'intel:read')
    # An interactive bot request may opt into monthly collection. Watches and
    # read-only reports only consume retained fleet evidence.
    if fleet_history and result.get("fleet") and refresh_mode != "never" and can_refresh:
        from app.services import fleet_history as history
        from app.models.intel import IntelCollection, IntelSubject
        needs_history = any(m["status"] in ("unknown","stale") for m in result["fleet"]["coverage"])
        if needs_history and not attempt.get("blocked_status"):
            try:
                active = db.scalar(select(IntelCollection.id).join(IntelSubject).where(
                    IntelSubject.kind==kind, IntelSubject.eve_id==eve_id,
                    IntelCollection.status.in_(["queued","running"])))
                if active:
                    attempt["fleet_status"]="pending"
                else:
                    if not attempt["attempted"]:
                        keys.charge_refresh(db, principal)
                    _, owner = keys.checked(db, principal, "intel:refresh")
                    queued = history.enqueue(db, owner, result["target"], end)
                    attempt["fleet_status"]="cached" if queued["status"]=="cached" else "pending"
            except HTTPException as exc:
                if exc.status_code not in (409,429):
                    raise
                db.rollback()
                attempt["fleet_status"]="unavailable"
            keys.checked(db,principal,"intel:read")
    state = refresh.status(db, kind, eve_id)
    attempt['required'] = not state.get('finished_at') or state.get('status') != 'completed'
    observed = result['summary']['pvp_killmails'] > 0
    evidence_status = ('partial' if state['status'] == 'partial' else 'refresh_error' if state['status'] == 'error' else
        'observed' if observed else 'no_observations' if state['status'] == 'completed' else 'uncollected')
    payload = {'schema_version':'eqm.integration-intel.v1','report':result,'profile':profile,'refresh':state,
        'refresh_policy':attempt,'evidence_status':evidence_status,
        'days':days,
        'notice':'Counts describe retained observations in the selected window. Missing collection is unknown; zero observed combat pilots is not zero corporation members.'}
    if format == 'discord':
        from app.services.integration_report_text import render as discord_text
        pdf_query = urlencode({'kind':kind, 'eve_id':eve_id, 'days':days, 'refresh_mode':'never', 'format':'pdf'})
        settings = get_settings()
        pdf_url = f"{settings.frontend_url.rstrip('/')}{settings.api_prefix}/integrations/v1/intel/report?{pdf_query}"
        message = discord_text(payload, pdf_url=pdf_url)
        keys.checked(db, principal, 'intel:read')
        return {'schema_version':'eqm.integration-intel-discord.v1','format':'discord',
            'message':message,
            'pdf':{'url':pdf_url,'filename':'eqm-intel-report.pdf','media_type':'application/pdf',
                'requires_authorization':True}}
    if format == 'pdf':
        from app.services.integration_report_pdf import pdf_response
        response = pdf_response('intel', payload)
        keys.checked(db, principal, 'intel:read')
        return response
    return payload


def claim_slot(db):
    lease = uuid.uuid4().hex
    for i in range(4):
        key = f'integration-refresh-slot:{i}'
        value = conflict_insert(db, IntelSourceCache).values(key=key, payload={'lease': lease}, expires_at=keys.now()+timedelta(seconds=120))
        claimed = db.scalar(value.on_conflict_do_update(index_elements=['key'],
            set_={'payload': value.excluded.payload, 'expires_at': value.excluded.expires_at},
            where=IntelSourceCache.expires_at <= keys.now()).returning(IntelSourceCache.key))
        db.commit()
        if claimed:
            return key, lease
    raise HTTPException(429, 'Integration refresh capacity is busy; retry shortly', headers={'Retry-After': '60'})


def release_slot(db, slot):
    db.rollback()
    row = db.scalar(select(IntelSourceCache).where(IntelSourceCache.key == slot[0]).with_for_update().execution_options(populate_existing=True))
    if row and row.payload.get('lease') == slot[1]:
        row.expires_at = keys.now()
        row.payload = {}
        db.commit()


@router.post('/intel/refresh')
async def public_refresh(body: RefreshTarget, principal=Depends(scoped('intel:refresh')), db: Session = Depends(get_db)):
    return await perform_refresh(body, principal, db)


async def perform_refresh(body, principal, db):
    identity = target(db, body.kind, body.eve_id)
    slot = claim_slot(db)
    source = None
    try:
        lease = refresh.claim(db, body.kind, body.eve_id)
        if not lease:
            return {'cached': True, **refresh.status(db, body.kind, body.eve_id)}
        known = set(db.scalars(select(Killmail.killmail_id).order_by(Killmail.killmail_time.desc()).limit(1000)))
        db.rollback()
        source = PublicSource()
        result = error = None
        try:
            result = await asyncio.wait_for(refresh.fetch(source, body.kind, body.eve_id, known), timeout=55)
        except Exception as exc:
            error = exc
        _, user = keys.checked(db, principal, 'intel:refresh')
        value = refresh.persist(db, body.kind, body.eve_id, lease, result, error)
        record_audit_event(db, event_kind='integration_key', title='Integration public intel refresh', actor_user=user,
            body=f'Key {principal.key_id}; {identity["kind"]}:{identity["eve_id"]}; imported={value["imported"]}; failed={value["failed"]}')
        db.commit()
        return {'cached': False, **value}
    finally:
        release_slot(db, slot)
        if source:
            await source.close()
