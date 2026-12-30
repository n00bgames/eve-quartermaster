"""Named, account-to-account inventory sharing. No public link or account directory."""
import asyncio
from typing import Annotated

import httpx
from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel, Field, StrictBool, StringConstraints, model_validator
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, aliased

from app.api.auth import get_current_user
from app.db.session import get_db
from app.models import EsiToken, EveCharacter, User
from app.models.shared_inventory import InventoryShare
from app.services import shared_inventory as stock
from app.services.esi_client import EsiClient
from app.services.esi_refresh import refresh_access_token
from app.services.esi_scope_policy import effective_token_scopes
from app.services.permissions import can_view_section, quartermaster_read_only

router = APIRouter(prefix="/shared-inventory", tags=["Shared Inventory"])
Id = Annotated[int, Field(strict=True, gt=0, le=2147483647)]
Label = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)]


class Can(BaseModel, extra="forbid"):
    key: str = Field(pattern=r"^[1-9][0-9]{0,18}$")
    label: Label


class Draft(BaseModel, extra="forbid"):
    title: Label
    pilot_id: Id
    facility_id: Id
    cans: list[Can] = Field(max_length=10)
    hulls: StrictBool
    excluded: list[Id] = Field(max_length=500)
    recipient: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]
    recipient_id: Id | None = None

    @model_validator(mode="after")
    def validate_selection(self):
        if not self.cans and not self.hulls:
            raise ValueError("Select a can or enable ships.")
        if len({c.key for c in self.cans}) != len(self.cans):
            raise ValueError("Select each can only once.")
        names = [c.label.casefold() for c in self.cans] + (["ships"] if self.hulls else [])
        if len(set(names)) != len(names):
            raise ValueError("Use different names for each tab.")
        return self


def access(response: Response, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    response.headers["Cache-Control"] = "private, no-store"
    if user.deleted_at or not can_view_section(user, "assets", db):
        raise HTTPException(403, "Assets access required.")
    return user


def writer(user=Depends(access), db: Session = Depends(get_db)):
    if quartermaster_read_only(user, db):
        raise HTTPException(403, "This account has read-only access.")
    return user


@router.get("")
def index(user=Depends(access), db: Session = Depends(get_db)):
    owner, recipient = aliased(User), aliased(User)
    rows = db.execute(select(InventoryShare, owner, recipient)
                      .join(owner, owner.id == InventoryShare.owner_id)
                      .join(recipient, recipient.id == InventoryShare.recipient_id)
                      .join(EveCharacter, EveCharacter.id == InventoryShare.pilot_id)
                      .where(or_(InventoryShare.owner_id == user.id,
                                 (InventoryShare.recipient_id == user.id) & owner.deleted_at.is_(None)
                                 & (EveCharacter.owner_user_id == owner.id) & stock.linked()))
                      .order_by(InventoryShare.id.desc()))
    shares = []
    allowed = {}
    for share, sender, target in rows:
        mine = sender.id == user.id
        if not mine:
            if sender.id not in allowed:
                allowed[sender.id] = can_view_section(sender, "assets", db)
            if not allowed[sender.id]:
                continue
        item = {"id": share.id, "title": share.title, "mine": mine,
                "account": target.display_name if mine else sender.display_name}
        if mine:
            item["draft"] = {"title": share.title, "recipient": target.display_name,
                             "recipient_id": target.id, "pilot_id": share.pilot_id,
                             "facility_id": share.facility_id, "cans": share.cans,
                             "hulls": share.hulls, "excluded": share.excluded}
        shares.append(item)
    pilots = db.execute(select(EveCharacter.id, EveCharacter.name)
                        .where(EveCharacter.owner_user_id == user.id, stock.linked()).order_by(EveCharacter.name))
    return {"shares": shares, "pilots": [dict(p._mapping) for p in pilots],
            "can_share": not quartermaster_read_only(user, db), "account": user.display_name, "id": user.id}


@router.get("/pilots/{pilot_id}")
def options(pilot_id: int, user=Depends(writer), db: Session = Depends(get_db)):
    pilot = stock.owned_pilot(db, user.id, pilot_id)
    return stock.catalog(db, pilot.id)


@router.post("/pilots/{pilot_id}/names/{facility_id}")
async def names(pilot_id: int, facility_id: int, user=Depends(writer), db: Session = Depends(get_db)):
    pilot = stock.owned_pilot(db, user.id, pilot_id)
    token = db.scalar(select(EsiToken).where(EsiToken.user_id == user.id, EsiToken.character_id == pilot.id,
                                             EsiToken.revoked_at.is_(None)).order_by(EsiToken.id.desc()))
    if pilot.sync_opt_out or not token or "esi-assets.read_assets.v1" not in effective_token_scopes(token, db):
        raise HTTPException(403, "Can names need an active asset authorization and sync enabled.")
    ids = [a.eve_item_id for a in stock.hangar(db, pilot.id, facility_id) if a.category_id != 6]
    if not ids:
        return {}
    result = {}
    try:
        async with asyncio.timeout(15):
            client = EsiClient(access_token=await refresh_access_token(token))
            try:
                for start in range(0, len(ids), 1000):
                    batch = ids[start:start+1000]
                    rows = await client.post(f"/characters/{pilot.character_id}/assets/names/", batch)
                    result.update({str(r["item_id"]): r["name"] for r in rows or []
                                   if r["item_id"] in batch and r.get("name") not in (None, "", "None")})
            finally:
                await client.close()
    except (HTTPException, httpx.HTTPError, TimeoutError, ValueError, KeyError, TypeError) as exc:
        raise HTTPException(503, "ESI names unavailable. Use item IDs and your own tab labels.") from exc
    return result


def prepare(db, user, data):
    pilot = stock.owned_pilot(db, user.id, data.pilot_id)
    query = select(User).where(func.lower(User.display_name) == data.recipient.lower(), User.deleted_at.is_(None))
    if data.recipient_id:
        query = query.where(User.id == data.recipient_id)
    matches = db.scalars(query.limit(2)).all()
    if len(matches) != 1:
        raise HTTPException(422, "Check the exact EQM display name. For duplicate names, add their account number.")
    target = matches[0]
    if target.id == user.id or not can_view_section(target, "assets", db):
        raise HTTPException(422, "Choose another EQM user with Assets access.")
    share = InventoryShare(owner_id=user.id, recipient_id=target.id,
                           **data.model_dump(exclude={"recipient", "recipient_id"}))
    return pilot, target, share


async def valued(db, user, report):
    prices = await stock.prices() if can_view_section(user, "market", db) else {}
    for tab in report["tabs"]:
        for row in tab["rows"]:
            unit = prices.get(row["type_id"])
            row["isk"] = round(unit * row["quantity"], 2) if unit else None
    return report


@router.post("/preview")
async def preview(data: Draft, user=Depends(writer), db: Session = Depends(get_db)):
    pilot, target, share = prepare(db, user, data)
    report = stock.project(db, pilot, share, saving=True)
    return {"recipient": target.display_name, "recipient_id": target.id, "report": await valued(db, user, report)}


def save(db, user, data, existing=None):
    pilot, target, share = prepare(db, user, data)
    if data.recipient_id != target.id or (existing and existing.recipient_id != target.id):
        raise HTTPException(409, "Preview the exact recipient before saving. Create a new share to change users.")
    stock.checked_roots(db, pilot.id, share, saving=True)
    if existing:
        for key in ("title", "pilot_id", "facility_id", "cans", "hulls", "excluded"):
            setattr(existing, key, getattr(share, key))
        share = existing
    else:
        db.add(share)
    db.flush()
    result = {"id": share.id}
    db.commit()
    return result


def find(db, user, share_id, *, editing=False):
    condition = InventoryShare.owner_id == user.id
    if not editing:
        condition = or_(condition, InventoryShare.recipient_id == user.id)
    share = db.scalar(select(InventoryShare).where(InventoryShare.id == share_id, condition))
    if not share:
        raise HTTPException(404, "Inventory share unavailable.")
    return share


@router.post("", status_code=201)
def create(data: Draft, user=Depends(writer), db: Session = Depends(get_db)):
    return save(db, user, data)


@router.put("/{share_id}")
def edit(share_id: int, data: Draft, user=Depends(writer), db: Session = Depends(get_db)):
    return save(db, user, data, find(db, user, share_id, editing=True))


@router.delete("/{share_id}")
def revoke(share_id: int, user=Depends(access), db: Session = Depends(get_db)):
    db.delete(find(db, user, share_id, editing=True))
    db.commit()
    return {"revoked": True}


@router.get("/{share_id}")
async def view(share_id: int, user=Depends(access), db: Session = Depends(get_db)):
    share = find(db, user, share_id)
    owner = db.get(User, share.owner_id)
    if not owner or owner.deleted_at or not can_view_section(owner, "assets", db):
        raise HTTPException(404, "Inventory share unavailable.")
    pilot = stock.owned_pilot(db, owner.id, share.pilot_id)
    return await valued(db, user, stock.project(db, pilot, share))
