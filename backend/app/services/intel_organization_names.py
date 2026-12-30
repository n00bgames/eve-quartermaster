"""Bounded public organization-name repair for already-visible report references."""
import asyncio
from datetime import datetime, timedelta, timezone
from uuid import uuid4

from sqlalchemy import select
from app.domain.intel import utc
from app.models import EveAlliance, EveCorporation, KillboardEntityName
from app.models.intel import IntelSourceCache, IntelSubject
from app.services.character_notes import conflict_insert
from app.services.intel_sources import PublicSource

KINDS=('corporation','alliance')
LIMIT=200
BUDGET=6
MAX_CALLS=6


def now():return datetime.now(timezone.utc)
def key(kind,eid):return f'intel-organization-name:{kind}:{eid}'
def valid_id(eid):return type(eid) is int and 0<eid<=2147483647
def valid_name(name,kind,eid):
    return isinstance(name,str) and bool(name.strip()) and len(name)<=255 and not any(ord(c)<32 for c in name) and name.strip()!=f'{kind.title()} {eid}'


def cached_names(db,kind,ids):
    """Verified public names win over generated labels in tracked/subject rows."""
    result={};organization_times={}
    model,column=(EveCorporation,EveCorporation.corporation_id) if kind=='corporation' else (EveAlliance,EveAlliance.alliance_id)
    for offset in range(0,len(ids),400):
        batch=list(ids)[offset:offset+400]
        rows=db.execute(select(IntelSubject.eve_id,IntelSubject.name).where(IntelSubject.kind==kind,IntelSubject.eve_id.in_(batch))).all()
        rows+=db.execute(select(column,model.name).where(column.in_(batch))).all()
        for eid,name in rows:
            if valid_name(name,kind,eid):result[eid]=name.strip()
        for row in db.scalars(select(IntelSourceCache).where(IntelSourceCache.key.in_([f'intel-report-target:{kind}:{eid}' for eid in batch]))):
            eid=int(row.key.rsplit(':',1)[1]);name=row.payload.get('name')
            if valid_name(name,kind,eid):result.setdefault(eid,name.strip())
        for row in db.scalars(select(IntelSourceCache).where(IntelSourceCache.key.in_([f'organization:{kind}:{eid}' for eid in batch]))):
            eid=int(row.key.rsplit(':',1)[1]);name=row.payload.get('name')
            if valid_name(name,kind,eid):
                result[eid]=name.strip()
                if not row.payload.get('unavailable'):organization_times[eid]=utc(row.expires_at)-timedelta(days=1)
        for row in db.scalars(select(KillboardEntityName).where(KillboardEntityName.category==kind,KillboardEntityName.eve_id.in_(batch)).execution_options(populate_existing=True)):
            if row.eve_id in organization_times and (row.resolved_at is None or utc(row.resolved_at)<organization_times[row.eve_id]):continue
            if valid_name(row.name,kind,row.eve_id):result[row.eve_id]=row.name.strip()
    return result


def references(report,profile=None):
    refs=[]
    def add(kind,eid):
        if kind in KINDS and valid_id(eid) and (kind,eid) not in refs:refs.append((kind,eid))
    identity=report.get('subject') or report.get('target') or {}
    add(identity.get('kind'),identity.get('eve_id'))
    data=((identity.get('public_data') or {}).get('esi') or {}).get('data') or {}
    profiles=[p for p in (profile,data) if isinstance(p,dict)]
    for p in profiles:
        for kind in KINDS:add(kind,p.get(kind+'_id'))
        add('corporation',p.get('executor_corporation_id'))
    for row in [*report.get('associates',[]),*(report.get('summary') or {}).get('associates',[])]:add(row.get('kind'),row.get('id'))
    for key_name in ("partners","enemies","support","structure_targets"):
        for row in report.get("fleet",{}).get(key_name,[]):add(row["kind"],row["id"])
    for row in report.get('affiliations',[]):add(row.get('kind'),row.get('eve_id'))
    for p in profiles:
        for row in p.get('history',[])[:500]:
            if isinstance(row,dict):
                for kind in KINDS:add(kind,row.get(kind+'_id'))
        for eid in p.get('corporation_ids',[])[:500]:add('corporation',eid)
        for row in p.get('corporations',[])[:500]:
            if isinstance(row,dict):add('corporation',row.get('id',row.get('eve_id')))
    return refs,profiles


def decorate(report,profiles,names):
    for identity in (report.get('subject'),report.get('target')):
        if identity and (name:=names.get((identity.get('kind'),identity.get('eve_id')))):identity['name']=name
    for row in [*report.get('associates',[]),*(report.get('summary') or {}).get('associates',[])]:
        if name:=names.get((row.get('kind'),row.get('id'))):row['name']=name
    for key_name in ("partners","enemies","support","structure_targets"):
        for row in report.get("fleet",{}).get(key_name,[]):
            if name:=names.get((row["kind"],row["id"])):row["name"]=name
    for row in report.get('affiliations',[]):
        if name:=names.get((row.get('kind'),row.get('eve_id'))):row['name']=name
    for p in profiles:
        if name:=names.get(('corporation',p.get('executor_corporation_id'))):p['executor_corporation_name']=name
        for entry in [p,*[r for r in p.get('history',[]) if isinstance(r,dict)]]:
            for kind in KINDS:
                if name:=names.get((kind,entry.get(kind+'_id'))):entry[kind+'_name']=name
        for row in p.get('corporations',[]):
            if isinstance(row,dict) and (name:=names.get(('corporation',row.get('id',row.get('eve_id'))))):row['name']=name


async def hydrate(db,report,authorize,profile=None,source_factory=PublicSource):
    """Resolve only organizations mentioned in this report, without enrolling entities."""
    refs,profiles=references(report,profile)
    names={(kind,eid):name for kind in KINDS for eid,name in cached_names(db,kind,{eid for k,eid in refs if k==kind}).items()}
    pending=[];at=now();token=uuid4().hex
    for kind,eid in refs[:LIMIT]:
        if (kind,eid) in names:continue
        saved=db.get(IntelSourceCache,key(kind,eid),populate_existing=True)
        if saved and utc(saved.expires_at)>at:continue
        stmt=conflict_insert(db,IntelSourceCache).values(key=key(kind,eid),payload={'lease':token},expires_at=at+timedelta(seconds=30))
        claimed=db.scalar(stmt.on_conflict_do_update(index_elements=['key'],set_={'payload':stmt.excluded.payload,'expires_at':stmt.excluded.expires_at},where=IntelSourceCache.expires_at<=at).returning(IntelSourceCache.key))
        if claimed:pending.append((kind,eid))
    db.commit()
    found={};calls=0;unavailable=False
    if pending:
        db.rollback();source=source_factory()
        try:
            ids=list(dict.fromkeys(eid for _,eid in pending))
            queue=[ids[i:i+100] for i in range(0,len(ids),100)]
            deadline=asyncio.get_running_loop().time()+BUDGET
            while queue and calls<MAX_CALLS:
                remaining=deadline-asyncio.get_running_loop().time()
                if remaining<=0:unavailable=True;break
                batch=queue.pop(0);calls+=1
                try:
                    rows=await asyncio.wait_for(source.names(batch),remaining)
                    if not isinstance(rows,list) or len(rows)>1000:raise ValueError('Invalid name response')
                    for row in rows:
                        if not isinstance(row,dict):continue
                        kind,eid,name=row.get('category'),row.get('id'),row.get('name')
                        if valid_id(eid) and eid in batch and (kind,eid) in pending and valid_name(name,kind,eid):found[(kind,eid)]=name.strip()
                except Exception as error:
                    unavailable=True
                    if getattr(error,'status_code',None)==404 and len(batch)>1:
                        split=len(batch)//2;queue.extend([batch[:split],batch[split:]])
            if queue:unavailable=True
        finally:await source.close()
        authorize()
        at=now()
        for kind,eid in pending:
            cached=db.get(IntelSourceCache,key(kind,eid),populate_existing=True)
            if not cached or cached.payload.get('lease')!=token:continue
            name=found.get((kind,eid))
            if name:
                stmt=conflict_insert(db,KillboardEntityName).values(eve_id=eid,category=kind,name=name,resolution_status='resolved',last_attempt_at=at,resolved_at=at)
                db.execute(stmt.on_conflict_do_update(index_elements=['eve_id'],set_={'name':name,'category':kind,'resolution_status':'resolved','last_attempt_at':at,'resolved_at':at}))
            cached.payload={'name':name,'status':'resolved' if name else 'unavailable','checked_at':at.isoformat()}
            cached.expires_at=at+timedelta(seconds=86400 if name else 60)
        db.commit()
    authorize()
    names={(kind,eid):name for kind in KINDS for eid,name in cached_names(db,kind,{eid for k,eid in refs if k==kind}).items()}
    decorate(report,profiles,names)
    unresolved=sum(pair not in names for pair in refs)
    report['name_resolution']=dict(requested=len(refs),resolved=len(refs)-unresolved,unresolved=unresolved,lookup_calls=calls,
        lookup_limited=len(refs)>LIMIT or calls>=MAX_CALLS,source_unavailable=unavailable,
        notice='Some corporation/alliance names could not be resolved; their IDs remain visible. Public lookup is bounded and retried after a shared cooldown.' if unresolved else '')
    return report
