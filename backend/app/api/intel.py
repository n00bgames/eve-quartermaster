from __future__ import annotations
from datetime import datetime, timedelta, timezone
from uuid import uuid4
from typing import Literal
from pydantic import BaseModel, StrictBool
from app.services import intel_subjects
from app.services.permissions import quartermaster_read_only
from fastapi import APIRouter, Depends, HTTPException, Query, Response
from sqlalchemy import delete, func, or_, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from app.api.auth import get_current_user
from app.db.session import get_db
from app.domain.intel import parse_entities, utc
from app.models import User, EveCharacter, EveCorporation, EveAlliance, KillboardEntityName
from app.models.intel import IntelSubject, IntelCollection, IntelNote
from app.schemas.intel import ResolveInput, SubjectInput, CollectInput, NoteInput, NoteEditInput, NoteDeleteInput, SightingInput, AuthorizedRefreshInput
from app.services.intel_sources import PublicSource
from app.services.intel_reports import require_intel, subject_or_404, subject_payload, collection_payload, observe, build_report, name_map
from app.services.intel_authorized import private_enrichment, refresh_authorized
from app.services.audit import record_audit_event
from app.services import intel_sightings
from app.services.character_notes import visible as visible_notes, clean_body


def access(response: Response,user: User=Depends(get_current_user),db: Session=Depends(get_db)):
    require_intel(user,db);response.headers["Cache-Control"]="private, no-store"
    return user

router=APIRouter(prefix="/intel",tags=["intel"],dependencies=[Depends(access)])


def source_factory(): return PublicSource()


@router.post("/resolve")
async def resolve(payload: ResolveInput,user: User=Depends(get_current_user),db: Session=Depends(get_db)):
    try:inputs=parse_entities(payload.text)
    except ValueError as error:raise HTTPException(422,str(error)) from error
    names=[row["input"] for row in inputs if "eve_id" not in row]
    candidates={};warnings=[]
    if names:
        lowered=[name.casefold() for name in names]
        for kind,model,idcolumn in [("character",EveCharacter,EveCharacter.character_id),("corporation",EveCorporation,EveCorporation.corporation_id),("alliance",EveAlliance,EveAlliance.alliance_id)]:
            for eid,name in db.execute(select(idcolumn,model.name).where(func.lower(model.name).in_(lowered))).all():
                candidates[(kind,eid)]={"kind":kind,"eve_id":eid,"name":name}
        for row in db.scalars(select(IntelSubject).where(func.lower(IntelSubject.name).in_(lowered))).all():candidates[(row.kind,row.eve_id)]={"kind":row.kind,"eve_id":row.eve_id,"name":row.name}
        source=source_factory()
        try:
            found=await source.resolve(names)
            for kind in ("character","corporation","alliance"):
                for row in found.get(kind+"s",[]):
                    if row["name"].casefold() in lowered:candidates[(kind,int(row["id"]))]={"kind":kind,"eve_id":int(row["id"]),"name":row["name"]}
        except Exception:warnings.append("Public name lookup is unavailable; only locally cached exact matches are shown")
        finally:await source.close()
    result=[]
    for row in inputs:
        matches=[value for value in candidates.values() if value["name"].casefold()==row["input"].casefold()] if "eve_id" not in row else [{"kind":row["kind"],"eve_id":row["eve_id"],"name":f"{row['kind'].title()} {row['eve_id']}"}]
        result.append({"input":row["input"],"state":"resolved" if len(matches)==1 else "ambiguous" if matches else "unresolved","candidates":matches})
    return {"rows":result,"warnings":warnings}


@router.get("/subjects")
def subjects(q: str=Query(default="",max_length=255),kind: str=Query(default="",max_length=16),user: User=Depends(get_current_user),db: Session=Depends(get_db)):
    query=select(IntelSubject).where(IntelSubject.archived.is_(False)).order_by(IntelSubject.priority.desc(),func.lower(IntelSubject.name),IntelSubject.eve_id).limit(200)
    if q:query=query.where(IntelSubject.name.ilike(f"%{q}%"))
    if kind:query=query.where(IntelSubject.kind==kind)
    rows=db.scalars(query).all()
    result=[]
    for row in rows:
        latest=db.scalar(select(IntelCollection).where(IntelCollection.subject_id==row.id).order_by(IntelCollection.created_at.desc()).limit(1))
        result.append({"id":row.id,"kind":row.kind,"eve_id":row.eve_id,"name":row.name,"updated_at":row.updated_at,"latest_collection":collection_payload(latest) if latest else None})
    return result


@router.get("/subject-tree")
def subject_tree(q: str=Query("",max_length=255), user: User=Depends(get_current_user), db: Session=Depends(get_db)):
    return [{**a,"corporations":[{k:v for k,v in c.items() if k!="pilots"} for c in a["corporations"]]} for a in intel_subjects.catalog(db,q)]

@router.get("/subject-tree/pilots")
def subject_pilots(alliance: str, corporation: str, q: str=Query("",max_length=255), offset: int=Query(0,ge=0), limit: int=Query(50,ge=1,le=100), user: User=Depends(get_current_user), db: Session=Depends(get_db)):
    for a in intel_subjects.catalog(db,q):
        if a["key"] != alliance: continue
        for c in a["corporations"]:
            if c["key"] == corporation: return {"rows":c["pilots"][offset:offset+limit],"total":c["pilot_count"]}
    return {"rows":[],"total":0}

class PriorityInput(BaseModel):
    priority: StrictBool

@router.patch("/subjects/{subject_id}/priority")
def priority(subject_id: int, payload: PriorityInput, user: User=Depends(get_current_user), db: Session=Depends(get_db)):
    if quartermaster_read_only(user,db): raise HTTPException(403,"Your role cannot change dossiers")
    row=db.scalar(select(IntelSubject).where(IntelSubject.id==subject_id).with_for_update())
    if row is None: raise HTTPException(404,"Intel subject not found")
    if row.archived: raise HTTPException(409,"Re-create this dossier before marking a priority target")
    row.priority=payload.priority
    record_audit_event(db,event_kind="intel",title="Intel priority target changed",actor_user=user,body=f"subject={subject_id}; priority={payload.priority}")
    db.commit();return subject_payload(row)

@router.delete("/subjects/{subject_id}")
def delete_subject(subject_id: int, user: User=Depends(get_current_user), db: Session=Depends(get_db)):
    if quartermaster_read_only(user,db): raise HTTPException(403,"Your role cannot delete dossiers")
    row=db.scalar(select(IntelSubject).where(IntelSubject.id==subject_id).with_for_update())
    if row is None: raise HTTPException(404,"Intel subject not found")
    intel_subjects.remove_report(db,row)
    record_audit_event(db,event_kind="intel",title="Intel report deleted; notes retained",actor_user=user,body=f"subject={subject_id}; kind={row.kind}; eve_id={row.eve_id}")
    db.commit();return {"deleted":True,"notes_preserved":True}

@router.post("/subjects",status_code=201)
async def create_subject(payload: SubjectInput,user: User=Depends(get_current_user),db: Session=Depends(get_db)):
    at=datetime.now(timezone.utc)
    if payload.sighting:intel_sightings.validate(db,payload.sighting,payload.kind)
    existing=db.scalar(select(IntelSubject).where(IntelSubject.kind==payload.kind,IntelSubject.eve_id==payload.eve_id).with_for_update())
    if existing:
        if existing.archived:
            profile=intel_subjects.cached_organization(db,payload.kind,payload.eve_id)
            if profile:existing.public_data={"esi":{"state":"partial","data":profile,"notice":"Cached public affiliation identity. Collect public history to refresh the full profile."}}
            existing.archived=False;db.flush()
        if payload.sighting:intel_sightings.record(db,existing,payload.sighting,user,at);db.commit()
        db.commit()
        return subject_payload(existing)
    cached_profile=intel_subjects.cached_organization(db,payload.kind,payload.eve_id)
    if cached_profile:
        row=IntelSubject(kind=payload.kind,eve_id=payload.eve_id,name=cached_profile["name"],
            public_data={"esi":{"state":"partial","data":cached_profile,"notice":"Cached public affiliation identity. Collect public history to refresh the full profile."}},created_by_user_id=user.id)
        statement=intel_subjects.conflict_insert(db,IntelSubject).values(kind=row.kind,eve_id=row.eve_id,name=row.name,
            public_data=row.public_data,created_by_user_id=user.id).on_conflict_do_nothing(index_elements=["kind","eve_id"])
        created=db.execute(statement).rowcount
        if created:record_audit_event(db,event_kind="intel",title=f"Intel subject added: {row.name}"[:255],actor_user=user,body=f"{payload.kind}:{payload.eve_id}; cached affiliation identity")
        db.commit()
        return subject_payload(db.scalar(select(IntelSubject).where(IntelSubject.kind==payload.kind,IntelSubject.eve_id==payload.eve_id)))
    source=source_factory()
    try:
        profile=await source.profile(payload.kind,payload.eve_id)
        data={"esi":{"state":"available","fetched_at":datetime.now(timezone.utc).isoformat(),"data":profile}}
        name=profile["name"]
    except Exception as error:
        cached=name_map(db,payload.kind,{payload.eve_id})
        if payload.eve_id not in cached:raise HTTPException(502,"Public ESI identity lookup failed; retry before adding this subject") from error
        name=cached[payload.eve_id];data={"esi":{"state":"unavailable","data":{"name":name},"notice":"Identity from local public cache; public ESI unavailable"}}
    finally:await source.close()
    row=IntelSubject(kind=payload.kind,eve_id=payload.eve_id,name=name,public_data=data,created_by_user_id=user.id)
    db.add(row)
    try:db.flush()
    except IntegrityError:
        db.rollback()
        row=db.scalar(select(IntelSubject).where(IntelSubject.kind==payload.kind,IntelSubject.eve_id==payload.eve_id))
        if payload.sighting:intel_sightings.record(db,row,payload.sighting,user,at);db.commit()
        return subject_payload(row)
    stable={key:value for key,value in profile.items() if key!="source_errors"} if data["esi"]["state"]=="available" else {"name":name}
    observe(db,row,"esi",stable)
    if payload.sighting:intel_sightings.record(db,row,payload.sighting,user,at)
    record_audit_event(db,event_kind="intel",title=f"Intel subject added: {name}"[:255],actor_user=user,body=f"{payload.kind}:{payload.eve_id}")
    db.commit();return subject_payload(row)


@router.post("/subjects/{subject_id}/collect",status_code=202)
def collect(subject_id: int,payload: CollectInput,user: User=Depends(get_current_user),db: Session=Depends(get_db)):
    subject=subject_or_404(db,subject_id,lock=True)
    active=db.scalar(select(IntelCollection).where(IntelCollection.subject_id==subject_id,IntelCollection.status.in_(["queued","running"])))
    if active:return collection_payload(active)
    if (db.scalar(select(func.count()).select_from(IntelCollection).where(IntelCollection.status.in_(["queued","running"]))) or 0)>=100:raise HTTPException(409,"The intel queue is full; allow existing collections to finish")
    at=datetime.now(timezone.utc)
    row=IntelCollection(id=str(uuid4()),subject_id=subject_id,requested_by_user_id=user.id,status="queued",from_at=at-timedelta(days=payload.days),to_at=at,max_pages=payload.max_pages)
    db.add(row)
    try:db.flush()
    except IntegrityError:
        db.rollback();return collection_payload(db.scalar(select(IntelCollection).where(IntelCollection.subject_id==subject_id,IntelCollection.status.in_(["queued","running"]))))
    record_audit_event(db,event_kind="intel",title="Public intel collection queued",actor_user=user,body=f"subject={subject_id}; days={payload.days}; pages_per_feed={payload.max_pages}")
    db.commit();return collection_payload(row)


@router.get("/collections/{job_id}")
def collection(job_id: str,user: User=Depends(get_current_user),db: Session=Depends(get_db)):
    row=db.get(IntelCollection,job_id)
    if row is None:raise HTTPException(404,"Collection not found")
    return collection_payload(row)


@router.post("/collections/{job_id}/cancel")
def cancel(job_id: str,user: User=Depends(get_current_user),db: Session=Depends(get_db)):
    row=db.get(IntelCollection,job_id)
    if row is None:raise HTTPException(404,"Collection not found")
    db.execute(update(IntelCollection).where(IntelCollection.id==job_id,IntelCollection.status.in_(["queued","running"])).values(status="cancelled",finished_at=datetime.now(timezone.utc),lease_token=None,lease_until=None))
    record_audit_event(db,event_kind="intel",title="Intel collection cancelled",actor_user=user,body=job_id)
    db.commit();db.refresh(row);return collection_payload(row)


@router.post("/collections/{job_id}/retry",status_code=202)
def retry(job_id: str,user: User=Depends(get_current_user),db: Session=Depends(get_db)):
    row=db.get(IntelCollection,job_id)
    if row is None:raise HTTPException(404,"Collection not found")
    if row.status not in {"failed","partial","cancelled"} or row.stage=="finished":raise HTTPException(409,"Start a new collection to deepen a finished report; only interrupted collections can resume")
    active=db.scalar(select(IntelCollection.id).where(IntelCollection.subject_id==row.subject_id,IntelCollection.status.in_(["queued","running"])))
    if active:raise HTTPException(409,"Another collection for this subject is active")
    row.status="queued";row.available_at=datetime.now(timezone.utc);row.retry_count=0;row.lease_token=None;row.lease_until=None;row.finished_at=None
    try:db.commit()
    except IntegrityError:db.rollback();raise HTTPException(409,"Another collection for this subject became active")
    return collection_payload(row)


@router.get("/subjects/{subject_id}/report")
async def report(subject_id: int,from_at: datetime|None=None,to_at: datetime|None=None,
           association_max_attackers: int|None=Query(None,ge=1,le=10000),
           association_min_days: int=Query(1,ge=1,le=20000),
           association_sort: Literal["kills","days"]=Query("kills"),
           user: User=Depends(get_current_user),db: Session=Depends(get_db)):
    subject=subject_or_404(db,subject_id,include_archived=True)
    end=utc(to_at) if to_at else datetime.now(timezone.utc);start=utc(from_at) if from_at else end-timedelta(days=90)
    if start>=end or end-start>timedelta(days=20000):raise HTTPException(422,"Choose a positive report window of at most 20,000 days")
    result=build_report(db,subject,start,end,viewer_user_id=user.id,
        association_max_attackers=association_max_attackers,association_min_days=association_min_days,association_sort=association_sort)
    if subject.archived:return result
    uid=user.id
    def authorize():
        current=db.get(User,uid,populate_existing=True)
        if current is None:raise HTTPException(403,'Intel access is no longer available')
        require_intel(current,db)
        current_subject=db.get(IntelSubject,subject_id,populate_existing=True)
        if current_subject is None or current_subject.archived:raise HTTPException(409,'Report was deleted; reload the dossier')
    from app.services.intel_organization_names import hydrate
    return await hydrate(db,result,authorize,source_factory=source_factory)


@router.get("/subjects/{subject_id}/affiliations")
async def affiliations(subject_id:int,user:User=Depends(get_current_user),db:Session=Depends(get_db)):
    from app.services.intel_affiliations import load
    return await load(db,subject_or_404(db,subject_id))


@router.get("/subjects/{subject_id}/authorized")
def authorized(subject_id: int,user: User=Depends(get_current_user),db: Session=Depends(get_db)):
    subject=subject_or_404(db,subject_id)
    result=private_enrichment(db,user,subject)
    if result["state"]=="authorized":
        record_audit_event(db,event_kind="intel",title="Authorized intel enrichment viewed",actor_user=user,body=f"subject={subject_id}");db.commit()
    return result


@router.post("/subjects/{subject_id}/authorized/refresh")
async def authorized_refresh(subject_id: int,payload: AuthorizedRefreshInput,user: User=Depends(get_current_user),db: Session=Depends(get_db)):
    subject=subject_or_404(db,subject_id)
    result=await refresh_authorized(db,user,subject,payload.dataset)
    record_audit_event(db,event_kind="intel",title="Authorized intel enrichment refreshed",actor_user=user,body=f"subject={subject_id}; dataset={payload.dataset}");db.commit()
    return result


@router.get("/subjects/{subject_id}/notes")
def notes(subject_id: int,user: User=Depends(get_current_user),db: Session=Depends(get_db)):
    subject_or_404(db,subject_id,include_archived=True)
    rows=db.execute(select(IntelNote,User.display_name).join(User,User.id==IntelNote.author_user_id).where(IntelNote.subject_id==subject_id,visible_notes(user)).order_by(IntelNote.id.desc()).limit(100)).all()
    from app.services.permissions import can_view_at_least
    moderate=can_view_at_least(user,"admin",db)
    return [note_payload(row,name,user,db,moderate) for row,name in rows]


@router.post("/subjects/{subject_id}/notes",status_code=201)
def add_note(subject_id: int,payload: NoteInput,user: User=Depends(get_current_user),db: Session=Depends(get_db)):
    subject_or_404(db,subject_id,include_archived=True)
    if not payload.body.strip():raise HTTPException(422,"Write a note before saving")
    row=IntelNote(subject_id=subject_id,author_user_id=user.id,body=clean_body(payload.body),is_private=payload.is_private);db.add(row)
    record_audit_event(db,event_kind="intel",title="Intel analyst note added",actor_user=user,body=f"subject={subject_id}");db.commit()
    return note_payload(row,user.display_name,user,db)

def can_manage_note(row,user,db):
    from app.services.permissions import can_view_at_least
    return row.author_user_id==user.id or (not row.is_private and can_view_at_least(user,"admin",db))


def note_payload(row,author,user,db,moderate=None):
    allowed=can_manage_note(row,user,db) if moderate is None else row.author_user_id==user.id or (moderate and not row.is_private)
    return {"id":row.id,"body":row.body,"author":author,"created_at":row.created_at,"can_edit":allowed,"can_delete":allowed,"is_private":row.is_private,"can_change_visibility":row.author_user_id==user.id}


def managed_note(db,subject_id,note_id,user):
    subject_or_404(db,subject_id,include_archived=True)
    row=db.scalar(select(IntelNote).where(IntelNote.id==note_id,IntelNote.subject_id==subject_id,visible_notes(user)))
    if row is None:raise HTTPException(404,"Intel note not found")
    if not can_manage_note(row,user,db):raise HTTPException(403,"Only the note author or an administrator can change this note")
    return row


@router.patch("/subjects/{subject_id}/notes/{note_id}")
def edit_note(subject_id:int,note_id:int,payload:NoteEditInput,user:User=Depends(get_current_user),db:Session=Depends(get_db)):
    row=managed_note(db,subject_id,note_id,user)
    if payload.is_private!=row.is_private and row.author_user_id!=user.id:
        raise HTTPException(403,"Only the note author can change its visibility")
    if not payload.body.strip():raise HTTPException(422,"Write a note before saving")
    author=db.get(User,row.author_user_id).display_name
    changed=db.execute(update(IntelNote).where(IntelNote.id==row.id,IntelNote.subject_id==subject_id,IntelNote.body==payload.expected_body,IntelNote.is_private==payload.expected_is_private)
        .values(body=clean_body(payload.body),is_private=payload.is_private).execution_options(synchronize_session=False)).rowcount
    if changed!=1:raise HTTPException(409,"This note changed or was deleted. Reload the notes before trying again.")
    record_audit_event(db,event_kind="intel",title="Intel analyst note edited",actor_user=user,body=f"subject={subject_id}; note={note_id}")
    db.commit();db.refresh(row)
    return note_payload(row,author,user,db)


@router.delete("/subjects/{subject_id}/notes/{note_id}")
def delete_note(subject_id:int,note_id:int,payload:NoteDeleteInput,user:User=Depends(get_current_user),db:Session=Depends(get_db)):
    row=managed_note(db,subject_id,note_id,user)
    changed=db.execute(delete(IntelNote).where(IntelNote.id==row.id,IntelNote.subject_id==subject_id,IntelNote.body==payload.expected_body,IntelNote.is_private==payload.expected_is_private)
        .execution_options(synchronize_session=False)).rowcount
    if changed!=1:raise HTTPException(409,"This note changed or was deleted. Reload the notes before trying again.")
    record_audit_event(db,event_kind="intel",title="Intel analyst note deleted",actor_user=user,body=f"subject={subject_id}; note={note_id}")
    db.commit()
    return {"deleted":True,"id":note_id}

@router.get('/sighting-lookups')
def sighting_lookups(kind:Literal['system','ship'],q:str=Query('',max_length=120),user:User=Depends(get_current_user),db:Session=Depends(get_db)):
    return intel_sightings.lookup(db,kind,q)


@router.post('/subjects/{subject_id}/sightings',status_code=201)
def record_sighting(subject_id:int,payload:SightingInput,user:User=Depends(get_current_user),db:Session=Depends(get_db)):
    subject=subject_or_404(db,subject_id,lock=True)
    row=intel_sightings.record(db,subject,payload,user)
    db.commit()
    return intel_sightings.payload(row,user.display_name)
