"""Leased monthly public killmail backfill for organization reports."""
import asyncio
from datetime import timedelta
from uuid import uuid4

from fastapi import HTTPException
from sqlalchemy import func, select

from app.domain.intel import utc
from app.models import Killmail, KillmailDiscovery
from app.models.intel import IntelCollection, IntelSubject, IntelSourceCache
from app.services.audit import record_audit_event
from app.services.character_notes import conflict_insert
from app.services.intel_collection import now, owned_job, cache_put
from app.services.intel_report_refresh import matches
from app.services.intel_sources import ENTITY_MODIFIER, IntelSourceError
from app.services.killboard_sync import (discovery_identity, ensure_discovery,
    parse_killmail_time, upsert_enrichment, upsert_killmail)

ORGS = ("corporation", "alliance")


def months(end):
    """Newest first. Keep exact, exclusive UTC boundaries even on month edges."""
    start = end - timedelta(days=180)
    while end > start:
        first = (end - timedelta(microseconds=1)).replace(day=1, hour=0, minute=0, second=0, microsecond=0)
        yield first.strftime("%Y-%m"), max(first, start), end
        end = first


def key(kind, eid, month):
    return f"fleet-history:{kind}:{eid}:{month}"


def coverage(db, kind, eid, end):
    periods = list(months(end))
    keys = [key(kind, eid, month) for month, _, _ in periods]
    saved = {r.key: r for r in db.scalars(select(IntelSourceCache).where(IntelSourceCache.key.in_(keys)))}
    rows = []
    for month, start, stop in periods:
        record = saved.get(key(kind, eid, month))
        state = "unknown"
        if record and utc(record.payload["from"]) <= start:
            # Last-hour cache is usable, but expose the real collection cutoff.
            until = utc(record.payload["to"])
            if until >= stop or (until >= stop - timedelta(hours=1) and until > start):
                state = "stale" if utc(record.expires_at)<=now() else "capped" if record.payload["capped"] else "checked"
        rows.append(dict(month=month, status=state, checked_at=record.payload["checked_at"] if record else None,
                         through=record.payload["to"] if record else None))
    return rows


def enqueue(db, user, target, end):
    kind, eid = target["kind"], target["eve_id"]
    if kind not in ORGS:
        raise HTTPException(422, "Fleet history requires a corporation or alliance")
    periods = coverage(db, kind, eid, end)
    pending = [r["month"] for r in periods if r["status"] in ("unknown", "stale")]
    if not pending:
        return {"status": "cached"}
    db.execute(conflict_insert(db, IntelSubject).values(kind=kind, eve_id=eid, name=target["name"],
        created_by_user_id=user.id, public_data={}).on_conflict_do_nothing(index_elements=["kind","eve_id"]))
    subject = db.scalar(select(IntelSubject).where(IntelSubject.kind == kind, IntelSubject.eve_id == eid).with_for_update())
    if subject.archived:
        raise HTTPException(409, "Restore the archived dossier before collecting history")
    active = IntelCollection.status.in_(["queued", "running"])
    current = db.scalar(select(IntelCollection).where(IntelCollection.subject_id == subject.id, active))
    if current:
        if current.stage != "fleet" or abs(utc(current.to_at)-end) > timedelta(hours=1):
            raise HTTPException(409, "Another collection is running for this dossier. Run again when it finishes.")
        return {"id":current.id, "status":current.status}
    if db.scalar(select(func.count()).select_from(IntelCollection).where(active)) >= 100:
        raise HTTPException(409, "Intel queue full. Retry later.")
    job = IntelCollection(id=str(uuid4()), subject_id=subject.id, requested_by_user_id=user.id,
        status="queued", from_at=end-timedelta(days=180), to_at=end, max_pages=100, stage="fleet",
        coverage={"pending":pending, "total":len(pending), "capped":[]})
    db.add(job)
    record_audit_event(db, event_kind="intel", title="Fleet history queued", actor_user=user,
                       body=f"{kind}:{eid} through {end.isoformat()}")
    db.commit()
    return {"id":job.id, "status":job.status}


async def fleet_page(job_id, token, source, factory):
    with factory() as db:
        row = owned_job(db, job_id, token)
        if row is None:
            return
        subject = db.get(IntelSubject, row.subject_id)
        kind, eid, page = subject.kind, subject.eve_id, row.page
        month = row.coverage["pending"][0]
        start, stop = next((a,b) for m,a,b in months(utc(row.to_at)) if m == month)
        db.commit()
    year, number = month.split("-")
    path = f"{ENTITY_MODIFIER[kind]}/{eid}/year/{year}/month/{int(number)}/page/{page}"
    raw = await source.zget(path)
    if not isinstance(raw, list) or len(raw) > 200:
        raise IntelSourceError("Invalid month response")
    refs = {}
    for item in raw:
        kid, digest = discovery_identity(item)
        if kid <= 0 or len(digest)>128 or not digest.isascii() or not digest.replace("-","").isalnum():
            raise IntelSourceError("Invalid killmail reference")
        refs[kid] = (digest, item)
    with factory() as db:
        known = {}
        for kid,at,payload in db.execute(select(Killmail.killmail_id, Killmail.killmail_time,
                Killmail.canonical_esi_payload).where(Killmail.killmail_id.in_(refs)).execution_options(yield_per=10)):
            if not matches(kind, eid, payload):
                raise IntelSourceError("Cached killmail scope mismatch")
            known[kid] = at
        seen = set(db.scalars(select(KillmailDiscovery.killmail_id).where(
            KillmailDiscovery.owner_type==kind, KillmailDiscovery.owner_id==eid,
            KillmailDiscovery.feed=="fleet", KillmailDiscovery.killmail_id.in_(refs))))
    gate = asyncio.Semaphore(4)

    async def canonical(kid):
        digest, _ = refs[kid]
        if kid in known:
            return kid, utc(known[kid]), None
        async with gate:
            payload = await source.killmail(kid, digest)
        if payload.get("killmail_id") != kid or not matches(kind, eid, payload):
            raise IntelSourceError("Unexpected killmail scope")
        return kid, utc(parse_killmail_time(payload["killmail_time"])), payload

    # Finish outstanding requests before closing the shared client. A failed page
    # retries from its durable checkpoint, reusing already stored batches.
    for offset in range(0,len(refs),16):
        batch = list(refs)[offset:offset+16]
        results = await asyncio.gather(*(canonical(k) for k in batch), return_exceptions=True)
        with factory() as db:
            row = owned_job(db, job_id, token)
            if row is None:
                return
            for result in results:
                if isinstance(result, BaseException):
                    continue
                kid, at, payload = result
                if at.strftime("%Y-%m") != month:
                    raise IntelSourceError("Month mismatch")
                if not start <= at < stop:
                    continue
                digest, item = refs[kid]
                if payload is not None and db.get(Killmail, kid) is None:
                    upsert_killmail(db, killmail_id=kid, killmail_hash=digest, esi_payload=payload,
                        zkill_payload=item, owner_type=kind, owner_id=eid, feed="fleet")
                    row.imported_count += 1
                else:
                    ensure_discovery(db, kid, kind, eid, "fleet")
                    if item.get("zkb",{}).get("totalValue") is not None:
                        upsert_enrichment(db, kid, item)
                    if kid not in seen:
                        row.reused_count += 1
            db.commit()
        for result in results:
            if isinstance(result, BaseException):
                raise result
    with factory() as db:
        row = owned_job(db, job_id, token)
        if row is None:
            return
        state = dict(row.coverage)
        state["pages"] = state.get("pages",0)+1
        if not raw or page >= row.max_pages:
            capped = bool(raw)
            if capped:
                state["capped"] = [*state["capped"], month]
            cache_put(db, key(kind,eid,month), {"from":start.isoformat(), "to":stop.isoformat(),
                "checked_at":now().isoformat(), "capped":capped},
                3600 if capped or stop > now()-timedelta(days=2) else 7*86400)
            state["pending"] = state["pending"][1:]
            row.page = 1
        else:
            row.page += 1
        row.retry_count = 0
        row.coverage = state
        row.lease_token = row.lease_until = None
        if state["pending"]:
            # Yield between pages so a large alliance cannot monopolize the worker.
            row.status = "queued"
            row.available_at = now()+timedelta(seconds=1)
        else:
            row.status = "partial" if state["capped"] else "completed"
            row.stage = "finished"
            row.finished_at = now()
        db.commit()
