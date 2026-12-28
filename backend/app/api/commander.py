"""Owner-only Commander sessions with optional expiring device grants."""
import hashlib
import json
import re
import secrets
import time
from datetime import datetime, timezone
from functools import lru_cache
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Header, HTTPException, Query, Response
from sqlalchemy import func
from pydantic import BaseModel, ConfigDict, Field, model_validator
from redis import Redis
from redis.exceptions import RedisError, WatchError
from sqlalchemy.orm import Session

from app.api.journey import access
from app.core.config import get_settings
from app.db.session import get_db
from app.models import User
from app.services.journey import own_character
from app.services import combat_history as history, report_import
from app.models import CombatRecording
from app.services.permissions import can_view_section, quartermaster_read_only


def private(response: Response):
    response.headers["Cache-Control"] = "private, no-store"


router = APIRouter(prefix="/commander", tags=["EQM Commander"], dependencies=[Depends(private)])
PAIR_SECONDS = 300
LIVE_SECONDS = 6 * 3600
FINISHED_SECONDS = 900
TOKEN = re.compile(r"Bearer (eqmc|eqmu|eqmd)_([1-9]\d{0,17})_([1-9]\d{0,17})_([a-zA-Z0-9_-]{43})")
Count = Annotated[int, Field(strict=True, ge=0, le=10**9)]
Amount = Annotated[int, Field(strict=True, ge=0, le=10**15)]


class Link(BaseModel):
    model_config = ConfigDict(extra="forbid")
    listener: str = Field(min_length=1, max_length=100)


class Sample(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    sequence: int = Field(ge=1, le=10**9)
    dealt: Amount
    taken: Amount
    hits_out: Count
    hits_in: Count
    largest_out: Amount
    largest_in: Amount
    other: Count
    span: Count
    finished: bool

    @model_validator(mode="after")
    def consistent(self):
        for hits, total, largest in ((self.hits_out, self.dealt, self.largest_out),
                                     (self.hits_in, self.taken, self.largest_in)):
            if (not hits and (total or largest)) or (hits and not 0 < largest <= total <= largest * hits):
                raise ValueError("Invalid hit totals")
        if bool(self.span) != bool(self.hits_out + self.hits_in):
            raise ValueError("Invalid damage span")
        return self


@lru_cache
def store():
    return Redis.from_url(get_settings().redis_url, socket_timeout=2, socket_connect_timeout=2)


def key(uid, cid):
    return f"commander:v1:{uid}:{cid}"


def device_key(uid, cid):
    return f"commander:device:v1:{uid}:{cid}"


def digest(secret):
    return hashlib.sha256(secret.encode()).hexdigest()


def stamp():
    return int(time.time())


def iso(ts):
    return datetime.fromtimestamp(ts, timezone.utc).isoformat()


def unavailable():
    return HTTPException(503, "Live reporting unavailable. Continue recording locally.")


def deny():
    return HTTPException(401, "Link invalid or expired. Pair again in EQM.")


def validate_user(db, uid, cid, data):
    user = db.get(User, uid, populate_existing=True)
    if (not user or user.deleted_at or user.password_reset_required or
            user.auth_version != data["version"] or not can_view_section(user, "navigation", db)
            or quartermaster_read_only(user, db)):
        raise deny()
    pilot = own_character(db, user, cid)
    if pilot.character_id != data["eve_id"]:
        raise deny()
    return pilot


@router.post("/characters/{cid}/pair")
def pair(cid: int, archive: bool = False, hauling: bool = False, code_minutes: int = PAIR_SECONDS//60,
         remember_days: int = 0, user=Depends(access), db: Session = Depends(get_db)):
    pilot = own_character(db, user, cid)
    if hauling and not archive:
        raise HTTPException(422, "Enable saved history before including hauling.")
    if code_minutes not in (5,15,60) or remember_days not in (0,1,7,30):
        raise HTTPException(422, "Choose a supported code and device lifetime.")
    secret = secrets.token_urlsafe(32)
    lifetime = 60 * code_minutes
    data = {"version": user.auth_version, "eve_id": pilot.character_id, "pending": digest(secret),
            "expires": stamp() + lifetime, "archive": archive, "hauling": hauling, "days": remember_days}
    try:
        redis = store()
        counter = f"commander:pair:{user.id}:{stamp() // 60}"
        if redis.incr(counter) == 1:
            redis.expire(counter, 120)
        elif int(redis.get(counter) or 0) > 12:
            raise HTTPException(429, "Wait a minute before pairing again.")
        with redis.pipeline() as pipe:
            pipe.delete(device_key(user.id, cid))
            pipe.set(key(user.id, cid), json.dumps(data), ex=lifetime)
            pipe.execute()
    except RedisError:
        raise unavailable() from None
    return {"code": f"eqmc_{user.id}_{cid}_{secret}", "expires_at": iso(data["expires"])}


@router.delete("/characters/{cid}")
def revoke(cid: int, user=Depends(access), db: Session = Depends(get_db)):
    own_character(db, user, cid)
    try:
        store().delete(key(user.id, cid), device_key(user.id, cid))
    except RedisError:
        raise unavailable() from None
    return {"cleared": True}


@router.get("/characters/{cid}")
def status(cid: int, user=Depends(access), db: Session = Depends(get_db)):
    pilot = own_character(db, user, cid)
    try:
        saved, grant = store().mget(key(user.id, cid), device_key(user.id, cid))
    except RedisError:
        raise unavailable() from None
    row = json.loads(saved) if saved else {}
    device = json.loads(grant) if grant else {}
    now = stamp()
    remembered = {}
    if (device and device["version"] == user.auth_version and device["eve_id"] == pilot.character_id
            and device["expires"] > now):
        remembered = {"device_expires_at": iso(device["expires"]), "archive": device["archive"]}
        if device.get("hauling"):
            remembered["hauling"] = True
    if (not row or row["version"] != user.auth_version or row["eve_id"] != pilot.character_id
            or row["expires"] <= now):
        return {"state": "remembered", **remembered} if remembered else {"state": "offline"}
    sample = row.get("sample")
    state = "pairing" if "pending" in row else "linked"
    if sample:
        state = "finished" if sample["finished"] else ("stale" if now - row["received"] > 20 else "live")
    return {"state": state, "expires_at": iso(row["expires"]), "sample": sample, **remembered,
            "remember_days": row.get("days",0), "archive":row.get("archive",False), "hauling": row.get("hauling",False),
            "received_at": iso(row["received"]) if sample else None}


def update(db, auth, body, *, resume=False, supports_device=False):
    linking = isinstance(body, Link)
    match = TOKEN.fullmatch(auth or "")
    if not match or match[1] != ("eqmd" if resume else "eqmc" if linking else "eqmu"):
        raise deny()
    uid, cid = int(match[2]), int(match[3])
    location = key(uid, cid)
    device = device_key(uid,cid)
    credential = "device" if resume else "pending" if linking else "upload"
    grant = None
    try:
        with store().pipeline() as pipe:
            pipe.watch(location,device)
            raw = pipe.get(device if resume else location)
            row = json.loads(raw) if raw else {}
            now = stamp()
            if (not secrets.compare_digest(row.get(credential, ""), digest(match[4]))
                    or row["expires"] <= now):
                raise deny()
            pilot = validate_user(db, uid, cid, row)
            if linking:
                if pilot.name.casefold() != body.listener.strip().casefold():
                    raise HTTPException(403, "Choose the same linked pilot in EQM and Commander.")
                secret = secrets.token_urlsafe(32)
                # A resumed recording always starts with empty totals and a fresh upload token.
                days = row.get("days",0)
                until = row["expires"] if resume else now + days * 86400
                row = {"version": row["version"], "eve_id": row["eve_id"], "archive": row.get("archive",False),
                       "hauling": row.get("hauling", False),
                       "upload":digest(secret), "expires":min(now+LIVE_SECONDS,until) if resume else now+LIVE_SECONDS}
                reply = {"token": f"eqmu_{uid}_{cid}_{secret}", "expires_at": iso(row["expires"]),
                         "archive": row.get("archive", False), "hauling": row["hauling"]}
                if days and supports_device and not resume:
                    device_secret=secrets.token_urlsafe(32)
                    grant={"version":row["version"], "eve_id":row["eve_id"], "archive":row["archive"],
                           "hauling":row["hauling"],
                           "device":digest(device_secret), "expires":until}
                    reply.update(device_token=f"eqmd_{uid}_{cid}_{device_secret}",device_expires_at=iso(until))
            elif isinstance(body, history.Recording):
                if body.Hauling and not row.get("hauling"):
                    raise HTTPException(403, "Hauling was not enabled for this link.")
                if not row.get("archive") or body.State != "Stopped":
                    raise HTTPException(403, "History was not enabled or recording is unfinished.")
                # A scoped upload can persist only one final recording, including retries.
                signature = digest(body.model_dump_json())
                if row.get("recording", signature) != signature:
                    raise HTTPException(409, "Recording already submitted.")
                row["recording"] = signature
            else:
                previous = row.get("sample")
                sample = body.model_dump()
                reply = {"ack": body.sequence}
                if previous:
                    if sample == previous:
                        return reply
                    if (sample["sequence"] <= previous["sequence"] or
                            any(sample[k] < previous[k] for k in sample if k != "finished")):
                        raise HTTPException(409, "Older or inconsistent sample")
                    if now - row["received"] < 2 and not body.finished:
                        raise HTTPException(429, "Send samples at least two seconds apart")
                row.update(sample=sample, received=now)
                if body.finished:
                    row.pop("upload")
                    row["expires"] = now + FINISHED_SECONDS
            pipe.multi()
            if grant:
                pipe.set(device, json.dumps(grant), ex=grant["expires"]-now)
            pipe.set(location, json.dumps(row), ex=max(1, row["expires"] - now))
            pipe.execute()
            if isinstance(body, history.Recording):
                return history.save(db, uid, pilot, body, "Paired")
            return reply
    except WatchError:
        raise HTTPException(409, "Link changed while the request was in progress") from None
    except RedisError:
        raise unavailable() from None


@router.post("/exchange")
def exchange(body: Link, authorization: str | None = Header(None),
             x_eqm_device: str | None = Header(None), db: Session = Depends(get_db)):
    return update(db, authorization, body, supports_device=x_eqm_device=="1")


@router.post("/resume")
def resume_recording(body: Link, authorization: str | None = Header(None), db: Session = Depends(get_db)):
    return update(db, authorization, body, resume=True)


@router.post("/sample")
def sample(body: Sample, authorization: str | None = Header(None), db: Session = Depends(get_db)):
    return update(db, authorization, body)


@router.post("/imports")
async def import_report(body: report_import.Batch, user=Depends(access), db: Session = Depends(get_db)):
    return await report_import.process(db, user, body)


@router.post("/recording")
def archive(body: history.Recording, authorization: str | None = Header(None), db: Session = Depends(get_db)):
    return update(db, authorization, body)


@router.post("/characters/{cid}/recordings")
def import_recording(cid: int, body: history.Recording, user=Depends(access), db: Session = Depends(get_db)):
    return history.save(db, user.id, own_character(db, user, cid), body, "Import")


@router.get("/recordings")
def recordings(cid: int | None = None, offset: int = Query(0, ge=0),
               group: Literal["pilot","ship","system"] = "pilot",
               operation: str = Query("", max_length=80), activity: str = Query("", max_length=40),
               user=Depends(access), db: Session = Depends(get_db)):
    query = history.scoped(user.id)
    if cid is not None:
        own_character(db, user, cid)
        query = query.where(CombatRecording.character_id == cid)
    if operation:
        query = query.where(func.lower(CombatRecording.operation) == operation.strip().lower())
    if activity:
        query = query.where(CombatRecording.activity == activity)
    rows = db.execute(query.order_by(CombatRecording.first_at.desc(), CombatRecording.id.desc())
                      .offset(offset).limit(51)).all()
    selected = rows[:50]
    # Loading hit data is optional. Bound work on dense multi-pilot operations.
    if group != "pilot":
        count = 0
        for i, (row, _) in enumerate(selected):
            count += row.hits_in + row.hits_out
            if count > 200000:
                selected = selected[:i]
                break
    return {"more": len(rows)>len(selected), "rows": [history.summary(*item) for item in selected],
            "groups": history.compare(db, selected, group)}


@router.get("/recordings/{rid}")
def recording(rid: int, offset: int = Query(0, ge=0), user=Depends(access), db: Session = Depends(get_db)):
    row, name = history.get(db, user.id, rid)
    return history.summary(row, name) | history.breakdown(db, row, offset) | {"trips": row.hauling or []}


@router.patch("/recordings/{rid}")
def label(rid: int, body: history.Labels, user=Depends(access), db: Session = Depends(get_db)):
    row, _ = history.get(db, user.id, rid)
    row.activity, row.operation = body.activity.strip(), body.operation.strip()
    db.commit()
    return {"id": rid}


@router.delete("/recordings/{rid}")
def remove(rid: int, user=Depends(access), db: Session = Depends(get_db)):
    row, _ = history.get(db, user.id, rid)
    db.delete(row)
    db.commit()
    return {"deleted": True}
