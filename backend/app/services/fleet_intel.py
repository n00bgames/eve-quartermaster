"""Public-only fleet analysis with independently invalidated UTC month caches."""
from datetime import timedelta

from sqlalchemy import exists, func, or_, select

from app.domain.fleet_intel import STRUCTURES, analyze, compact, metrics, reconstruct
from app.domain.intel import utc
from app.models import Killmail, KillmailAttacker, ZkillEnrichment
from app.models.eve_static import EveGroup, EveStargate
from app.models.intel import IntelSourceCache
from app.services.character_notes import conflict_insert
from app.services.fleet_history import coverage, months, now
from app.services.intel_reports import evidence_facts, name_map


def revision(db, subject, start, end):
    # Never reuse a rollup after canonical data or zKill valuations change.
    col = subject.kind+"_id"
    scope = or_(getattr(Killmail, "victim_"+col)==subject.eve_id,
        exists().where(KillmailAttacker.killmail_id==Killmail.killmail_id,
                       getattr(KillmailAttacker,col)==subject.eve_id))
    query = select(func.count(),func.max(Killmail.last_updated_at),func.max(ZkillEnrichment.updated_at)).select_from(
        Killmail).outerjoin(ZkillEnrichment,Killmail.killmail_id==ZkillEnrichment.killmail_id).where(
        scope,Killmail.killmail_time>=start,Killmail.killmail_time<end)
    return [str(x) for x in db.execute(query).one()]


def read_month(db, subject, start, stop, groups, gates, names):
    # Use a fixed calendar page so the sliding cutoff does not invalidate all months.
    first = start.replace(day=1,hour=0,minute=0,second=0,microsecond=0)
    key = f"fleet-v1:{subject.kind}:{subject.eve_id}:{first:%Y%m}"
    sig = revision(db,subject,first,stop)
    if sig[0]=="0":
        return [],{},False
    cached = db.get(IntelSourceCache,key)
    if cached and utc(cached.expires_at)>now() and cached.payload["sig"]==sig:
        data = cached.payload
        return ([e.copy() for e in data["rows"] if start<=utc(e["at"])<stop],
                {int(t):v for t,v in data["types"].items()},data["limited"])
    types, rows = {}, []
    limited = False
    # Bounded bisection prevents a busy recent month starving older evidence.
    pending = [(first,stop,0)]
    while pending:
        a,b,depth = pending.pop()
        facts, meta, cap = evidence_facts(db,subject,a,b)
        if cap and depth<2:
            middle = a+(b-a)/2
            pending.extend([(middle,b,depth+1),(a,middle,depth+1)])
            del facts
            continue
        limited |= cap
        for v in meta.values():
            v["group_name"] = names.get(v.get("group_id"))
        rows.extend(compact(facts,meta,subject.kind,subject.eve_id,groups))
        types.update({k:dict(name=v.get("name"),group_id=v.get("group_id"),group_name=v.get("group_name")) for k,v in meta.items()})
        del facts
    if not limited and len(rows)<=20000 and sum(len(e["pilots"]) for e in rows)<=120000:
        # Keep compact derived evidence so fights spanning months can be joined
        # at read time. Never cache raw killmails or staff data in this projection.
        month_rows = [dict(e,time=utc(e["at"])) for e in reversed(rows)]
        month_rows.sort(key=lambda e:(e["time"],e["id"]))
        stats = metrics(month_rows,list(reconstruct(month_rows,gates,types)),0)
        data = dict(sig=sig,rows=rows,types=types,limited=limited,stats=stats)
        stmt = conflict_insert(db,IntelSourceCache).values(key=key,payload=data,expires_at=now()+timedelta(hours=6))
        db.execute(stmt.on_conflict_do_update(index_elements=["key"],set_={"payload":stmt.excluded.payload,
                   "expires_at":stmt.excluded.expires_at}))
    return [e.copy() for e in rows if start<=utc(e["at"])<stop], types, limited


def assess(db, subject, end, start, facts, types, limited):
    end = utc(end)
    since = end-timedelta(days=180)
    periods = coverage(db,subject.kind,subject.eve_id,end)
    groups = STRUCTURES | set(db.scalars(select(EveGroup.group_id).where(EveGroup.category_id.in_([23,40,65]))))
    gates = {tuple(r) for r in db.execute(select(EveStargate.system_id,EveStargate.destination_system_id))}
    names = dict(db.execute(select(EveGroup.group_id,EveGroup.name).where(EveGroup.category_id==6)).all())
    if start<=since and not limited:
        types = {k:{**v,"group_name":names.get(v.get("group_id"))} for k,v in types.items()}
        rows = list(compact((f for f in facts if since<=f['time']<end),types,subject.kind,subject.eve_id,groups))
        truncated = False
    else:
        rows, types, truncated = [], {}, False
        for _,a,b in months(end):
            chunk, meta, cap = read_month(db,subject,a,b,groups,gates,names)
            rows.extend(chunk)
            types.update(meta)
            truncated |= cap
    checked = all(p["status"]=="checked" for p in periods) and not truncated
    result = analyze(rows,types,gates,end,checked)
    refs = [r for k in ("partners","enemies","support","structure_targets") for r in result[k]]
    names = name_map(db,subject.kind,{r["id"] for r in refs})
    for r in refs:
        r.update(kind=subject.kind,name=names.get(r["id"],f'{subject.kind.title()} {r["id"]}'))
    result.update(start=since.isoformat(),end=end.isoformat(),coverage=periods,limited=truncated,
        confidence="Low" if not checked or result["windows"][0]["fleets"]<5 or result["unknown_targets"]>len(rows)/4 else
                   "Moderate" if result["windows"][0]["fleets"]<30 else "High",
        notice="In development. Use as an intelligence signal only. Observed pilots are a lower bound. Shared kills do not prove fleet membership, fits or intent. "
               "Structure kills exclude unsuccessful attacks. ISK uses full known victim values, once per killmail. "
               "Unpriced records are excluded. Incomplete coverage can hide activity.")
    return result
