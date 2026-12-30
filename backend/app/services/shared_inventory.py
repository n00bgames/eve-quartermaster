"""Project only the direct contents of selected personal cans and opted-in hulls."""
import asyncio
from datetime import timezone
from time import monotonic

import httpx
from fastapi import HTTPException
from sqlalchemy import func, or_, select

from app.models import (Asset, EsiToken, EveCharacter, EveDogmaAttribute, EveGroup, EveType,
                        EveTypeDogmaAttribute, Location, OwnershipEntity)
from app.models.enums import AssetSource, LocationKind, OwnerKind
from app.services.esi_client import EsiClient
from app.services.industry_storage import CONTAINER_GROUPS, CONTAINER_NAMES
from app.services.ship_hulls import hull_predicate, ship_classes


def linked():
    # Character ownership can survive unlinking an ESI token.
    return select(EsiToken.id).where(
        EsiToken.character_id == EveCharacter.id, EsiToken.user_id == EveCharacter.owner_user_id,
        EsiToken.revoked_at.is_(None)
    ).exists()


def owned_pilot(db, owner_id, pilot_id):
    pilot = db.scalar(select(EveCharacter).where(EveCharacter.id == pilot_id,
                                                 EveCharacter.owner_user_id == owner_id, linked()))
    if not pilot:
        raise HTTPException(404, "Linked pilot unavailable.")
    return pilot


def personal(pilot_id):
    return (OwnershipEntity.character_id == pilot_id, OwnershipEntity.owner_kind == OwnerKind.CHARACTER,
            Asset.source == AssetSource.ESI, Asset.quantity > 0)


def containers():
    return or_(EveGroup.group_id.in_(CONTAINER_GROUPS), func.lower(EveGroup.name).in_(CONTAINER_NAMES))


def hangar(db, pilot_id, facility_id=None):
    """Only assembled cans in the hangar itself. Bind selections to EVE item IDs across syncs."""
    query = (select(Asset.id, Asset.eve_item_id, Asset.ownership_entity_id, Asset.type_id,
                    Asset.quantity, Asset.is_singleton, Asset.last_synced_at, EveType.name,
                    EveType.volume, EveType.packaged_volume, EveGroup.name.label("group"),
                    EveGroup.group_id, EveGroup.category_id, Location.id.label("facility"),
                    Location.name.label("location"))
             .select_from(Asset).join(OwnershipEntity, OwnershipEntity.id == Asset.ownership_entity_id)
             .join(Location, Location.id == Asset.location_id)
             .join(EveType, EveType.type_id == Asset.type_id).join(EveGroup, EveGroup.group_id == EveType.group_id)
             .where(*personal(pilot_id), Asset.parent_asset_id.is_(None), Asset.location_flag == "Hangar",
                    Location.location_kind.in_([LocationKind.STATION, LocationKind.STRUCTURE]),
                    or_(hull_predicate() & EveGroup.published.is_(True),
                        containers() & Asset.is_singleton.is_(True) & (Asset.eve_item_id > 0)))
             .order_by(Location.name, EveType.name, Asset.id))
    if facility_id is not None:
        query = query.where(Location.id == facility_id)
    return db.execute(query).all()


def catalog(db, pilot_id):
    facilities = {}
    for row in hangar(db, pilot_id):
        place = facilities.setdefault(row.facility, {"id": row.facility, "name": row.location,
                                                     "cans": [], "counts": {}})
        if row.category_id == 6:
            counts = place["counts"]
            counts[row.group_id] = counts.get(row.group_id, 0) + row.quantity
        else:
            place["cans"].append({"key": str(row.eve_item_id), "name": row.name})
    return {"facilities": list(facilities.values()), "classes": ship_classes(db)}


def checked_roots(db, pilot_id, selection, *, saving=False):
    roots = hangar(db, pilot_id, selection.facility_id)
    present = {str(a.eve_item_id) for a in roots if a.category_id != 6}
    if saving and (not roots or any(c["key"] not in present for c in selection.cans)):
        raise HTTPException(409, "Hangar or can unavailable. Reload the pilot and check your selection.")
    return roots


def project(db, pilot, share, *, saving=False):
    roots = checked_roots(db, pilot.id, share, saving=saving)
    selected = {c["key"]: i for i, c in enumerate(share.cans)}
    tabs = [{"label": c["label"], "available": False, "rows": {}} for c in share.cans]
    if share.hulls:
        tabs.append({"label": "Ships", "available": True, "rows": {}})
    parents = {}
    times = []
    sizes = {}
    place = db.get(Location, share.facility_id)
    if not place or place.location_kind not in (LocationKind.STATION, LocationKind.STRUCTURE):
        raise HTTPException(404, "Hangar unavailable.")

    def add(row, tab):
        item = tabs[tab]["rows"].setdefault(row.type_id, {
            "type_id": row.type_id, "name": row.name, "group": row.group,
            "quantity": 0, "volume": 0, "size": None,
        })
        item["quantity"] += row.quantity
        volume = row.volume if row.is_singleton or row.packaged_volume is None else row.packaged_volume
        if volume is None:
            item["volume"] = None
        elif item["volume"] is not None:
            item["volume"] += volume * row.quantity
        if item["quantity"] == row.quantity:
            sizes.setdefault(row.type_id, []).append(item)
        if row.last_synced_at:
            times.append(row.last_synced_at)

    for root in roots:
        if root.category_id == 6:
            if share.hulls and root.group_id not in share.excluded:
                add(root, -1)
        elif str(root.eve_item_id) in selected:
            idx = selected[str(root.eve_item_id)]
            parents[root.id] = (root.ownership_entity_id, idx)
            tabs[idx]["available"] = True
            if root.last_synced_at:
                times.append(root.last_synced_at)
    if parents:
        # Never traverse ship cargo, nested cans, or cross-owner links. Hulls are
        # controlled exclusively by the separate hangar hull selection.
        children = (select(Asset.parent_asset_id, Asset.ownership_entity_id, Asset.type_id, Asset.quantity,
                           Asset.is_singleton, Asset.last_synced_at, EveType.name, EveType.volume,
                           EveType.packaged_volume, EveGroup.name.label("group"))
                    .select_from(Asset).join(OwnershipEntity, OwnershipEntity.id == Asset.ownership_entity_id)
                    .join(EveType, EveType.type_id == Asset.type_id)
                    .join(EveGroup, EveGroup.group_id == EveType.group_id)
                    .where(*personal(pilot.id), Asset.parent_asset_id.in_(parents),
                           Asset.location_flag.in_(["Unlocked", "Locked", "Hangar", "Cargo"]),
                           EveGroup.category_id != 6, ~containers()))
        for child in db.execute(children):
            owner_id, idx = parents[child.parent_asset_id]
            if owner_id == child.ownership_entity_id:
                add(child, idx)
    if sizes:
        dogma = (select(EveTypeDogmaAttribute.type_id, EveTypeDogmaAttribute.value)
                 .join(EveDogmaAttribute).where(EveTypeDogmaAttribute.type_id.in_(sizes),
                                               EveDogmaAttribute.name.in_(["chargeSize", "rigSize"])))
        for type_id, value in db.execute(dogma):
            for item in sizes[type_id]:
                item["size"] = {1: "Small", 2: "Medium", 3: "Large", 4: "X-Large"}.get(value)
    for tab in tabs:
        tab["rows"] = sorted(tab["rows"].values(), key=lambda r: (r["group"], r["name"]))
    synced = max(times, default=None)
    if synced and synced.tzinfo is None:
        synced = synced.replace(tzinfo=timezone.utc)
    return {"title": share.title, "pilot": pilot.name, "facility": place.name, "synced": synced, "tabs": tabs}


# Cache only ESI's public universe-wide price list. No inventory data leaves EQM.
_prices = {}
_refresh_at = 0.0
_lock = asyncio.Lock()


async def prices():
    global _prices, _refresh_at
    async with _lock:
        if monotonic() >= _refresh_at:
            client = EsiClient()
            try:
                rows = await asyncio.wait_for(client.get("/markets/prices/"), 6)
                _prices = {r["type_id"]: r["average_price"] for r in rows if r.get("average_price", 0)}
                _refresh_at = monotonic() + 3600
            except (HTTPException, httpx.HTTPError, TimeoutError, OSError, ValueError, TypeError, KeyError):
                _prices = {}
                _refresh_at = monotonic() + 60
            finally:
                await client.close()
        return _prices
