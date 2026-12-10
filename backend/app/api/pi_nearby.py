"""Owner-selected navigation context for the P0 planet finder."""
import asyncio
import time
import httpx
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.auth import get_current_user
from app.api.esi import refresh_access_token
from app.api.planetary_industry import require_planetary_view
from app.db.session import get_db
from app.models import EsiToken, EveCharacter, EveSystem, EveType, User
from app.models.pi_resources import PiResourceProvider
from app.models.system_objects import EveSystemObject
from app.services.esi_client import EsiClient
from app.services.esi_scope_policy import effective_token_scopes
from app.services.permissions import can_view_section
from app.services.pi_resource_catalog import RESOURCE_NAMES, catalog, nearby_systems
from app.services.pi_resource_provider import TTL
from app.services.pi_resource_surveys import latest_cells, resolve_cells, visible_surveys

router = APIRouter()
LOCATION = 'esi-location.read_location.v1'
WAYPOINT = 'esi-ui.write_waypoint.v1'


def authorize(db, user):
    db.refresh(user)
    if user.deleted_at:
        raise HTTPException(403, 'Account is unavailable')
    require_planetary_view(user, db)


def own_links(db, user):
    return db.execute(select(EsiToken, EveCharacter).join(EveCharacter, EveCharacter.id == EsiToken.character_id)
        .where(EsiToken.user_id == user.id, EveCharacter.owner_user_id == user.id, EsiToken.revoked_at.is_(None))
        .order_by(EveCharacter.name, EsiToken.id.desc()).execution_options(populate_existing=True)).all()


def character_token(db, user, character_id, scope):
    authorize(db, user)
    if not can_view_section(user, 'navigation', db):
        raise HTTPException(403, 'Navigation permission is required for character locations and destinations')
    rows = [(t, c) for t, c in own_links(db, user) if c.character_id == character_id]
    if not rows:
        raise HTTPException(404, 'Choose one of your own linked characters')
    token = next((t for t, _ in rows if scope in effective_token_scopes(t, db)), None)
    if token is None:
        raise HTTPException(409, f'This character needs {scope}. Enable the scope and re-link through EVE SSO, or use a manual starting system.')
    return token, rows[0][1]


def recheck(db, user, character_id, token_id, scope):
    # A different token must never silently replace the authorization used before an await.
    token, character = character_token(db, user, character_id, scope)
    original = db.get(EsiToken, token_id, populate_existing=True)
    if original is None or original.revoked_at or original.user_id != user.id or original.character_id != character.id or scope not in effective_token_scopes(original, db):
        raise HTTPException(403, 'Character authorization changed. Reopen the planet finder.')
    return token, character


@router.get('/nearby-characters')
def choices(response: Response, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    authorize(db, user)
    response.headers['Cache-Control'] = 'private, no-store'
    navigation = can_view_section(user, 'navigation', db)
    grouped = {}
    for token, character in own_links(db, user):
        row = grouped.setdefault(character.character_id, dict(character_id=character.character_id, name=character.name, can_locate=False, can_set_destination=False))
        scopes = effective_token_scopes(token, db)
        row['can_locate'] |= navigation and LOCATION in scopes
        row['can_set_destination'] |= navigation and WAYPOINT in scopes
    return dict(main_character_id=user.main_character_id, characters=list(grouped.values()), navigation_allowed=navigation)


class NearbyRequest(BaseModel):
    resource_type_id: int = Field(gt=0, strict=True)
    character_id: int | None = Field(default=None, gt=0, strict=True)
    center: str = Field(default='', max_length=255)
    jumps: int = Field(default=3, ge=0, le=10)
    sort: str = Field(default='density', pattern='^(density|jumps)$')


@router.post('/nearby')
async def nearby(body: NearbyRequest, response: Response, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    authorize(db, user)
    response.headers['Cache-Control'] = 'private, no-store'
    resource_name = db.scalar(select(EveType.name).where(EveType.type_id == body.resource_type_id))
    resource = next((key for key, name in RESOURCE_NAMES.items() if name == resource_name), None)
    if resource is None:
        raise HTTPException(422, 'Choose a P0 resource from the local SDE')
    origin = dict(source='manual', character_id=None, character_name=None, checked_at=None)
    center = body.center.strip()
    if not center:
        character_id = body.character_id or user.main_character_id
        if not character_id:
            raise HTTPException(409, 'Select a character or enter a starting system. Set your default main character in Profile.')
        token, character = character_token(db, user, character_id, LOCATION)
        token_id = token.id
        try:
            access = await asyncio.wait_for(refresh_access_token(token), timeout=12)
            recheck(db, user, character_id, token_id, LOCATION)
            location = await asyncio.wait_for(EsiClient(access_token=access).get(f'/characters/{character_id}/location/'), timeout=12)
        except (TimeoutError, HTTPException, httpx.HTTPError) as exc:
            # Preserve access failures while keeping upstream bodies and tokens private.
            recheck(db, user, character_id, token_id, LOCATION)
            raise HTTPException(503, 'Character location is unavailable. Try again or enter a starting system.') from exc
        recheck(db, user, character_id, token_id, LOCATION)
        system_id = location.get('solar_system_id') if isinstance(location, dict) else None
        system = db.get(EveSystem, system_id) if type(system_id) is int else None
        if system is None:
            raise HTTPException(409, 'The character location is not in the local SDE. Enter a known starting system or update the SDE.')
        center = system.name
        origin.update(source='character', character_id=character_id, character_name=character.name,
            checked_at=datetime.now(timezone.utc).isoformat())
    try:
        distances = nearby_systems(db, center, body.jumps)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    center_system = db.scalar(select(EveSystem).where(EveSystem.system_id.in_([k for k, v in distances.items() if v == 0])))
    origin.update(system_id=center_system.system_id, system=center_system.name)
    planets = [p for p in catalog(db) if p['system_id'] in distances and resource in p['resources']]
    ids = [p['planet_id'] for p in planets]
    surveys = latest_cells(visible_surveys(db, user.id, ids)) if ids else {}
    providers = {p.planet_id: p for p in db.scalars(select(PiResourceProvider).where(PiResourceProvider.planet_id.in_(ids)))} if ids else {}
    rows = []
    for planet in planets:
        provider = providers.get(planet['planet_id'])
        density = resolve_cells(planet, provider, surveys)[resource]['density']
        rows.append({k: planet[k] for k in ['planet_id', 'name', 'planet_type', 'type_id', 'system', 'system_id', 'security', 'radius_km', 'diameter_km']} |
            dict(jumps=distances[planet['system_id']], density=density,
                provider_fetched_at=provider.fetched_at if provider else None,
                provider_stale=bool(provider and provider.fetched_at + TTL <= time.time())))
    def richness(row):
        return (row['density'] is None, -row['density']['value'] if row['density'] else 0)
    rows.sort(key=lambda r: (*richness(r), r['jumps'], r['name'].casefold(), r['planet_id']) if body.sort == 'density'
        else (r['jumps'], *richness(r), r['name'].casefold(), r['planet_id']))
    authorize(db, user)
    return dict(resource=resource, resource_name=resource_name, origin=origin, jumps=body.jumps, planets=rows[:50], total=len(rows), limit=50,
        note='Shortest SDE stargate distance, including the starting system; not a safe-route assessment. Unsurveyed planets are eligible by type, with unknown richness. Density is not extraction yield. Community observation dates are unknown; fetched time is separate.')


class DestinationRequest(BaseModel):
    character_id: int = Field(gt=0, strict=True)
    planet_id: int = Field(gt=0, strict=True)
    clear_other_waypoints: bool = Field(default=False, strict=True)


@router.post('/nearby-destination')
async def destination(body: DestinationRequest, response: Response, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    response.headers['Cache-Control'] = 'private, no-store'
    token, character = character_token(db, user, body.character_id, WAYPOINT)
    planet = db.get(EveSystemObject, body.planet_id)
    from app.services.pi_catalog import PLANET_TYPES
    if planet is None or planet.kind != 'planet' or planet.type_id not in PLANET_TYPES or db.get(EveSystem, planet.system_id) is None:
        raise HTTPException(422, 'Choose a planet from the local PI catalog')
    token_id, system_id, character_name = token.id, planet.system_id, character.name
    try:
        access = await asyncio.wait_for(refresh_access_token(token), timeout=12)
    except (TimeoutError, HTTPException, httpx.HTTPError) as exc:
        recheck(db, user, body.character_id, token_id, WAYPOINT)
        raise HTTPException(503, 'EVE authorization is unavailable. Re-link the character or try again.') from exc
    recheck(db, user, body.character_id, token_id, WAYPOINT)
    try:
        await asyncio.wait_for(EsiClient(access_token=access).post('/ui/autopilot/waypoint/', None,
            params=dict(destination_id=system_id, clear_other_waypoints=str(body.clear_other_waypoints).lower(), add_to_beginning='false')), timeout=12)
    except (TimeoutError, HTTPException, httpx.HTTPError) as exc:
        recheck(db, user, body.character_id, token_id, WAYPOINT)
        raise HTTPException(503, 'Destination delivery could not be confirmed. Check your EVE route before retrying.') from exc
    recheck(db, user, body.character_id, token_id, WAYPOINT)
    return dict(status='sent', destination_id=system_id, character_name=character_name)
