from __future__ import annotations

import asyncio
import uuid
from datetime import datetime, timezone
from typing import Any
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import delete, select
from sqlalchemy.orm import Session, selectinload

from app.api.auth import get_current_user
from app.api.characters import can_sync_character_data, visible_characters
from app.api.esi import (
    apply_type_metadata,
    corporation_role_names,
    apply_type_names,
    get_linked_token,
    refresh_access_token,
    require_scope,
    token_scopes,
)
from app.db.session import SessionLocal, get_db
from app.models import (
    EsiSyncJob,
    EsiToken,
    EveCharacter,
    EvePlanetSchematic,
    EvePlanetSchematicInput,
    EveSystem,
    EveType,
    PlanetaryColony,
    PlanetaryLink,
    PlanetaryPin,
    PlanetaryRoute,
    User,
)
from app.models.enums import SyncStatus
from app.services.esi_client import EsiClient, gather_esi
from app.services.permissions import can_view_section, role_rank, ROLE_RANK
from app.services.pi_character_scope import character_scopes, scoped_payload, verified_corporations
from app.services.planetary_analytics import record_planetary_production_snapshot
from app.services.planetary_industry import (
    DEFAULT_DECAY_FACTOR,
    DEFAULT_NOISE_FACTOR,
    extractor_dogma_factors,
    extractor_program_projection,
)
from app.services.planetary_simulation import (
    SimulationPin,
    SimulationRoute,
    SimulationSchematic,
    known_pin_capacity_m3,
)
from app.services.planetary_simulation_engine import simulate_colony_with_engine
from app.services.pi_supply import hangar_snapshot, native_calculation

router = APIRouter(prefix="/planetary-industry", tags=["planetary-industry"])

PLANET_SCOPE = "esi-planets.manage_planets.v1"
PLANETARY_SYNC_JOBS: dict[str, dict[str, Any]] = {}


class ChainPriceRequest(BaseModel):
    hub: Literal["jita", "amarr", "hek", "dodixie", "rens"] = "jita"
    type_ids: list[int] = Field(min_length=1, max_length=9)


@router.post("/chain-prices")
async def load_chain_prices(body: ChainPriceRequest, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    require_planetary_view(current_user, db)
    allowed = set(db.scalars(select(EvePlanetSchematic.output_type_id)))
    allowed.update(db.scalars(select(EvePlanetSchematicInput.type_id)))
    if any(type(t) is not int or t <= 0 or t not in allowed for t in body.type_ids):
        raise HTTPException(422, "Choose PI commodities from the local SDE")
    from app.services.pi_chain_prices import chain_prices
    db.commit()
    quotes = await chain_prices(sorted(set(body.type_ids)), body.hub)
    db.refresh(current_user)
    if current_user.deleted_at:
        raise HTTPException(403, "Account is unavailable")
    require_planetary_view(current_user, db)
    return {"hub": body.hub, "quotes": quotes, "basis": "Minimum sell at the selected NPC trade-hub station, from complete ESI order books"}


@router.post("/overview-prices")
async def load_overview_prices(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    require_planetary_view(current_user, db)
    from app.services.pi_overview_prices import overview_prices
    result = await overview_prices(db)
    db.refresh(current_user)
    if current_user.deleted_at:
        raise HTTPException(403, "Account is unavailable")
    require_planetary_view(current_user, db)
    # The shared cache is public, but this view only needs PI commodity prices.
    type_ids = set(db.scalars(select(EvePlanetSchematic.output_type_id)))
    type_ids.update(db.scalars(select(EvePlanetSchematicInput.type_id)))
    return {**result, "prices": {key: value for key, value in result["prices"].items() if int(key) in type_ids}}


@router.get("/inventory-hangars")
def inventory_hangars(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    require_planetary_view(current_user, db)
    return {**hangar_snapshot(current_user, db), "viewer_id": current_user.id}


@router.get("/supply-report")
async def supply_report(character_scope: str = Query("mine", pattern="^(mine|corp|all)$"), character_id: int | None = Query(None, gt=0),
                  target_type_id: int | None = Query(None, gt=0), hangar_id: str | None = Query(None, max_length=100),
                  current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    require_planetary_view(current_user, db)
    selected = None
    if hangar_id:
        selected = next((h for h in hangar_snapshot(current_user, db)["hangars"] if h["id"] == hangar_id), None)
        if selected is None:
            raise HTTPException(404, "Hangar is unavailable or not visible")
    payload = scoped_payload(await list_planetary_industry(current_user, db), character_scope, character_id)
    payload["hangar_stock"] = selected["items"] if selected else {}
    extra = ["--target-type-id", str(target_type_id)] if target_type_id else []
    result = await asyncio.to_thread(native_calculation, "pi-shortage", payload, extra)
    result["inventory_source"] = {"id": selected["id"], "name": selected["name"]} if selected else None
    if selected:
        result["caveats"].append("Selected hangar inventory is a cached asset snapshot, not live ESI stock; hauling to factories is required.")
    return result


class ProductionRequest(BaseModel):
    schematic_id: int = Field(gt=0)
    factories: int = Field(default=1, ge=1, le=10000)
    inventory: dict[int, int] = Field(default_factory=dict, max_length=128)
    feed_tier: int | None = Field(default=None, ge=0, le=3)
    stage_factories: dict[int, int] = Field(default_factory=dict, max_length=128)


@router.post("/production-calculator")
def production_calculator(payload: ProductionRequest, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    require_planetary_view(current_user, db)
    if any(key <= 0 or value < 0 or value > 10**12 for key, value in payload.inventory.items()):
        raise HTTPException(422, "Ingredient quantities must be between 0 and 1 trillion")
    recipe = db.get(EvePlanetSchematic, payload.schematic_id)
    if recipe is None:
        raise HTTPException(404, "PI recipe not found; import the SDE schematic catalog")
    if any(key <= 0 or count < 1 or count > 10000 for key, count in payload.stage_factories.items()):
        raise HTTPException(422, "Each recipe needs 1 to 10,000 factories")
    if payload.feed_tier is not None:
        catalog = db.scalars(select(EvePlanetSchematic).options(selectinload(EvePlanetSchematic.inputs))).all()
        return native_calculation("pi-production-chain", {
            "target_id": payload.schematic_id, "feed_tier": payload.feed_tier,
            "inventory": payload.inventory,
            "factories": {**payload.stage_factories, payload.schematic_id: payload.factories},
            "recipes": [{"id": r.schematic_id, "output_type_id": r.output_type_id,
                         "output_quantity": r.output_quantity, "cycle_time": r.cycle_time,
                         "inputs": [{"type_id": i.type_id, "quantity": i.quantity} for i in r.inputs]}
                        for r in catalog],
        })
    return native_calculation("pi-production", {
        "cycle_time": recipe.cycle_time, "output_quantity": recipe.output_quantity,
        "inputs": [{"type_id": i.type_id, "quantity": i.quantity} for i in recipe.inputs],
        "factories": payload.factories, "inventory": payload.inventory,
    })


def parse_datetime(value: Any) -> datetime | None:
    if not value:
        return None
    if isinstance(value, datetime):
        return value
    text = str(value).replace("Z", "+00:00")
    try:
        parsed = datetime.fromisoformat(text)
    except ValueError:
        return None
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)


def iso(value: Any) -> str | None:
    return value.isoformat() if value else None


def require_planetary_view(user: User, db: Session) -> None:
    if not can_view_section(user, "planetary_industry", db):
        raise HTTPException(status_code=403, detail="Planetary Industry permission is required")


def type_map(db: Session, type_ids: set[int]) -> dict[int, EveType]:
    if not type_ids:
        return {}
    return {
        row.type_id: row
        for row in db.scalars(select(EveType).where(EveType.type_id.in_(type_ids))).all()
    }


def serialize_schematic(schematic: EvePlanetSchematic) -> dict[str, Any]:
    return {
        "id": schematic.schematic_id,
        "name": schematic.name,
        "cycle_time": schematic.cycle_time,
        "output": {
            "type_id": schematic.output_type_id,
            "name": schematic.output_type.name,
            "quantity": schematic.output_quantity,
            "volume": float(schematic.output_type.volume or 0),
        },
        "inputs": [
            {
                "type_id": item.type_id,
                "name": item.item_type.name,
                "quantity": item.quantity,
                "volume": float(item.item_type.volume or 0),
            }
            for item in sorted(schematic.inputs, key=lambda row: row.item_type.name)
        ],
    }


def pin_status(pin: PlanetaryPin, now: datetime) -> str:
    if pin.expiry_time is None:
        return "online"
    expiry = pin.expiry_time
    if expiry.tzinfo is None:
        expiry = expiry.replace(tzinfo=timezone.utc)
    if expiry <= now:
        return "expired"
    if (expiry - now).total_seconds() <= 24 * 60 * 60:
        return "expiring"
    return "active"


def serialize_colony(db: Session, colony: PlanetaryColony) -> dict[str, Any]:
    now = datetime.now(timezone.utc)
    type_ids = {
        pin.type_id for pin in colony.pins
    } | {
        pin.extractor_product_type_id
        for pin in colony.pins
        if pin.extractor_product_type_id
    } | {
        route.content_type_id for route in colony.routes
    }
    for pin in colony.pins:
        type_ids.update(int(item["type_id"]) for item in pin.contents_json if item.get("type_id"))

    extractor_type_ids = {
        pin.type_id for pin in colony.pins if pin.extractor_cycle_time is not None
    }
    dogma_factors = extractor_dogma_factors(db, extractor_type_ids)
    schematic_ids = {pin.schematic_id for pin in colony.pins if pin.schematic_id is not None}
    schematics = {
        row.schematic_id: row
        for row in db.scalars(
            select(EvePlanetSchematic)
            .where(EvePlanetSchematic.schematic_id.in_(schematic_ids))
            .options(
                selectinload(EvePlanetSchematic.output_type),
                selectinload(EvePlanetSchematic.inputs).selectinload(EvePlanetSchematicInput.item_type),
            )
        ).all()
    } if schematic_ids else {}
    for schematic in schematics.values():
        type_ids.add(schematic.output_type_id)
        type_ids.update(item.type_id for item in schematic.inputs)
    types = type_map(db, type_ids)

    simulation_pins: list[SimulationPin] = []
    for pin in colony.pins:
        schematic = schematics.get(pin.schematic_id)
        simulation_schematic = SimulationSchematic(
            cycle_time=int(schematic.cycle_time),
            inputs={item.type_id: int(item.quantity) for item in schematic.inputs},
            output_type_id=schematic.output_type_id,
            output_quantity=int(schematic.output_quantity),
        ) if schematic else None
        type_name = pin.pin_type.name if pin.pin_type else f"Type {pin.type_id}"
        capacity = known_pin_capacity_m3(type_name)
        kind = "extractor" if pin.extractor_cycle_time is not None else "factory" if schematic else "storage" if capacity is not None else "infrastructure"
        decay_factor, noise_factor, _ = dogma_factors.get(
            pin.type_id,
            (DEFAULT_DECAY_FACTOR, DEFAULT_NOISE_FACTOR, "documented_default"),
        )
        simulation_pins.append(
            SimulationPin(
                pin_id=pin.pin_id,
                kind=kind,
                contents={
                    int(item["type_id"]): int(item.get("amount") or 0)
                    for item in pin.contents_json
                    if item.get("type_id")
                },
                capacity_m3=capacity,
                schematic=simulation_schematic,
                last_cycle_start=pin.last_cycle_start,
                install_time=pin.install_time,
                expiry_time=pin.expiry_time,
                extractor_cycle_time=pin.extractor_cycle_time,
                extractor_product_type_id=pin.extractor_product_type_id,
                extractor_quantity_per_cycle=pin.extractor_qty_per_cycle,
                extractor_decay_factor=decay_factor,
                extractor_noise_factor=noise_factor,
            )
        )
    simulation = simulate_colony_with_engine(
        checkpoint_at=colony.esi_last_update,
        projected_at=now,
        pins=simulation_pins,
        routes=[
            SimulationRoute(
                source_pin_id=route.source_pin_id,
                destination_pin_id=route.destination_pin_id,
                content_type_id=route.content_type_id,
                quantity=int(route.quantity or 0),
            )
            for route in colony.routes
        ],
        type_volumes={type_id: float(item.volume or 0) for type_id, item in types.items()},
    )

    def serialize_contents(contents: dict[int, int]) -> list[dict[str, Any]]:
        return [
            {
                "type_id": type_id,
                "name": types[type_id].name if type_id in types else f"Type {type_id}",
                "amount": amount,
                "volume": float(types[type_id].volume or 0) if type_id in types else 0,
            }
            for type_id, amount in sorted(
                contents.items(),
                key=lambda item: (types[item[0]].name if item[0] in types else f"Type {item[0]}").casefold(),
            )
            if amount > 0
        ]

    inbound_pins = {route.destination_pin_id for route in colony.routes}
    pins: list[dict[str, Any]] = []
    expired_extractors = 0
    expiring_extractors = 0
    total_daily_output = 0.0

    for pin in sorted(colony.pins, key=lambda row: (row.pin_type.name if row.pin_type else "", row.pin_id)):
        observed_status = pin_status(pin, now)
        is_extractor = pin.extractor_cycle_time is not None
        is_factory = pin.schematic_id is not None
        if is_extractor and observed_status == "expired":
            expired_extractors += 1
        elif is_extractor and observed_status == "expiring":
            expiring_extractors += 1
        decay_factor, noise_factor, projection_source = dogma_factors.get(
            pin.type_id,
            (DEFAULT_DECAY_FACTOR, DEFAULT_NOISE_FACTOR, "documented_default"),
        )
        extractor_projection = extractor_program_projection(
            install_time=pin.install_time,
            expiry_time=pin.expiry_time,
            cycle_time=pin.extractor_cycle_time,
            quantity_per_cycle=pin.extractor_qty_per_cycle,
            decay_factor=decay_factor,
            noise_factor=noise_factor,
            now=now,
        )
        if pin.extractor_cycle_time and pin.extractor_qty_per_cycle and observed_status != "expired":
            total_daily_output += float(extractor_projection["average_daily_output"])

        observed_map = {
            int(item["type_id"]): int(item.get("amount") or 0)
            for item in pin.contents_json
            if item.get("type_id")
        }
        pin_projection = simulation["pins"].get(pin.pin_id, {})
        projected_map = pin_projection.get("contents", observed_map)
        observed_contents = serialize_contents(observed_map)
        projected_contents = serialize_contents(projected_map)
        observed_volume = sum(item["amount"] * item["volume"] for item in observed_contents)
        projected_volume = sum(item["amount"] * item["volume"] for item in projected_contents)
        projected_status = pin_projection.get("status", observed_status)
        schematic = schematics.get(pin.schematic_id)
        pins.append(
            {
                "pin_id": pin.pin_id,
                "type_id": pin.type_id,
                "type_name": pin.pin_type.name if pin.pin_type else f"Type {pin.type_id}",
                "latitude": pin.latitude,
                "longitude": pin.longitude,
                "install_time": iso(pin.install_time),
                "expiry_time": iso(pin.expiry_time),
                "last_cycle_start": iso(pin.last_cycle_start),
                "status": observed_status,
                "projected_status": projected_status,
                "content_source": "projected" if simulation["is_projection"] else "observed",
                "schematic_id": pin.schematic_id,
                "schematic": serialize_schematic(schematic) if schematic else None,
                "is_factory": is_factory,
                "is_extractor": is_extractor,
                "has_inbound_route": pin.pin_id in inbound_pins,
                "contents": projected_contents,
                "observed_contents": observed_contents,
                "stored_volume": projected_volume,
                "capacity_m3": known_pin_capacity_m3(pin.pin_type.name if pin.pin_type else ""),
                "observed_stored_volume": observed_volume,
                "projected_produced": serialize_contents(pin_projection.get("produced", {})),
                "projected_blocked": serialize_contents(pin_projection.get("blocked", {})),
                "extractor": {
                    "cycle_time": pin.extractor_cycle_time,
                    "head_radius": pin.extractor_head_radius,
                    "head_count": len(pin.extractor_heads_json),
                    "product_type_id": pin.extractor_product_type_id,
                    "product_name": types.get(pin.extractor_product_type_id).name if pin.extractor_product_type_id and types.get(pin.extractor_product_type_id) else None,
                    "qty_per_cycle": pin.extractor_qty_per_cycle,
                    "cycle_count": extractor_projection["cycle_count"],
                    "projected_program_output": extractor_projection["program_output"],
                    "projected_daily_output": extractor_projection["average_daily_output"],
                    "projected_remaining_output": extractor_projection["remaining_output"],
                    "projection_source": projection_source,
                } if is_extractor else None,
            }
        )

    starved_factories = sum(
        1 for pin in pins if pin["is_factory"] and pin["projected_status"] in {"starved", "blocked"}
    )
    checkpoint = simulation["checkpoint_at"]
    checkpoint_age_minutes = max(0, int((now - checkpoint).total_seconds() // 60)) if checkpoint else None
    projection_warning = None
    if checkpoint is None:
        projection_warning = "No ESI checkpoint is available; showing observed inventory only."
    elif simulation["truncated"]:
        projection_warning = "Projection stopped at its safety limit; sync the colony for a newer checkpoint."
    elif checkpoint_age_minutes is not None and checkpoint_age_minutes >= 24 * 60:
        projection_warning = "This projection begins from an ESI checkpoint more than 24 hours old; manual transfers may not be reflected."
    if simulation.get("engine_used") == "python-fallback":
        projection_warning = "Rust projection was unavailable, so this result used the Python fallback."

    return {
        "id": colony.id,
        "character_id": colony.character_id,
        "character_eve_id": colony.character.character_id,
        "character_name": colony.character.name,
        "character_portrait_url": colony.character.portrait_url,
        "planet_id": colony.planet_id,
        "planet_name": colony.planet_name,
        "planet_type": colony.planet_type,
        "solar_system_id": colony.solar_system_id,
        "solar_system_name": colony.system.name if colony.system else None,
        "security_status": colony.system.security_status if colony.system else None,
        "upgrade_level": colony.upgrade_level,
        "num_pins": colony.num_pins,
        "esi_last_update": iso(colony.esi_last_update),
        "last_synced_at": iso(colony.last_synced_at),
        "link_count": len(colony.links),
        "route_count": len(colony.routes),
        "projection": {
            "checkpoint_at": iso(simulation["checkpoint_at"]),
            "projected_at": iso(simulation["projected_at"]),
            "is_projection": simulation["is_projection"],
            "events_processed": simulation["events_processed"],
            "truncated": simulation["truncated"],
            "checkpoint_age_minutes": checkpoint_age_minutes,
            "warning": projection_warning,
            "engine_requested": simulation.get("engine_requested", "python"),
            "engine_used": simulation.get("engine_used", "python"),
            "engine_shadow_match": simulation.get("engine_shadow_match"),
        },
        "summary": {
            "extractors": sum(1 for pin in colony.pins if pin.extractor_cycle_time is not None),
            "expired_extractors": expired_extractors,
            "expiring_extractors": expiring_extractors,
            "factories": sum(1 for pin in colony.pins if pin.schematic_id is not None),
            "starved_factories": starved_factories,
            "stored_volume": sum(pin["stored_volume"] for pin in pins),
            "observed_stored_volume": sum(pin["observed_stored_volume"] for pin in pins),
            "projected_daily_output": total_daily_output,
        },
        "pins": pins,
        "routes": [
            {
                "route_id": route.route_id,
                "source_pin_id": route.source_pin_id,
                "destination_pin_id": route.destination_pin_id,
                "content_type_id": route.content_type_id,
                "content_name": types.get(route.content_type_id).name if types.get(route.content_type_id) else f"Type {route.content_type_id}",
                "quantity": route.quantity,
                "waypoints": route.waypoints_json,
            }
            for route in colony.routes
        ],
    }

def sync_token_payload(db: Session, user: User, character_ids: set[int]) -> list[dict[str, Any]]:
    rows = db.execute(
        select(EsiToken, EveCharacter)
        .join(EveCharacter, EveCharacter.id == EsiToken.character_id)
        .where(EsiToken.revoked_at.is_(None), EsiToken.character_id.in_(character_ids) if character_ids else False)
        .order_by(EveCharacter.name, EsiToken.created_at.desc())
    ).all()
    result: list[dict[str, Any]] = []
    seen: set[int] = set()
    for token, character in rows:
        if character.id in seen:
            continue
        seen.add(character.id)
        result.append(
            {
                "token_id": token.id,
                "character_id": character.id,
                "character_eve_id": character.character_id,
                "character_name": character.name,
                "has_scope": PLANET_SCOPE in token_scopes(token),
                "can_sync": can_sync_character_data(user, character, token, db) and not character.sync_opt_out,
            }
        )
    return result


@router.get("")
async def list_planetary_industry(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    require_planetary_view(current_user, db)
    characters = visible_characters(current_user, db)
    rank = role_rank(current_user, db)
    authorized_corps, verification_failed = set(), False
    if rank >= ROLE_RANK["director"]:
        own_ids = {row.id for row in characters if row.owner_user_id == current_user.id}
        tokens = db.scalars(select(EsiToken).where(EsiToken.user_id == current_user.id,
            EsiToken.character_id.in_(own_ids), EsiToken.revoked_at.is_(None))).all()

        async def check_corporate_roles(token, character):
            if character.corporation is None:
                return False
            client = EsiClient(await refresh_access_token(token))
            db.commit()
            roles = corporation_role_names(await client.get(f"/characters/{character.character_id}/roles/"))
            affiliation = await client.get(f"/characters/{character.character_id}/")
            return bool(roles - {"none", ""}) and affiliation.get("corporation_id") == character.corporation.corporation_id

        authorized_corps, verification_failed = await verified_corporations(characters, tokens, current_user.id, check_corporate_roles)
    scopes = character_scopes(characters, current_user.id, rank, authorized_corps)
    return await asyncio.to_thread(build_planetary_payload, current_user, db, characters, scopes, verification_failed)


def build_planetary_payload(current_user, db, characters, scopes, verification_failed):
    allowed_ids = {id for scope in scopes for id in scope["character_ids"]}
    characters = [row for row in characters if row.id in allowed_ids]
    character_ids = {row.id for row in characters}
    colonies = db.scalars(
        select(PlanetaryColony)
        .where(PlanetaryColony.character_id.in_(character_ids) if character_ids else False)
        .options(
            selectinload(PlanetaryColony.character),
            selectinload(PlanetaryColony.system),
            selectinload(PlanetaryColony.pins).selectinload(PlanetaryPin.pin_type),
            selectinload(PlanetaryColony.links),
            selectinload(PlanetaryColony.routes),
        )
        .order_by(PlanetaryColony.planet_name)
    ).all()
    payload = [serialize_colony(db, colony) for colony in colonies]
    from app.models.system_objects import EveSystemObject
    radii = dict(db.execute(select(EveSystemObject.object_id, EveSystemObject.radius).where(
        EveSystemObject.kind == "planet", EveSystemObject.object_id.in_({row["planet_id"] for row in payload}),
    )).all()) if payload else {}
    for row in payload:
        radius = radii.get(row["planet_id"])
        row["radius_km"] = radius / 1000 if radius and radius > 0 else None
        row["diameter_km"] = radius * 2 / 1000 if radius and radius > 0 else None
    from app.services.pi_resource_surveys import visible_surveys, latest_sizes, resolve_size
    sizes = latest_sizes(visible_surveys(db, current_user.id, [row["planet_id"] for row in payload]))
    for row in payload:
        row["reported_size"] = resolve_size(row["planet_id"], sizes)
    account_ids = {row.owner_user_id for row in characters if row.owner_user_id is not None}
    accounts = {row.id: row.display_name for row in db.scalars(select(User).where(
        User.id.in_(account_ids), User.deleted_at.is_(None),
    )).all()} if account_ids else {}
    schematic_catalog = db.scalars(
        select(EvePlanetSchematic)
        .options(
            selectinload(EvePlanetSchematic.output_type),
            selectinload(EvePlanetSchematic.inputs).selectinload(EvePlanetSchematicInput.item_type),
        )
        .order_by(EvePlanetSchematic.name, EvePlanetSchematic.schematic_id)
    ).all()
    return {
        "as_of": datetime.now(timezone.utc).isoformat(),
        "character_scopes": scopes,
        "corporation_scope_notice": ("Some corporate roles could not be verified; unverified corporations are excluded." if verification_failed else None),
        "characters": [
            {"id": row.id, "name": row.name, "portrait_url": row.portrait_url,
             "account_id": row.owner_user_id,
             "account_name": accounts.get(row.owner_user_id)}
            for row in characters
        ],
        "sync_tokens": sync_token_payload(db, current_user, character_ids),
        "schematics": [serialize_schematic(row) for row in schematic_catalog],
        "colonies": payload,
        "summary": {
            "colonies": len(payload),
            "characters": len({row["character_id"] for row in payload}),
            "expired_extractors": sum(row["summary"]["expired_extractors"] for row in payload),
            "expiring_extractors": sum(row["summary"]["expiring_extractors"] for row in payload),
            "starved_factories": sum(row["summary"]["starved_factories"] for row in payload),
            "stored_volume": sum(row["summary"]["stored_volume"] for row in payload),
        },
    }


async def sync_planetary_industry_for_token(
    token_id: int,
    current_user: User,
    db: Session,
    *,
    allow_opt_out_override: bool = True,
    quartermaster_sync: bool = False,
) -> dict[str, Any]:
    token, character = get_linked_token(db, token_id)
    if quartermaster_sync:
        from app.services.quartermaster_sync import eligible
        if not eligible(db, current_user, token, character, "planets"):
            raise HTTPException(status_code=403, detail="Quartermaster cannot refresh this planetary authorization")
    elif not can_sync_character_data(current_user, character, token, db):
        raise HTTPException(status_code=403, detail="You cannot sync PI for this character")
    if character.sync_opt_out and not allow_opt_out_override:
        return {"status": "skipped", "character_name": character.name, "reason": "Character opted out"}
    require_scope(token, PLANET_SCOPE, f"Reading planetary colonies for {character.name}")

    job = EsiSyncJob(
        token_id=token.id,
        sync_type="character_planetary_industry",
        status=SyncStatus.RUNNING,
        started_at=datetime.now(timezone.utc),
    )
    db.add(job)
    db.flush()
    access_token = await refresh_access_token(token)
    client = EsiClient(access_token=access_token)
    try:
        summaries = await client.get(f"/characters/{character.character_id}/planets/") or []
        fetch_slots = asyncio.Semaphore(4)

        async def fetch_layout(summary):
            async with fetch_slots:
                return await fetch_layout_detail(summary)

        async def fetch_layout_detail(summary):
            planet_id = int(summary["planet_id"])
            detail = await client.get(f"/characters/{character.character_id}/planets/{planet_id}/") or {}
            planet_name = local_planet_name(db, planet_id)
            return summary, detail, planet_name

        # Fetch independent planets concurrently; all ORM work stays in this
        # task/session. Cancel and join siblings before surfacing a failure.
        layouts = await gather_esi(*(fetch_layout(summary) for summary in summaries))
        type_ids: set[int] = set()
        for summary, detail, planet_name in layouts:
            for pin in detail.get("pins", []) or []:
                type_ids.add(int(pin["type_id"]))
                type_ids.update(int(item["type_id"]) for item in pin.get("contents", []) or [])
                extractor = pin.get("extractor_details") or {}
                if extractor.get("product_type_id"):
                    type_ids.add(int(extractor["product_type_id"]))
            type_ids.update(int(route["content_type_id"]) for route in detail.get("routes", []) or [])

        await apply_type_names(client, db, type_ids)
        await apply_type_metadata(client, db, type_ids, max_fetch=150)
        db.execute(delete(PlanetaryColony).where(PlanetaryColony.character_id == character.id))
        now = datetime.now(timezone.utc)
        pin_count = 0
        route_count = 0
        for summary, detail, planet_name in layouts:
            colony = PlanetaryColony(
                character_id=character.id,
                planet_id=int(summary["planet_id"]),
                planet_name=planet_name,
                planet_type=summary.get("planet_type"),
                solar_system_id=summary.get("solar_system_id"),
                upgrade_level=int(summary.get("upgrade_level") or 0),
                num_pins=int(summary.get("num_pins") or len(detail.get("pins", []) or [])),
                esi_last_update=parse_datetime(summary.get("last_update")),
                last_synced_at=now,
            )
            db.add(colony)
            db.flush()
            for pin in detail.get("pins", []) or []:
                extractor = pin.get("extractor_details") or {}
                factory = pin.get("factory_details") or {}
                db.add(
                    PlanetaryPin(
                        colony_id=colony.id,
                        pin_id=int(pin["pin_id"]),
                        type_id=int(pin["type_id"]),
                        latitude=pin.get("latitude"),
                        longitude=pin.get("longitude"),
                        install_time=parse_datetime(pin.get("install_time")),
                        expiry_time=parse_datetime(pin.get("expiry_time")),
                        last_cycle_start=parse_datetime(pin.get("last_cycle_start")),
                        schematic_id=factory.get("schematic_id") or pin.get("schematic_id"),
                        extractor_cycle_time=extractor.get("cycle_time"),
                        extractor_head_radius=extractor.get("head_radius"),
                        extractor_product_type_id=extractor.get("product_type_id"),
                        extractor_qty_per_cycle=extractor.get("qty_per_cycle"),
                        contents_json=pin.get("contents", []) or [],
                        extractor_heads_json=extractor.get("heads", []) or [],
                    )
                )
                pin_count += 1
            for link in detail.get("links", []) or []:
                db.add(
                    PlanetaryLink(
                        colony_id=colony.id,
                        source_pin_id=int(link["source_pin_id"]),
                        destination_pin_id=int(link["destination_pin_id"]),
                        link_level=int(link.get("link_level") or 0),
                    )
                )
            for route in detail.get("routes", []) or []:
                db.add(
                    PlanetaryRoute(
                        colony_id=colony.id,
                        route_id=int(route["route_id"]),
                        source_pin_id=int(route["source_pin_id"]),
                        destination_pin_id=int(route["destination_pin_id"]),
                        content_type_id=int(route["content_type_id"]),
                        quantity=float(route.get("quantity") or 0),
                        waypoints_json=route.get("waypoints", []) or [],
                    )
                )
                route_count += 1
        db.flush()
        snapshot_count = record_planetary_production_snapshot(db, character.id, now)
        character.last_synced_at = now
        job.status = SyncStatus.SUCCESS
        job.finished_at = now
        job.message = f"Synced {len(layouts)} colonies, {pin_count} pins, {route_count} routes, and {snapshot_count} production observations for {character.name}."
        db.commit()
        return {
            "status": "synced",
            "character_id": character.id,
            "character_name": character.name,
            "colony_count": len(layouts),
            "pin_count": pin_count,
            "production_observations": snapshot_count,
            "job_id": job.id,
        }
    except Exception as exc:
        db.rollback()
        db.add(
            EsiSyncJob(
                token_id=token.id,
                sync_type="character_planetary_industry",
                status=SyncStatus.FAILED,
                started_at=datetime.now(timezone.utc),
                finished_at=datetime.now(timezone.utc),
                message=str(exc),
            )
        )
        db.commit()
        raise


def planetary_sync_job_payload(job: dict[str, Any]) -> dict[str, Any]:
    return {key: value for key, value in job.items() if key != "user_id"}


async def run_planetary_sync_job(job_id: str, token_id: int, user_id: int) -> None:
    job = PLANETARY_SYNC_JOBS[job_id]
    job["status"] = "running"
    job["current_sync_kind"] = "planets"
    try:
        with SessionLocal() as db:
            user = db.get(User, user_id)
            if user is None:
                raise RuntimeError("The user that started this PI sync no longer exists.")
            token, character = get_linked_token(db, token_id)
            job["current_character_name"] = character.name
            result = await sync_planetary_industry_for_token(token.id, user, db)
            job["success_count"] = 1
            job["results"] = [result]
    except Exception as exc:
        detail = getattr(exc, "detail", None) or str(exc)
        job["failed_count"] = 1
        job["errors"] = [str(detail)]
    finally:
        job["processed_count"] = 1
        job["current_character_name"] = None
        job["current_sync_kind"] = None
        job["status"] = "complete" if job["failed_count"] == 0 else "failed"
        job["completed_at"] = datetime.now(timezone.utc).isoformat()


@router.post("/sync/{token_id:int}")
async def sync_planetary_industry(
    token_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    require_planetary_view(current_user, db)
    token, character = get_linked_token(db, token_id)
    if not can_sync_character_data(current_user, character, token, db):
        raise HTTPException(status_code=403, detail="You cannot sync PI for this character")
    require_scope(token, PLANET_SCOPE, f"Reading planetary colonies for {character.name}")
    job_id = uuid.uuid4().hex
    PLANETARY_SYNC_JOBS[job_id] = {
        "job_id": job_id,
        "user_id": current_user.id,
        "status": "queued",
        "total_count": 1,
        "processed_count": 0,
        "success_count": 0,
        "failed_count": 0,
        "skipped_count": 0,
        "current_character_name": character.name,
        "current_sync_kind": "planets",
        "results": [],
        "errors": [],
        "completed_at": None,
    }
    asyncio.create_task(run_planetary_sync_job(job_id, token_id, current_user.id))
    return planetary_sync_job_payload(PLANETARY_SYNC_JOBS[job_id])


@router.get("/sync/jobs/{job_id}")
def get_planetary_sync_job(
    job_id: str,
    current_user: User = Depends(get_current_user),
) -> dict[str, Any]:
    job = PLANETARY_SYNC_JOBS.get(job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="PI sync job was not found. It may have been cleared by a backend restart.")
    if job["user_id"] != current_user.id and current_user.role not in {"host", "admin"}:
        raise HTTPException(status_code=403, detail="You cannot view this PI sync job")
    return planetary_sync_job_payload(job)


def local_planet_name(db: Session, planet_id: int) -> str:
    from app.models.system_objects import EveSystemObject
    planet = db.get(EveSystemObject, planet_id)
    return planet.name if planet and planet.kind == "planet" else f"Planet {planet_id}"
