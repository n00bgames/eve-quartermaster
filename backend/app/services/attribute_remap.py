"""Small SDE-backed snapshot for a client-side single-remap optimizer."""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import EveDogmaAttribute, EveType, EveTypeDogmaAttribute

ATTRIBUTES = ("intelligence", "perception", "memory", "willpower", "charisma")
REFERENCE_ATTRIBUTES = {164: "charisma", 165: "intelligence", 166: "memory", 167: "perception", 168: "willpower"}
BONUS_NAMES = {name + "Bonus": name for name in ATTRIBUTES}


def accelerator_catalog(db: Session) -> list[dict[str, Any]]:
    rows = db.execute(
        select(EveType.type_id, EveType.name, EveDogmaAttribute.name, EveTypeDogmaAttribute.value)
        .join(EveTypeDogmaAttribute, EveTypeDogmaAttribute.type_id == EveType.type_id)
        .join(EveDogmaAttribute, EveDogmaAttribute.attribute_id == EveTypeDogmaAttribute.attribute_id)
        .where(EveType.published.is_(True), EveDogmaAttribute.name.in_({*BONUS_NAMES, "boosterDuration"}))
    ).all()
    types: dict[int, dict[str, Any]] = {}
    for type_id, name, attribute, value in rows:
        record = types.setdefault(type_id, {"type_id": type_id, "name": name, "values": {}})
        record["values"][attribute] = float(value)
    return sorted([{
        "type_id": r["type_id"], "name": r["name"],
        "bonuses": {a: r["values"][a + "Bonus"] for a in ATTRIBUTES},
        "base_duration_seconds": r["values"]["boosterDuration"] / 1000,
    } for r in types.values() if r["values"].get("boosterDuration", 0) > 0
        and all(r["values"].get(a + "Bonus", 0) > 0 for a in ATTRIBUTES)], key=lambda r: r["name"])


def build_remap_input(
    db: Session, *, character_id: int, character_name: str,
    attributes: dict[str, Any], queue: list[dict[str, Any]],
    skills: dict[str, Any], implants: list[int] | None,
) -> dict[str, Any]:
    skill_ids = {int(row["skill_id"]) for row in queue}
    implant_ids = set(implants or [])
    type_ids = skill_ids | implant_ids
    names = {row.type_id: row.name for row in db.scalars(select(EveType).where(EveType.type_id.in_(type_ids))).all()} if type_ids else {}
    wanted = {"primaryAttribute", "secondaryAttribute", "skillTimeConstant", "implantness", *BONUS_NAMES}
    dogma: dict[int, dict[str, float]] = {}
    if type_ids:
        rows = db.execute(
            select(EveTypeDogmaAttribute.type_id, EveDogmaAttribute.name, EveTypeDogmaAttribute.value)
            .join(EveDogmaAttribute, EveDogmaAttribute.attribute_id == EveTypeDogmaAttribute.attribute_id)
            .where(EveTypeDogmaAttribute.type_id.in_(type_ids), EveDogmaAttribute.name.in_(wanted))
        ).all()
        for type_id, name, value in rows:
            dogma.setdefault(type_id, {})[name] = float(value)
    known_implants = implants is not None and all("implantness" in dogma.get(i, {}) for i in implant_ids)
    bonuses = {a: 0.0 for a in ATTRIBUTES}
    if known_implants:
        for implant_id in implant_ids:
            for name, attribute in BONUS_NAMES.items():
                bonuses[attribute] += dogma[implant_id].get(name, 0.0)
    metadata = {}
    for skill_id in skill_ids:
        values = dogma.get(skill_id, {})
        metadata[str(skill_id)] = {
            "primary": REFERENCE_ATTRIBUTES.get(values.get("primaryAttribute")),
            "secondary": REFERENCE_ATTRIBUTES.get(values.get("secondaryAttribute")),
            "rank": values.get("skillTimeConstant"),
        }
    return {
        "character_id": character_id, "character_name": character_name,
        "fetched_at": datetime.now(timezone.utc).isoformat(),
        "attributes": {a: attributes.get(a) for a in ATTRIBUTES},
        "bonus_remaps": attributes.get("bonus_remaps"),
        "remap_available_after": attributes.get("accrued_remap_cooldown_date"),
        "last_remap_date": attributes.get("last_remap_date"),
        "biology_level": next((r.get("active_skill_level", r.get("trained_skill_level", 0)) for r in skills.get("skills", []) if r.get("skill_id") == 3405), 0),
        "accelerators": accelerator_catalog(db),
        "implant_bonuses": bonuses if known_implants else None,
        "implants": [{"type_id": i, "name": names.get(i, f"Type {i}")} for i in sorted(implant_ids)],
        "implant_note": None if known_implants else (
            "Active-clone implant data is unavailable. Enter the five implant bonuses manually."
            if implants is None else "Some active implants lack imported SDE dogma. Confirm implant bonuses manually."
        ),
        "skill_metadata": metadata,
        "skills": [{"skill_type_id": int(r["skill_id"]), "skillpoints_in_skill": r.get("skillpoints_in_skill", 0)} for r in skills.get("skills", [])],
        "queue": [{
            "id": int(r.get("queue_position", i)), "queue_position": int(r.get("queue_position", i)),
            "skill_type_id": int(r["skill_id"]), "skill_name": names.get(int(r["skill_id"]), f"Type {r['skill_id']}"),
            **{k: r.get(k) for k in ("finished_level", "training_start_sp", "level_start_sp", "level_end_sp", "start_date", "finish_date")},
        } for i, r in enumerate(queue)],
    }
