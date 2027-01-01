"""One upload-only Windows connection, independent of character recording grants."""
import json
import re
import secrets

from fastapi import APIRouter, Depends, Header, HTTPException, Query
from redis.exceptions import RedisError
from sqlalchemy import delete, select, update
from sqlalchemy.orm import Session

from app.api import commander as links
from app.api.journey import access
from app.db.session import get_db
from app.models import User
from app.models.commander_dashboard import DashboardFrame as Frame, DashboardSession as Run
from app.services.dashboard_sample import Snapshot
from app.services.permissions import can_view_section, quartermaster_read_only

router = APIRouter(prefix="/commander/dashboard", tags=["EQM Commander"], dependencies=[Depends(links.private)])
DURATION = 12 * 3600
CODE = re.compile(r"Bearer eqmb_([a-zA-Z0-9_-]{43})")
UPLOAD = re.compile(r"Bearer eqmf_([1-9][0-9]{0,17})_([a-zA-Z0-9_-]{43})")


def check(db, user, version):
    if (not user or user.deleted_at or user.password_reset_required or user.auth_version != version
            or not can_view_section(user, "navigation", db) or quartermaster_read_only(user, db)):
        raise links.deny()


def transient(sid):
    return f"dashboard:counters:{sid}"


@router.post("/pair")
def pair(user=Depends(access), db: Session = Depends(get_db)):
    check(db, user, user.auth_version)
    secret = secrets.token_urlsafe(32)
    try:
        store = links.store()
        limit = f"dashboard:limit:{user.id}:{links.stamp()//60}"
        count = store.incr(limit)
        if count == 1:
            store.expire(limit, 120)
        if count > 10:
            raise HTTPException(429, "Wait a minute before pairing again.")
        # The previous unused code becomes invalid immediately.
        key = f"dashboard:pending:{user.id}"
        with store.pipeline() as pipe:
            pipe.set(key, links.digest(secret), ex=300)
            pipe.set("dashboard:code:"+links.digest(secret), json.dumps([user.id, user.auth_version]), ex=300)
            pipe.execute()
    except RedisError:
        raise links.unavailable() from None
    return {"code": "eqmb_"+secret, "expires": links.stamp()+300}


@router.post("/exchange")
def exchange(authorization: str | None = Header(None), db: Session = Depends(get_db)):
    match = CODE.fullmatch(authorization or "")
    if not match:
        raise links.deny()
    hashed = links.digest(match[1])
    try:
        store = links.store()
        raw = store.getdel("dashboard:code:"+hashed)
        if not raw:
            raise links.deny()
        uid, version = json.loads(raw)
        user = db.scalar(select(User).where(User.id == uid).with_for_update())
        check(db, user, version)
        if store.get(f"dashboard:pending:{uid}") != hashed.encode():
            raise links.deny()
    except RedisError:
        raise links.unavailable() from None
    now = links.stamp()
    db.execute(update(Run).where(Run.user_id == uid, Run.credential.is_not(None)).values(credential=None))
    secret = secrets.token_urlsafe(32)
    run = Run(user_id=uid, auth_version=version, started=now, expires=now+DURATION, credential=links.digest(secret))
    db.add(run)
    db.commit()
    return {"token": f"eqmf_{run.id}_{secret}", "expires":run.expires}


@router.post("/sample")
def sample(body: Snapshot, authorization: str | None = Header(None), db: Session = Depends(get_db)):
    match = UPLOAD.fullmatch(authorization or "")
    if not match:
        raise links.deny()
    run = db.scalar(select(Run).where(Run.id == int(match[1])).with_for_update())
    now = links.stamp()
    if (not run or not run.credential or now >= run.expires or
            not secrets.compare_digest(run.credential, links.digest(match[2]))):
        raise links.deny()
    check(db, db.get(User,run.user_id,populate_existing=True), run.auth_version)
    if body.Sequence <= run.sequence:
        raise HTTPException(409, "Out-of-order dashboard update")
    if run.received is not None and now-run.received < 3 and not body.Finished:
        raise HTTPException(429, "Send at most one sample every three seconds")
    run.sequence = body.Sequence
    run.samples += 1
    run.received = now
    # Transient counters are excluded from all database columns and history responses.
    db.add(Frame(session_id=run.id, sequence=body.Sequence, received=now,
                 payload=body.model_dump(exclude={"Counters"})))
    if body.Finished:
        run.credential = None
    db.commit()
    try:
        if body.Counters and not body.Finished:
            links.store().set(transient(run.id),json.dumps([body.Sequence,body.model_dump()["Counters"]]),ex=20)
        else:
            links.store().delete(transient(run.id))
    except RedisError:
        pass  # History remains available if the short-lived cache is down.
    return {"ack": body.Sequence}


def summary(run, user, now):
    connected = run.credential and run.expires > now and run.auth_version == user.auth_version
    state = ("offline" if not connected else "waiting" if run.received is None else
             "stale" if now-run.received > 20 else "live")
    return dict(id=run.id, started=run.started, expires=run.expires, received=run.received,
                samples=run.samples, state=state)


def owned(db, user, sid, lock=False):
    query = select(Run).where(Run.id==sid, Run.user_id==user.id)
    run = db.scalar(query.with_for_update() if lock else query)
    if not run:
        raise HTTPException(404, "Session not found")
    return run


@router.get("")
def current(user=Depends(access), db: Session = Depends(get_db)):
    now = links.stamp()
    run = db.scalar(select(Run).where(Run.user_id == user.id).order_by(Run.id.desc()).limit(1))
    if not run:
        return {"session":None, "frame":None, "counters":[]}
    info = summary(run, user, now)
    frame = db.scalar(select(Frame.payload).where(Frame.session_id==run.id,Frame.sequence==run.sequence))
    counters = []
    if info["state"] == "live":
        try:
            raw = links.store().get(transient(run.id))
            if raw:
                seq, values = json.loads(raw)
                if seq == run.sequence:
                    counters = values
        except RedisError:
            pass
    return {"session":info, "frame":frame, "counters":counters}


@router.get("/sessions")
def sessions(before: int | None = None, user=Depends(access), db: Session = Depends(get_db)):
    query = select(Run).where(Run.user_id==user.id)
    if before is not None:
        query = query.where(Run.id < before)
    return [summary(r,user,links.stamp()) for r in db.scalars(query.order_by(Run.id.desc()).limit(30))]


@router.get("/sessions/{sid}")
def history(sid:int, after:int=Query(0,ge=0), user=Depends(access), db: Session = Depends(get_db)):
    run = owned(db,user,sid)
    rows = db.scalars(select(Frame).where(Frame.session_id==sid,Frame.sequence>after)
                      .order_by(Frame.sequence).limit(301)).all()
    return {"session":summary(run,user,links.stamp()),"more":len(rows)>300,
            "frames":[{"at":r.received,"data":r.payload} for r in rows[:300]]}


@router.post("/sessions/{sid}/disconnect")
def disconnect(sid:int, user=Depends(access), db: Session = Depends(get_db)):
    check(db,user,user.auth_version)
    run = owned(db,user,sid,True)
    run.credential = None
    db.commit()
    return {"disconnected":True}


@router.delete("/sessions/{sid}")
def remove(sid:int, user=Depends(access), db: Session = Depends(get_db)):
    check(db,user,user.auth_version)
    run = owned(db,user,sid,True)
    if summary(run,user,links.stamp())["state"] != "offline":
        raise HTTPException(409, "Disconnect first")
    db.execute(delete(Frame).where(Frame.session_id==sid))
    db.delete(run)
    db.commit()
    return {"removed":True}
