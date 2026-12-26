"""Owner-only, short-lived EQM Commander sessions. Never store raw log rows."""
import hashlib
import json
import re
import secrets
import time
from datetime import datetime, timezone
from functools import lru_cache
from typing import Annotated

from fastapi import APIRouter, Depends, Header, HTTPException, Response
from pydantic import BaseModel, ConfigDict, Field, model_validator
from redis import Redis
from redis.exceptions import RedisError, WatchError
from sqlalchemy.orm import Session

from app.api.journey import access
from app.core.config import get_settings
from app.db.session import get_db
from app.models import User
from app.services.journey import own_character
from app.services.permissions import can_view_section, quartermaster_read_only


def private(response: Response):
    response.headers["Cache-Control"] = "private, no-store"


router = APIRouter(prefix="/commander", tags=["EQM Commander"], dependencies=[Depends(private)])
PAIR_SECONDS = 300
LIVE_SECONDS = 6 * 3600
FINISHED_SECONDS = 900
TOKEN = re.compile(r"Bearer (eqmc|eqmu)_([1-9]\d{0,17})_([1-9]\d{0,17})_([a-zA-Z0-9_-]{43})")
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
def pair(cid: int, user=Depends(access), db: Session = Depends(get_db)):
    pilot = own_character(db, user, cid)
    secret = secrets.token_urlsafe(32)
    data = {"version": user.auth_version, "eve_id": pilot.character_id, "pending": digest(secret),
            "expires": stamp() + PAIR_SECONDS}
    try:
        redis = store()
        counter = f"commander:pair:{user.id}:{stamp() // 60}"
        if redis.incr(counter) == 1:
            redis.expire(counter, 120)
        elif int(redis.get(counter) or 0) > 12:
            raise HTTPException(429, "Wait a minute before pairing again.")
        redis.set(key(user.id, cid), json.dumps(data), ex=PAIR_SECONDS)
    except RedisError:
        raise unavailable() from None
    return {"code": f"eqmc_{user.id}_{cid}_{secret}", "expires_at": iso(data["expires"])}


@router.delete("/characters/{cid}")
def revoke(cid: int, user=Depends(access), db: Session = Depends(get_db)):
    own_character(db, user, cid)
    try:
        store().delete(key(user.id, cid))
    except RedisError:
        raise unavailable() from None
    return {"cleared": True}


@router.get("/characters/{cid}")
def status(cid: int, user=Depends(access), db: Session = Depends(get_db)):
    pilot = own_character(db, user, cid)
    try:
        saved = store().get(key(user.id, cid))
    except RedisError:
        raise unavailable() from None
    row = json.loads(saved) if saved else {}
    now = stamp()
    if (not row or row["version"] != user.auth_version or row["eve_id"] != pilot.character_id
            or row["expires"] <= now):
        return {"state": "offline"}
    sample = row.get("sample")
    state = "pairing" if "pending" in row else "linked"
    if sample:
        state = "finished" if sample["finished"] else ("stale" if now - row["received"] > 20 else "live")
    return {"state": state, "expires_at": iso(row["expires"]), "sample": sample,
            "received_at": iso(row["received"]) if sample else None}


def update(db, auth, body):
    linking = isinstance(body, Link)
    match = TOKEN.fullmatch(auth or "")
    if not match or match[1] != ("eqmc" if linking else "eqmu"):
        raise deny()
    uid, cid = int(match[2]), int(match[3])
    location = key(uid, cid)
    credential = "pending" if linking else "upload"
    try:
        with store().pipeline() as pipe:
            pipe.watch(location)
            raw = pipe.get(location)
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
                row.pop("pending")
                row.update(upload=digest(secret), expires=now + LIVE_SECONDS)
                reply = {"token": f"eqmu_{uid}_{cid}_{secret}", "expires_at": iso(row["expires"])}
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
            pipe.set(location, json.dumps(row), ex=max(1, row["expires"] - now))
            pipe.execute()
            return reply
    except WatchError:
        raise HTTPException(409, "Link changed while the request was in progress") from None
    except RedisError:
        raise unavailable() from None


@router.post("/exchange")
def exchange(body: Link, authorization: str | None = Header(None), db: Session = Depends(get_db)):
    return update(db, authorization, body)


@router.post("/sample")
def sample(body: Sample, authorization: str | None = Header(None), db: Session = Depends(get_db)):
    return update(db, authorization, body)
