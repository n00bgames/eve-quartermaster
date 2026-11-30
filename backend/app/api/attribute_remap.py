from __future__ import annotations

from typing import Any
from fastapi import APIRouter, Depends, HTTPException, Query, Response
from sqlalchemy.orm import Session

from app.api.auth import get_current_user
from app.api.esi import can_force_sync_character_token, get_linked_token, refresh_access_token, require_scope, token_scopes
from app.db.session import get_db
from app.models import User
from app.services.attribute_remap import build_remap_input
from app.services.esi_client import EsiClient, gather_esi
from app.services.permissions import can_view_section

router = APIRouter(prefix="/esi/character-skills", tags=["esi"])


def require_remap_access(token, character, user, db, override: bool) -> None:
    if token.user_id != user.id and not can_view_section(user, "skills", db):
        raise HTTPException(403, "Character skills are hidden by role policy")
    if not can_force_sync_character_token(token, character, user, db):
        raise HTTPException(403, "You can only analyze characters you own or are permitted to administer")
    if character.sync_opt_out and token.user_id != user.id:
        if user.role not in {"host", "admin"} or not override:
            raise HTTPException(403, "This character has opted out. An explicit administrator override is required.")
    require_scope(token, "esi-skills.read_skills.v1", "Reading attributes and skills")
    require_scope(token, "esi-skills.read_skillqueue.v1", "Reading the training queue")


@router.post("/{token_id:int}/remap-input")
async def remap_input(
    token_id: int, response: Response, override_opt_out: bool = Query(False),
    current_user: User = Depends(get_current_user), db: Session = Depends(get_db),
) -> dict[str, Any]:
    token, character = get_linked_token(db, token_id)
    require_remap_access(token, character, current_user, db, override_opt_out)
    access = await refresh_access_token(token)
    client = EsiClient(access_token=access)
    root = f"/characters/{character.character_id}"
    attributes, queue, skills = await gather_esi(
        client.get(root + "/attributes/"), client.get(root + "/skillqueue/"), client.get(root + "/skills/"),
    )
    implants = None
    if "esi-clones.read_implants.v1" in token_scopes(token):
        try:
            implants = await client.get(root + "/implants/")
        except HTTPException as exc:
            # A failed optional implant read must not silently turn into a no-implant assumption.
            if exc.status_code not in {403, 404}: raise
    response.headers["Cache-Control"] = "private, no-store"
    return build_remap_input(db, character_id=character.character_id, character_name=character.name,
                            attributes=attributes, queue=queue, skills=skills, implants=implants)
