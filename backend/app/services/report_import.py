"""Import historical pilot observations into the owner's private sightings."""
import asyncio
from datetime import datetime, timezone
from hashlib import sha256
from typing import Literal

from fastapi import HTTPException
from pydantic import AwareDatetime, BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert

from app.models import EveSystem, EveConstellation, EveRegion
from app.models.intel import LocalScanSighting
from app.services.audit import record_audit_event
from app.services.local_scan import ScanSource
from app.services.permissions import can_view_section, quartermaster_read_only


class Observation(BaseModel, extra="forbid"):
    pilot: str = Field(min_length=2, max_length=37, pattern=r"^[\p{L}\p{N}][\p{L}\p{N}\p{M}'’ -]+$")
    system: str = Field(min_length=1, max_length=100, pattern=r"^[\p{L}\p{N} .'-]+$")
    observed_at: AwareDatetime
    expected_id: int | None = Field(default=None, gt=0, strict=True)


class Batch(BaseModel, extra="forbid"):
    format: Literal["eqm.observations.v1"]
    rows: list[Observation] = Field(min_length=1, max_length=500)
    action: Literal["verify", "import"]


def authorize(db, user):
    if user.deleted_at or quartermaster_read_only(user, db) or not can_view_section(user, "local_scan", db):
        raise HTTPException(403, "This account cannot import pilot observations.")


async def resolve(names):
    source = ScanSource()
    found = {}
    try:
        for i in range(0, len(names), 250):
            batch = names[i:i+250]
            result = await source.resolve(batch)
            requested = {name.casefold() for name in batch}
            for entry in result.get("characters", []):
                key = entry["name"].casefold()
                cid = entry["id"]
                if key in requested and type(cid) is int and 0 < cid < 2**63:
                    found[key] = cid if found.get(key, cid) == cid else None
        return found
    finally:
        await source.close()


_pending = set()


async def process(db, user, batch):
    authorize(db, user)
    uid = user.id
    if uid in _pending or len(_pending) >= 4:
        raise HTTPException(429, "An import is already running. Try again shortly.")
    systems = {s.name.casefold(): (s, r) for s, r in db.execute(
        select(EveSystem, EveRegion)
        .outerjoin(EveConstellation, EveConstellation.constellation_id == EveSystem.constellation_id)
        .outerjoin(EveRegion, EveRegion.region_id == EveConstellation.region_id)
        .where(func.lower(EveSystem.name).in_({row.system.lower() for row in batch.rows})))}
    now = datetime.now(timezone.utc)
    names = {row.pilot.casefold(): row.pilot for row in batch.rows
             if row.system.casefold() in systems and row.observed_at <= now}
    _pending.add(uid)
    try:
        ids = await asyncio.wait_for(resolve(list(names.values())), timeout=45) if names else {}
    except Exception as error:
        raise HTTPException(503, "Character lookup failed. Retry this batch. No changes saved.") from error
    finally:
        _pending.discard(uid)
    db.refresh(user)
    authorize(db, user)
    results, candidates = [], {}
    for row in batch.rows:
        location = systems.get(row.system.casefold())
        cid = ids.get(row.pilot.casefold())
        result = {"character_id": cid, "status": "unresolved"}
        results.append(result)
        if not location:
            result["status"] = "unknown system"
        elif row.observed_at > now:
            result["status"] = "future time"
        elif cid and batch.action == "import" and cid != row.expected_id:
            result["status"] = "verify again"
        elif cid:
            system, region = location
            at = row.observed_at.astimezone(timezone.utc)
            # Scope retries by owner, identity, location and instant, independent of filename.
            key = sha256(f"observation:{uid}:{cid}:{system.system_id}:{at.isoformat()}".encode()).hexdigest()
            if key in candidates:
                result["status"] = "duplicate"
                continue
            result["status"] = "ready"
            candidates[key] = (result, dict(source_hash=key, created_by_user_id=uid, is_private=True,
                character_eve_id=cid, system_id=system.system_id, system_name=system.name,
                region_id=region.region_id if region else None, region_name=region.name if region else None,
                observed_at=at, recorded_at=now))
    table = LocalScanSighting
    existing = set(db.scalars(select(table.source_hash).where(table.created_by_user_id == uid,
                                                              table.source_hash.in_(candidates.keys()))))
    for key in existing:
        candidates.pop(key)[0]["status"] = "duplicate"
    if batch.action == "import" and candidates:
        insert = sqlite_insert if db.get_bind().dialect.name == "sqlite" else pg_insert
        added = set()
        rows = [row for _, row in candidates.values()]
        for start in range(0,len(rows),80):
            stmt = insert(table).values(rows[start:start+80]).on_conflict_do_nothing(
                index_elements=["source_hash","character_eve_id"]).returning(table.source_hash)
            added.update(db.scalars(stmt))
        for key, (result, _) in candidates.items():
            result["status"] = "saved" if key in added else "duplicate"
        if added:
            record_audit_event(db, event_kind="intel", title="Private observations imported",
                               actor_user=user, body=f"count={len(added)}")
        db.commit()
    return {"rows": results}
