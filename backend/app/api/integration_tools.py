"""Scoped adapters for existing public market/navigation and caller-supplied scans."""
import asyncio
from typing import Annotated, Literal
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy import select
from sqlalchemy.orm import Session
from app.api.integration_keys import private
from app.api.integrations import scoped, claim_slot, release_slot
from app.db.session import get_db
from app.models import EveType
from app.services import integration_keys as keys
from app.services import market, navigation, jump_freighter as jump, gatecheck as gate
from app.services import dscan, local_scan
from app.services import route_activity
from starlette.concurrency import run_in_threadpool

router = APIRouter(prefix='/integrations/v1', tags=['integration API v1'], dependencies=[Depends(private)])


class StrictInput(BaseModel):
    model_config = ConfigDict(extra='forbid')


class MarketInput(StrictInput):
    text: str = Field(min_length=1, max_length=10000)
    hubs: list[Literal['jita', 'amarr', 'hek', 'dodixie', 'rens']] = Field(default_factory=lambda: ['jita'], min_length=1, max_length=3)


class GateInput(StrictInput):
    origin: str = Field(min_length=1, max_length=255)
    destination: str = Field(min_length=1, max_length=255)
    highsec_only: bool = False
    prefer_safer: bool = True
    avoid_systems: list[Annotated[str, Field(min_length=1, max_length=255)]] = Field(default_factory=list, max_length=50)
    context_gate_hops: int = Field(1, ge=0, le=2, strict=True)


class GateRouteInput(GateInput):
    include_activity: bool = False


class GatecheckInput(GateInput):
    hours: int = Field(1, ge=1, le=24, strict=True)
    industrial_only: bool = True


class JumpInput(StrictInput):
    origin: str = Field(min_length=1, max_length=255)
    destination: str = Field(min_length=1, max_length=255)
    ship: str = Field('Rhea', min_length=1, max_length=120)
    jump_drive_calibration: int = Field(5, ge=0, le=5, strict=True)
    jump_fuel_conservation: int = Field(5, ge=0, le=5, strict=True)
    context_gate_hops: int = Field(1, ge=0, le=2, strict=True)
    station_safety: Literal['any', 'avoid_red_only', 'green', 'pos'] = 'any'
    routing: Literal['green','non-red','any_station','keepstar','pos_safe'] | None = None
    kill_filter: Literal['industrial', 'all'] = 'industrial'
    jump_activity_hours: int = Field(6, ge=1, le=24, strict=True)
    avoid_systems: list[Annotated[str, Field(min_length=1, max_length=255)]] = Field(default_factory=list, max_length=50)
    waypoints: list[Annotated[str, Field(min_length=1, max_length=255)]] = Field(default_factory=list, max_length=10)
    include_activity: bool = False


class LocalInput(StrictInput):
    text: str = Field(min_length=1, max_length=30000)


class DscanInput(StrictInput):
    text: str = Field(min_length=1, max_length=100000)
    manual_recons: dict[str, Annotated[int, Field(ge=0, le=1000, strict=True)]] = Field(default_factory=dict)

    @field_validator('manual_recons')
    @classmethod
    def validate_recons(cls, value):
        if set(value)-set(dscan.RECONS):raise ValueError('Only Huginn, Lachesis, Rook and Curse manual additions are supported')
        return value


def output(db, principal, scope, result, format='json', kind=None):
    keys.checked(db, principal, scope)
    if format == 'pdf':
        from app.services.integration_report_pdf import pdf_response
        response = pdf_response(kind, result)
        keys.checked(db, principal, scope)
        return response
    return {'schema_version': 'eqm.integration-tools.v1', 'result': result}


def avoids(db, names):
    return {navigation.resolve_system(db, name).system_id for name in names}


async def bounded(task):
    try:return await asyncio.wait_for(task, timeout=55)
    except asyncio.TimeoutError as exc:
        raise HTTPException(504, 'Integration operation timed out; saved evidence was retained', headers={'Retry-After': '60'}) from exc


@router.get('/market/items')
def items(q: str = Query(min_length=1, max_length=120), principal=Depends(scoped('market:read')), db: Session = Depends(get_db)):
    rows = db.execute(select(EveType.type_id, EveType.name).where(EveType.name.ilike('%'+q+'%')).order_by(EveType.name).limit(20))
    return output(db, principal, 'market:read', {'items': [dict(type_id=r.type_id, name=r.name) for r in rows]})


@router.post('/market/prices')
async def prices(body: MarketInput, principal=Depends(scoped('market:read')), db: Session = Depends(get_db)):
    if len(body.text.splitlines()) > 20 or len(market.parse_appraisal_lines(body.text)) > 20:
        raise HTTPException(422, 'Appraise at most 20 item lines per request')
    result = await bounded(market.appraise_market(db, body.text, list(dict.fromkeys(body.hubs))))
    return output(db, principal, 'market:read', result)


@router.get('/navigation/systems')
def systems(q: str = Query(min_length=1, max_length=120), principal=Depends(scoped('navigation:route')), db: Session = Depends(get_db)):
    return output(db, principal, 'navigation:route', navigation.search_systems(db, q, 20))


@router.post('/navigation/route')
async def route(body: GateRouteInput, principal=Depends(scoped('navigation:route')), db: Session = Depends(get_db)):
    try:
        result = await run_in_threadpool(navigation.plan_gate_route, db, body.origin, body.destination, highsec_only=body.highsec_only,
            prefer_safer=body.prefer_safer, avoid_system_ids=avoids(db, body.avoid_systems), context_gate_hops=body.context_gate_hops)
    except ValueError as exc:raise HTTPException(422, str(exc)) from exc
    if body.include_activity:result=await with_activity(db,principal,result,'navigation:route')
    return output(db, principal, 'navigation:route', result)


@router.get('/navigation/jump/ships')
def ships(principal=Depends(scoped('navigation:jump')), db: Session = Depends(get_db)):
    return output(db, principal, 'navigation:jump', [dict(key=k, name=s.name, type_id=s.type_id, ship_class=s.ship_class,
        fuel_type_name=s.fuel_type_name, base_range_ly=s.base_range_ly) for k,s in jump.JUMP_FREIGHTERS.items()])


@router.post('/navigation/jump/route')
async def jump_route(body: JumpInput, principal=Depends(scoped('navigation:jump')), db: Session = Depends(get_db)):
    modes={'green':'green','non-red':'avoid_red_only','any_station':'any','keepstar':'keepstar','pos_safe':'pos_safe'}
    mode=modes[body.routing] if body.routing else body.station_safety
    if body.routing and 'station_safety' in body.model_fields_set and body.station_safety!=mode:
        raise HTTPException(422,'Use routing or the legacy station_safety setting, not conflicting values')
    private=body.routing=='keepstar'
    if private:keys.checked(db,principal,'navigation:keepstar')
    try:
        if body.routing in ['green','non-red','any_station'] and jump.requires_keepstar(jump.ship_config(body.ship)):
            raise ValueError('Supercarriers and titans cannot dock at NPC stations. Choose keepstar or pos_safe routing.')
        result = await run_in_threadpool(jump.plan_jump_freighter_route, db, body.origin, body.destination, ship_name=body.ship,
            jump_drive_calibration=body.jump_drive_calibration, jump_fuel_conservation=body.jump_fuel_conservation,
            context_gate_hops=body.context_gate_hops, station_safety=mode, kill_filter=body.kill_filter,
            jump_activity_hours=body.jump_activity_hours, avoid_system_queries=body.avoid_systems, waypoint_queries=body.waypoints, public_only=not private)
    except ValueError as exc:raise HTTPException(422, str(exc)) from exc
    if body.include_activity:result=await with_activity(db,principal,result,'navigation:jump',jump=True,private=private)
    if private:
        keys.checked(db,principal,'navigation:keepstar')
        result={**result,'private':True}
    return output(db, principal, 'navigation:jump', result)


async def with_activity(db, principal, result, scope, jump=False, private=False):
    systems=route_activity.route_systems(result,jump)
    row,user=keys.checked(db,principal,scope)
    allowed='navigation:intel' in row.scopes and 'navigation:intel' in keys.available_scopes(db,user)
    due=route_activity.due_systems(db,systems)
    policy={'attempted':False,'due_systems':len(due),'max_refresh_systems':route_activity.MAX_REFRESH_SYSTEMS}
    from app.models.intel import IntelSourceCache
    from app.domain.intel import utc
    backoff=db.get(IntelSourceCache,'route-recent-kills:backoff',populate_existing=True)
    cooling=backoff and utc(backoff.expires_at)>keys.now()
    if due and allowed and cooling:
        policy.update(blocked_status=429,notice='Public kill source cooldown active; retained observations shown.')
    elif due and allowed:
        slot=None
        def authorize():
            keys.checked(db,principal,scope)
            keys.checked(db,principal,'navigation:intel')
            if private:keys.checked(db,principal,'navigation:keepstar')
        try:
            slot=claim_slot(db)
            keys.charge_refresh(db,principal,'navigation:intel')
            policy['attempted']=True
            await route_activity.refresh_recent(db,due,authorize)
        except HTTPException as exc:
            if exc.status_code not in (409,429,504):raise
            policy.update(blocked_status=exc.status_code,notice=str(exc.detail))
        finally:
            if slot:release_slot(db,slot)
    elif due:
        policy['notice']='Cached killmails only. Grant navigation:intel for bounded fresh kill lookups.'
    keys.checked(db,principal,scope)
    return {**result,'activity':route_activity.build(db,systems,policy)}


@router.get('/navigation/system-intel')
async def system_intel(system: str = Query(min_length=1, max_length=255), mode: Literal['pvp','industrial'] = 'pvp',
    hours: int = Query(24, ge=1, le=24), days: int = Query(30, ge=1, le=90),
    principal=Depends(scoped('navigation:intel')), db: Session = Depends(get_db)):
    slot = claim_slot(db)
    try:
        fn = gate.system_pvp_intel if mode == 'pvp' else gate.system_industrial_threat
        result = await bounded(fn(db, system, refresh_hours=hours, days=days, force_refresh=False))
        return output(db, principal, 'navigation:intel', result)
    except ValueError as exc:raise HTTPException(422, str(exc)) from exc
    finally:release_slot(db, slot)


@router.post('/navigation/gatecheck')
async def gatecheck(body: GatecheckInput, principal=Depends(scoped('navigation:intel')), db: Session = Depends(get_db)):
    slot = claim_slot(db)
    try:
        result = await bounded(gate.gatecheck_route(db, body.origin, body.destination,
            highsec_only=body.highsec_only, prefer_safer=body.prefer_safer, avoid_system_ids=avoids(db, body.avoid_systems),
            hours=body.hours, industrial_only=body.industrial_only))
        return output(db, principal, 'navigation:intel', result)
    except ValueError as exc:raise HTTPException(422, str(exc)) from exc
    finally:release_slot(db, slot)


async def public_local(db, principal, text):
    names = local_scan.parse_local(text)
    if len(names) > 250:raise ValueError('Integration Local Scan supports at most 250 unique pilots')
    slot = claim_slot(db)
    db.rollback()
    source = local_scan.ScanSource()
    try:
        result = await bounded(local_scan.enrich(names, source))
        keys.checked(db, principal, 'scans:local')
        return result
    finally:
        release_slot(db, slot)
        await source.close()


@router.post('/scans/local')
async def local(body: LocalInput, format: Literal['json','pdf'] = 'json', principal=Depends(scoped('scans:local')), db: Session = Depends(get_db)):
    try:return output(db, principal, 'scans:local', await public_local(db, principal, body.text), format, 'local')
    except ValueError as exc:raise HTTPException(422, str(exc)) from exc


@router.post('/scans/dscan')
async def directional(body: DscanInput, format: Literal['json','pdf'] = 'json', principal=Depends(scoped('scans:dscan')), db: Session = Depends(get_db)):
    try:
        objects, ignored = dscan.parse(body.text)
        if len(objects) > 1000:raise ValueError('Integration D-Scan supports at most 1,000 objects')
        result = dscan.summarize(db, objects, body.manual_recons)
        result.update(ignored=ignored, input_count=len(objects)+len(ignored))
    except ValueError as exc:raise HTTPException(422, str(exc)) from exc
    return output(db, principal, 'scans:dscan', result, format, 'dscan')
