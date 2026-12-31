"""Read-only manufacturing graph and permission-scoped storage snapshot."""
from collections import Counter, defaultdict

from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session, aliased, selectinload

from app.models import EveType, IndustryActivity, OwnershipEntity, User
from app.models.enums import ActivityKind, OwnerKind
from app.services.asset_visibility import visible_owner_clause
from app.services.industry_storage import StorageIndex, is_blueprint, is_container
from app.services.permissions import can_view_section


def recipes():
    blueprint = aliased(EveType)
    return (
        select(IndustryActivity, EveType.name.label("product"), blueprint.name.label("blueprint"))
        .join(EveType, IndustryActivity.product_type_id == EveType.type_id)
        .join(blueprint, IndustryActivity.blueprint_type_id == blueprint.type_id)
        .where(IndustryActivity.activity_kind == ActivityKind.MANUFACTURING,
               EveType.published, blueprint.published, IndustryActivity.inputs.any())
    )


def search(db: Session, query: str):
    if len(query) < 2:
        return []
    name = func.lower(EveType.name)
    term = query.lower().removesuffix(" blueprint")
    rows = db.execute(recipes().where(name.contains(term, autoescape=True)).order_by(
        (name == term).desc(), name.startswith(term, autoescape=True).desc(), name, IndustryActivity.id
    ).limit(30))
    return [{"id": activity.id, "name": product, "blueprint": blueprint}
            for activity, product, blueprint in rows]


def recipe_graph(db: Session, activity_id: int | None, *, product_id=None, overrides=None):
    # Expand a whole level per query. A shared component only needs one recipe.
    query = recipes().options(selectinload(IndustryActivity.inputs))
    if activity_id is not None:
        root = db.execute(query.where(IndustryActivity.id == activity_id)).one_or_none()
        if not root:
            raise HTTPException(404, "Manufacturing blueprint missing. Check the local SDE.")
        product_id = root[0].product_type_id
        query = query.where((IndustryActivity.product_type_id != product_id) | (IndustryActivity.id == activity_id))
    root_id = product_id
    custom = overrides or {}
    seen = set()
    pending = {root_id}
    graph = {}
    while pending:
        seen.update(pending)
        if len(seen) > 2000:
            raise HTTPException(422, "Recipe exceeds 2,000 distinct items.")
        batch = db.execute(query.where(IndustryActivity.product_type_id.in_(pending - custom.keys()))
                           .order_by(IndustryActivity.blueprint_type_id, IndustryActivity.id)).all()
        for key in pending & custom.keys():
            graph[key] = custom[key]
        for activity, product, blueprint in batch:
            product_id = activity.product_type_id
            if product_id in graph and blueprint != product + " Blueprint":
                continue
            inputs = Counter()
            for line in activity.inputs:
                inputs[line.input_type_id] += line.quantity
            if activity.product_quantity < 1 or min(inputs.values()) < 1:
                raise HTTPException(422, f"Invalid SDE quantity in {blueprint}.")
            graph[product_id] = {
                "blueprint": blueprint, "output": activity.product_quantity,
                "blueprint_id": activity.blueprint_type_id, "seconds": activity.time_seconds,
                "inputs": [{"id": key, "quantity": value} for key, value in sorted(inputs.items())],
            }
        pending = {line["id"] for key in pending if key in graph for line in graph[key]["inputs"]} - seen

    items = [{"id": t.type_id, "name": t.name, "volume": t.packaged_volume or t.volume,
              "recipe": graph.get(t.type_id)}
             for t in db.scalars(select(EveType).where(EveType.type_id.in_(seen)))]
    if len(items) != len(seen):
        raise HTTPException(422, "Incomplete SDE. A required material is missing.")
    return root_id, items


def inventory(index: StorageIndex, materials: set[int]):
    # One bucket per physical path. Selecting a station, hangar and a can inside
    # it gives the client three ways to match the same bucket, never three copies.
    sources = {}
    buckets = defaultdict(Counter)
    for asset in index.assets.values():
        if (asset.type_id not in materials or asset.quantity <= 0 or asset.is_singleton
                or is_container(asset) or is_blueprint(asset.item_type)):
            continue
        place = index.placement(asset)
        if not place:
            continue
        location, flag = place
        owner = index.owners[asset.ownership_entity_id]
        station = f"s:{location.id}"
        base = {"location": location.name, "station": station}
        sources[station] = {**base, "key": station, "label": "All visible storage"}
        kind = "Corporation" if owner.owner_kind == OwnerKind.CORPORATION else "Personal"
        division = index.hangar_names.get((owner.corporation_id, flag))
        title = f"{kind} · {index.owner_label(owner.id)} · {division + ' ' if division else ''}{flag}"
        hangar = index.key(asset)
        sources[hangar] = {**base, "key": hangar, "label": title}
        keys = [station, hangar]
        current = asset
        # placement has already checked ancestry, ownership and cycles.
        while current.parent_asset_id and not index.office_hangar(current):
            current = index.assets[current.parent_asset_id]
            key = index.key(current, True)
            label = f"{title} · {current.item_type.name} #{current.eve_item_id or current.id}"
            sources[key] = {**base, "key": key, "label": label}
            keys.append(key)
        buckets[tuple(keys)][asset.type_id] += asset.quantity
    return {
        "sources": sorted(sources.values(), key=lambda s: (s["location"], s["label"])),
        "stock": [{"keys": keys, "items": counts} for keys, counts in buckets.items()],
    }


def snapshot(db: Session, user: User, activity_id: int):
    root, items = recipe_graph(db, activity_id)
    return with_inventory(db, user, root, items)


def with_inventory(db: Session, user: User, root: int, items: list):
    allowed = can_view_section(user, "assets", db)
    result = {"root": root, "items": items, "allowed": allowed, "sources": [], "stock": []}
    if allowed:
        owners = list(db.scalars(select(OwnershipEntity.id).where(visible_owner_clause(user, db))))
        result.update(inventory(StorageIndex(db, owners), {i["id"] for i in items} - {root}))
    return result
