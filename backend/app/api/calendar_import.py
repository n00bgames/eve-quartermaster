from datetime import datetime, timezone
from typing import Any
from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from app.api.auth import get_current_user
from app.db.session import get_db
from app.models import Doctrine, EsiToken, EveCharacter, Event, User
from app.models.calendar_import import ImportedCalendarEvent as Imported
from app.schemas.events import EventCreate
from app.services import calendar_import as service
from app.services.esi_scope_policy import allowed_scopes, effective_token_scopes
from app.services.events import can_create_event
from app.services.permissions import can_view_section

router=APIRouter(prefix='/calendar-import',tags=['EVE calendar import'])


def access(response:Response,user:User=Depends(get_current_user),db:Session=Depends(get_db)):
    response.headers['Cache-Control']='private, no-store'
    if not can_view_section(user,'calendar_events',db):
        raise HTTPException(403,'Calendar permission is required')
    return user


class PreviewInput(BaseModel):
    model_config=ConfigDict(extra='forbid')
    character_id:int=Field(gt=0)
    from_event:int|None=Field(default=None,gt=0,lt=2**63)


class SelectedInput(BaseModel):
    model_config=ConfigDict(extra='forbid')
    event_ids:list[int]=Field(min_length=1,max_length=20)


class FinalizeInput(SelectedInput):
    metadata:EventCreate|None=None
    share_with_eqm_audience:bool=False


class SharingInput(BaseModel):
    model_config=ConfigDict(extra='forbid')
    shared:bool


@router.get('/settings')
def settings(user:User=Depends(access),db:Session=Depends(get_db)):
    characters=[]
    for c in db.scalars(select(EveCharacter).where(EveCharacter.owner_user_id==user.id).order_by(EveCharacter.name)):
        try:service.own_token(db,user,c.id);authorized=True
        except HTTPException:authorized=False
        characters.append(dict(id=c.id,name=c.name,authorized=authorized,opted_out=c.sync_opt_out))
    imports=db.execute(select(Imported,Event).join(Event,Event.id==Imported.event_id)
        .where(Imported.user_id==user.id).order_by(Imported.imported_at.desc()).limit(100)).all()
    return dict(characters=characters,can_finalize=can_create_event(user,db),read_scope=service.SCOPE,
        imports=[dict(event_id=e.id,eve_event_id=i.eve_event_id,title=e.title,shared=i.shared,source_metadata=i.source_metadata) for i,e in imports])


def validate_consent_character(db,user_id,mode,eve_id):
    try:expected=int(mode.removeprefix('calendar_import_'))
    except ValueError as exc:raise HTTPException(400,'Invalid calendar authorization') from exc
    user=db.get(User,user_id,populate_existing=True)
    character=db.scalar(select(EveCharacter).where(EveCharacter.character_id==expected))
    if not user or user.deleted_at or not can_view_section(user,'calendar_events',db) or eve_id!=expected or not character or character.owner_user_id!=user_id or character.sync_opt_out:
        raise HTTPException(403,'Authorize the same linked pilot selected for calendar import')


@router.get('/characters/{character_id}/auth-url')
def consent(character_id:int,user:User=Depends(access),db:Session=Depends(get_db)):
    from app.api.esi import build_auth_url
    c=db.get(EveCharacter,character_id)
    if not c or c.owner_user_id!=user.id or c.sync_opt_out:
        raise HTTPException(404,'Eligible linked pilot not found')
    if service.SCOPE not in allowed_scopes(db,user):
        raise HTTPException(403,'Calendar consent is unavailable')
    token=db.scalar(select(EsiToken).where(EsiToken.user_id==user.id,EsiToken.character_id==c.id,
        EsiToken.revoked_at.is_(None)).order_by(EsiToken.created_at.desc(),EsiToken.id.desc()))
    scopes=(effective_token_scopes(token,db) if token else set())|{service.SCOPE,'publicData'}
    return build_auth_url(sorted(scopes),user,f'calendar_import_{c.character_id}')


@router.post('/previews')
async def preview(payload:PreviewInput,user:User=Depends(access),db:Session=Depends(get_db)):
    return await service.preview(db,user,payload.character_id,payload.from_event)


@router.post('/previews/{preview_id}/details')
async def details(preview_id:str,payload:SelectedInput,user:User=Depends(access),db:Session=Depends(get_db)):
    return await service.details(db,user,preview_id,sorted(set(payload.event_ids)))


def create_copy(db,user,source,payload,share):
    from app.api.events import add_event_children,event_corporation_missing,event_alliance_missing
    if payload.lead_character_id and db.get(EveCharacter,payload.lead_character_id) is None:
        raise HTTPException(422,'Unknown lead character')
    if payload.doctrine_id and db.get(Doctrine,payload.doctrine_id) is None:
        raise HTTPException(422,'Unknown doctrine')
    if payload.audience_corporation_id and event_corporation_missing(payload.audience_corporation_id,db):
        raise HTTPException(422,'Unknown audience corporation')
    if payload.audience_alliance_id and event_alliance_missing(payload.audience_alliance_id,db):
        raise HTTPException(422,'Unknown audience alliance')
    values=payload.model_dump(exclude={'locations','role_requirements','doctrine_requirements'})
    lead=db.get(EveCharacter,payload.lead_character_id) if payload.lead_character_id else None
    event=Event(**values,created_by_user_id=user.id,lead_name_snapshot=lead.name if lead else None,
        published_at=service.now() if payload.lifecycle_status=='scheduled' else None)
    db.add(event);add_event_children(event,payload,user,db);db.flush()
    imported=Imported(user_id=user.id,character_id=source['character_id'],eve_event_id=source['eve_event_id'],event_id=event.id,
        shared=share,source_metadata={k:v for k,v in source.items() if k not in {'instructions','character_id','detailed'}},imported_at=service.now())
    db.add(imported);db.flush()
    from app.services.audit import record_audit_event
    record_audit_event(db,event_kind='private_calendar_imported',title=f'EVE calendar event imported: {event.title}'[:255],
        actor_user=user,recipient_user_id=user.id)
    return event


@router.post('/previews/{preview_id}/finalize')
def finalize(preview_id:str,payload:FinalizeInput,user:User=Depends(access),db:Session=Depends(get_db)):
    if not can_create_event(user,db):
        raise HTTPException(403,'Calendar event creation permission is required to finalize imports')
    row=service.preview_owned(db,user,preview_id,lock=True)
    db.scalar(select(User).where(User.id==user.id).with_for_update())
    selected=sorted(set(payload.event_ids));available={e['eve_event_id']:e for e in row.events}
    if not set(selected)<=set(available) or any(not available[i].get('detailed') for i in selected):
        raise HTTPException(409,'Load details for the selected preview events before finalizing')
    if payload.metadata and len(selected)!=1:
        raise HTTPException(422,'Enrich one event at a time; bulk imports become private drafts')
    if payload.share_with_eqm_audience and payload.metadata is None:
        raise HTTPException(422,'Review metadata and the audience before sharing an imported event')
    events=[]
    for event_id in selected:
        source=available[event_id]
        existing=db.scalar(select(Imported).where(Imported.user_id==user.id,Imported.eve_event_id==event_id))
        if existing:
            if payload.metadata:
                raise HTTPException(409,'Already imported; edit the existing EQM event instead')
            events.append(db.get(Event,existing.event_id));continue
        metadata=payload.metadata or EventCreate(title=source['title'] or f'EVE event {event_id}',event_type='other',
            lifecycle_status='draft',start_at=source['start_at'],estimated_duration_minutes=source.get('duration_minutes'),
            instructions=source['instructions'],audience_kind='invite_only')
        events.append(create_copy(db,user,{**source,'character_id':row.character_id},metadata,payload.share_with_eqm_audience))
    db.commit()
    from app.api.events import get_visible_event,serialize_event
    return {'events':[serialize_event(get_visible_event(e.id,user,db),user,db,detail=True) for e in events],
        'event_map':{str(i.eve_event_id):i.event_id for i in db.scalars(select(Imported).where(Imported.user_id==user.id,Imported.eve_event_id.in_(selected)))}}


@router.patch('/imports/{event_id}/sharing')
def sharing(event_id:int,payload:SharingInput,user:User=Depends(access),db:Session=Depends(get_db)):
    row=db.scalar(select(Imported).where(Imported.event_id==event_id,Imported.user_id==user.id).with_for_update())
    if row is None:
        raise HTTPException(404,'Imported event not found')
    if not can_create_event(user,db):
        raise HTTPException(403,'Calendar event creation permission is required to share an import')
    row.shared=payload.shared;db.commit()
    return {'shared':row.shared,'event_id':row.event_id}
