"""Personal ship inventory, station-level hull quotes and owner-reviewed drafts."""
import asyncio
from datetime import datetime, timezone
from decimal import Decimal
from time import monotonic

from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel, Field, StrictBool
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.auth import get_current_user
from app.api.corporate_exchange import create_exchange_listing, require_exchange
from app.api.market import require_market
from app.db.session import get_db
from app.models import Asset, EveCharacter, EveGroup, EveType, Location, OwnershipEntity, User
from app.models.enums import OwnerKind, LocationKind
from app.services.esi_client import EsiClient
from app.services.market import TRADE_HUBS, best_prices_from_orders
from app.services.permissions import can_view_section, quartermaster_read_only
from app.services.ship_hulls import hull_predicate

router = APIRouter(prefix="/ships", tags=["Ships"])


def access(response: Response, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    response.headers["Cache-Control"] = "private, no-store"
    if not can_view_section(user, "assets", db):
        raise HTTPException(403, "Assets access required.")
    return user


@router.get("/pilots")
def pilots(user=Depends(access), db: Session = Depends(get_db)):
    rows = db.execute(select(EveCharacter.id, EveCharacter.name)
                      .where(EveCharacter.owner_user_id == user.id).order_by(EveCharacter.name))
    return {"pilots": [{"id": cid, "name": name} for cid, name in rows],
            "market": can_view_section(user, "market", db),
            "exchange": can_view_section(user, "exchange", db) and not quartermaster_read_only(user, db)}


def stock(db, user, cid):
    pilot = db.scalar(select(EveCharacter).where(EveCharacter.id == cid, EveCharacter.owner_user_id == user.id))
    if not pilot:
        raise HTTPException(404, "Linked pilot not found.")
    owners = select(OwnershipEntity.id).where(OwnershipEntity.character_id == cid,
                                               OwnershipEntity.owner_kind == OwnerKind.CHARACTER)
    scope = Asset.ownership_entity_id.in_(owners)
    hulls = db.execute(select(Asset.id, Asset.type_id, Asset.quantity, Asset.last_synced_at,
                              EveType.name, EveGroup.name.label("ship_class"))
                       .join(EveType, EveType.type_id == Asset.type_id)
                       .join(EveGroup, EveGroup.group_id == EveType.group_id)
                       .where(scope, hull_predicate())).all()
    if not hulls:
        return {"pilot": pilot.name, "facilities": [], "synced": None}
    # Only fetch the placement links, never cargo names or other owners' assets.
    links = {r.id: r for r in db.execute(select(Asset.id, Asset.parent_asset_id, Asset.location_id,
             Asset.ownership_entity_id, Asset.quantity).where(scope))}
    loaded = {r.parent_asset_id for r in links.values() if r.parent_asset_id and r.quantity > 0}
    locations = {}
    pending = {r.location_id for r in links.values() if r.location_id}
    while pending:
        found = db.execute(select(Location.id, Location.name, Location.location_kind, Location.parent_location_id)
                           .where(Location.id.in_(pending))).all()
        locations.update((r.id, r) for r in found)
        pending = {r.parent_location_id for r in found if r.parent_location_id} - locations.keys()

    def facility(asset):
        row = links.get(asset)
        seen = set()
        while row and row.id not in seen:
            seen.add(row.id)
            if row.parent_asset_id:
                parent = links.get(row.parent_asset_id)
                if not parent or row.ownership_entity_id != parent.ownership_entity_id:
                    return None
                row = parent
                continue
            place = locations.get(row.location_id)
            visited = set()
            while place and place.id not in visited:
                if place.location_kind in (LocationKind.STATION, LocationKind.STRUCTURE):
                    return place
                visited.add(place.id)
                place = locations.get(place.parent_location_id)
            break
        return None

    groups = {}
    for h in hulls:
        place = facility(h.id)
        key = place.id if place else None
        group = groups.setdefault(key, {"id": key, "name": place.name if place else "Unresolved location", "rows": {}})
        empty = h.id not in loaded
        item = group["rows"].setdefault((h.type_id, empty), {"type_id": h.type_id, "name": h.name,
                     "ship_class": h.ship_class, "empty": empty, "quantity": 0})
        item["quantity"] += h.quantity
    for group in groups.values():
        group["rows"] = sorted(group["rows"].values(), key=lambda x: (not x["empty"], x["name"].casefold()))
    latest = max((h.last_synced_at for h in hulls if h.last_synced_at), default=None)
    if latest and latest.tzinfo is None:
        latest = latest.replace(tzinfo=timezone.utc)
    return {"pilot": pilot.name, "synced": latest, "facilities": sorted(groups.values(),
            key=lambda g: (g["id"] is None, g["name"].casefold()))}


@router.get("/pilots/{cid}")
def inventory(cid: int, user=Depends(access), db: Session = Depends(get_db)):
    return stock(db, user, cid)


# Only public prices are cached. Different pilots often own the same hull.
_quotes = {}


@router.get("/quotes/{type_id}")
async def quote(type_id: int, user=Depends(access), market=Depends(require_market), db: Session = Depends(get_db)):
    prior = _quotes.get(type_id)
    if prior and monotonic() < prior[0]:
        return prior[1]
    if not db.scalar(select(EveType.type_id).join(EveGroup, EveType.group_id == EveGroup.group_id)
                     .where(EveType.type_id == type_id, EveGroup.category_id == 6)):
        raise HTTPException(404, "Hull type not found.")
    hub = TRADE_HUBS["jita"]
    client = EsiClient()
    try:
        orders = await asyncio.wait_for(client.get_public_market_orders(hub.region_id, type_id), timeout=15)
        prices = best_prices_from_orders([o for o in orders if o["location_id"] == hub.location_id
                  and o.get("volume_remain", 1) > 0 and o.get("min_volume", 1) <= 1 and o["price"] > 0])
    except Exception as exc:
        raise HTTPException(503, "Jita prices unavailable. Try again.") from exc
    finally:
        await client.close()
    result = {**prices, "at": datetime.now(timezone.utc).isoformat()}
    _quotes[type_id] = (monotonic() + 120, result)
    return result


class Selection(BaseModel, extra="forbid"):
    type_id: int = Field(strict=True, gt=0)
    empty: StrictBool
    quantity: int = Field(strict=True, gt=0, le=2147483647)
    unit_price: Decimal = Field(gt=0, max_digits=16, decimal_places=2)


class Draft(BaseModel, extra="forbid"):
    facility_id: int = Field(strict=True, gt=0)
    ships: list[Selection] = Field(min_length=1, max_length=100)


@router.post("/pilots/{cid}/draft")
def draft(cid: int, payload: Draft, user=Depends(access), exchange=Depends(require_exchange),
          db: Session = Depends(get_db)):
    if quartermaster_read_only(user, db):
        raise HTTPException(403, "Exchange write access required.")
    data = stock(db, user, cid)
    place = next((g for g in data["facilities"] if g["id"] == payload.facility_id), None)
    if not place:
        raise HTTPException(409, "Facility unavailable. Reload ships.")
    available = {(row["type_id"], row["empty"]): row for row in place["rows"]}
    items, total = [], Decimal(0)
    single = len(payload.ships) == 1
    for ship in payload.ships:
        row = available.pop((ship.type_id, ship.empty), None)
        if not row or ship.quantity > row["quantity"]:
            raise HTTPException(409, "Hull quantities or contents changed. Reload ships.")
        total += ship.unit_price * ship.quantity
        items.append({"type_id": ship.type_id, "name": row["name"], "quantity": 1 if single else ship.quantity,
                      "notes": f"Hull only · {ship.unit_price:,.2f} ISK each"})
    if total > Decimal("90000000000000"):
        raise HTTPException(422, "Split this listing into smaller lots.")
    count = sum(s.quantity for s in payload.ships)
    title = items[0]["name"] if single else f"{count} ship hulls"
    # Exchange multiplies each item line by the package count.
    return create_exchange_listing({"title": f"{title} · {place['name']}", "seller_character_id": cid,
        "listing_type": "fixed", "status": "draft", "visibility": "users", "location_text": place["name"],
        "quantity_total": count if single else 1, "sell_as_complete_lot": not single,
        "condition_notes": "Hull only. Fittings, rigs, drones and cargo excluded.",
        "asking_price": float(total), "items": items}, user, db)
