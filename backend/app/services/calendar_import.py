"""Read-only ESI source; server-owned previews and private-by-default EQM copies."""
import asyncio
from datetime import datetime, timedelta, timezone
import html
import re
from uuid import uuid4
from fastapi import HTTPException
from sqlalchemy import delete, select
from app.domain.intel import utc
from app.models import EsiToken, EveCharacter, Event, User
from app.models.calendar_import import CalendarImportPreview as Preview, ImportedCalendarEvent as Imported
from app.services.esi_client import EsiClient, gather_esi
from app.services.esi_scope_policy import effective_token_scopes
from app.services.permissions import can_view_section

SCOPE = 'esi-calendar.read_calendar_events.v1'


def now():
    return datetime.now(timezone.utc)


def mapping(db, event):
    return db.scalar(select(Imported).where(Imported.event_id == event.id)) if event.id else None


def own_token(db, user, character_id):
    character = db.get(EveCharacter, character_id, populate_existing=True)
    if not character or character.owner_user_id != user.id:
        raise HTTPException(404, 'Linked character not found')
    if character.sync_opt_out:
        raise HTTPException(409, 'This pilot has opted out of sync')
    token = next((t for t in db.scalars(select(EsiToken).where(EsiToken.user_id == user.id,
        EsiToken.character_id == character_id, EsiToken.revoked_at.is_(None)).order_by(EsiToken.created_at.desc(), EsiToken.id.desc()))
        if SCOPE in effective_token_scopes(t, db)), None)
    if token is None:
        raise HTTPException(409, 'Authorize read-only EVE calendar access for this pilot first')
    return character, token


def preview_owned(db, user, preview_id, lock=False):
    query = select(Preview).where(Preview.id == preview_id, Preview.user_id == user.id)
    row = db.scalar(query.with_for_update() if lock else query)
    if row is None:
        raise HTTPException(404, 'Preview not found')
    if utc(row.expires_at) <= now():
        raise HTTPException(410, 'Preview expired; fetch the calendar again')
    own_token(db, user, row.character_id)
    return row


def plain(value, limit):
    text = re.sub(r'<br\s*/?>', '\n', str(value or ''), flags=re.I)
    return html.unescape(re.sub(r'<[^>]*>', '', text))[:limit]


def timestamp(value):
    try:
        parsed = datetime.fromisoformat(str(value).replace('Z', '+00:00'))
        if parsed.utcoffset() is None:
            raise ValueError('Naive source date')
        return utc(parsed).isoformat()
    except (ValueError, TypeError):
        raise HTTPException(502, 'EVE returned an invalid calendar time')


def serialize(db, user, row):
    existing = {i.eve_event_id: i.event_id for i in db.scalars(select(Imported).where(Imported.user_id == user.id))}
    return dict(preview_id=row.id, character_id=row.character_id, fetched_at=utc(row.fetched_at).isoformat(),
        expires_at=utc(row.expires_at).isoformat(), next_from_event=row.events[-1]['eve_event_id'] if len(row.events)==50 else None,
        page_limit=50, events=[{**e, 'existing_event_id': existing.get(e['eve_event_id'])} for e in row.events])


async def preview(db, user, character_id, from_event=None):
    from app.services.esi_refresh import refresh_access_token
    character, token = own_token(db, user, character_id);eve_id=character.character_id
    access = await refresh_access_token(token)
    # Only read network sources after releasing the caller's read transaction.
    db.commit();client=EsiClient(access_token=access)
    try:
        summaries=await asyncio.wait_for(client.get(f'/characters/{eve_id}/calendar/', params={'from_event':from_event} if from_event else None),20)
    finally:
        await client.close()
    user=db.get(User,user.id,populate_existing=True)
    if not user or user.deleted_at or not can_view_section(user,'calendar_events',db):
        raise HTTPException(403,'Calendar permission changed during preview')
    own_token(db,user,character_id)
    if not isinstance(summaries,list) or len(summaries)>50:
        raise HTTPException(502,'Unexpected EVE calendar page')
    events=[];seen=set()
    for e in summaries:
        event_id=e.get('event_id') if isinstance(e,dict) else None
        if type(event_id) is not int or not 0<event_id<2**63 or event_id in seen:
            raise HTTPException(502,'Invalid EVE calendar event')
        seen.add(event_id)
        events.append(dict(eve_event_id=event_id,title=plain(e.get('title'),255),start_at=timestamp(e.get('event_date')),
            response=plain(e.get('event_response'),32),importance=e.get('importance'),detailed=False))
    db.execute(delete(Preview).where(Preview.expires_at < now()))
    old=db.scalars(select(Preview).where(Preview.user_id==user.id).order_by(Preview.fetched_at.desc()).offset(9)).all()
    for row in old:db.delete(row)
    at=now();row=Preview(id=str(uuid4()),user_id=user.id,character_id=character_id,events=events,fetched_at=at,expires_at=at+timedelta(minutes=30))
    db.add(row);db.commit();return serialize(db,user,row)


async def details(db,user,preview_id,event_ids):
    from app.services.esi_refresh import refresh_access_token
    row=preview_owned(db,user,preview_id);available={e['eve_event_id'] for e in row.events}
    if not set(event_ids)<=available:
        raise HTTPException(422,'Select events from this preview')
    character,token=own_token(db,user,row.character_id);eve_id=character.character_id
    access=await refresh_access_token(token);db.commit();client=EsiClient(access_token=access);semaphore=asyncio.Semaphore(4)
    async def read(event_id):
        async with semaphore:
            raw=await asyncio.wait_for(client.get(f'/characters/{eve_id}/calendar/{event_id}/'),10)
            if not isinstance(raw,dict) or raw.get('event_id')!=event_id:
                raise HTTPException(502,'EVE returned mismatched calendar details')
            duration=raw.get('duration')
            return event_id,dict(eve_event_id=event_id,title=plain(raw.get('title'),255),start_at=timestamp(raw.get('date')),
                duration_minutes=duration if type(duration) is int and 0<duration<=43200 else None,
                instructions=plain(raw.get('text'),20000),owner_type=plain(raw.get('owner_type'),32),owner_id=raw.get('owner_id'),
                owner_name=plain(raw.get('owner_name'),255),response=plain(raw.get('response'),32),importance=raw.get('importance'),detailed=True)
    try:
        values=dict(await asyncio.wait_for(gather_esi(*(read(i) for i in event_ids)),55))
    finally:
        await client.close()
    row=preview_owned(db,user,preview_id,lock=True)
    if not can_view_section(db.get(User,user.id,populate_existing=True),'calendar_events',db):
        raise HTTPException(403,'Calendar permission changed')
    row.events=[values.get(e['eve_event_id'],e) for e in row.events];db.commit()
    return serialize(db,user,row)
