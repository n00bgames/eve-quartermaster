from datetime import datetime, timezone
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy import select
from sqlalchemy.orm import Session
from app.api.auth import get_current_user
from app.db.session import get_db
from app.models import Event, RoleDefinition, User
from app.models.moon_schedule import MoonDrillSchedule as Schedule
from app.services.permissions import can_view_section, BUILT_IN_ROLES
from app.services.moon_schedules import manager, managed_event, visible
from app.domain.intel import utc

router = APIRouter(prefix='/structures/moon-schedules', tags=['moon drill scheduling'])
LABELS = {'start_extraction': 'Start moon extraction', 'fracture_chunk': 'Fracture moon chunk'}


def now():
    return datetime.now(timezone.utc)


def access(response: Response, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    response.headers['Cache-Control'] = 'private, no-store'
    if not can_view_section(user, 'structures', db):
        raise HTTPException(403, 'Structures permission is required')
    return user


class ScheduleInput(BaseModel):
    model_config = ConfigDict(extra='forbid')
    structure_name: str = Field(min_length=1, max_length=100)
    structure_id: int | None = Field(default=None, gt=0, le=9223372036854775807)
    moon: str = Field(min_length=1, max_length=150)
    action: Literal['start_extraction', 'fracture_chunk'] = 'fracture_chunk'
    scheduled_at: datetime
    chunk_ready_at: datetime | None = None
    status: Literal['planned', 'completed', 'cancelled'] = 'planned'
    roles: list[str] = Field(default_factory=list, max_length=30)
    details: str = Field(default='', max_length=1000)
    version: int = Field(default=0, ge=0)

    @field_validator('scheduled_at', 'chunk_ready_at')
    @classmethod
    def timezone_required(cls, value):
        if value is not None and value.utcoffset() is None:
            raise ValueError('Supply a timestamp with a UTC offset')
        return utc(value) if value else None


def serialize(row, user):
    return dict(id=row.id, structure_name=row.structure_name, structure_id=row.structure_id, moon=row.moon,
        action=row.action, scheduled_at=utc(row.scheduled_at).isoformat(),
        chunk_ready_at=utc(row.chunk_ready_at).isoformat() if row.chunk_ready_at else None,
        status=row.status, roles=row.roles, details=row.details, version=row.version, event_id=row.event_id,
        can_manage=row.owner_user_id == user.id)


@router.get('')
def listing(user: User = Depends(access), db: Session = Depends(get_db)):
    rows = db.scalars(select(Schedule).order_by(Schedule.scheduled_at.desc(), Schedule.id.desc()).limit(500)).all()
    role_names = set(BUILT_IN_ROLES) | set(db.scalars(select(RoleDefinition.name)))
    return {'can_create': manager(user, db), 'roles': sorted(role_names),
        'rows': [serialize(r, user) for r in rows if visible(r, user, db)]}


def save(db, user, payload, row=None):
    if not manager(user, db):
        raise HTTPException(403, 'Structures and calendar event creation permissions are required')
    if payload.status == 'planned' and payload.scheduled_at <= now():
        raise HTTPException(422, 'Choose a future planned firing time')
    if payload.action == 'fracture_chunk' and payload.chunk_ready_at and payload.scheduled_at < payload.chunk_ready_at:
        raise HTTPException(422, 'Plan the fracture at or after the chunk-ready time')
    known = set(BUILT_IN_ROLES) | set(db.scalars(select(RoleDefinition.name)))
    if set(payload.roles)-known or not payload.structure_name.strip() or not payload.moon.strip():
        raise HTTPException(422, 'Choose known audience roles and supply the structure and moon')
    if row:
        if row.owner_user_id != user.id:
            raise HTTPException(404, 'Schedule not found')
        if row.version != payload.version:
            raise HTTPException(409, 'Schedule changed; refresh before saving')
        event = db.get(Event, row.event_id)
    else:
        if payload.version != 0:
            raise HTTPException(409, 'A new schedule starts at version zero')
        # Serialize per-owner schedule creation.
        db.scalar(select(User).where(User.id == user.id).with_for_update())
        event = Event(title='', event_type='mining', lifecycle_status='scheduled', start_at=payload.scheduled_at,
            created_by_user_id=user.id, audience_kind='invite_only')
        db.add(event); db.flush()
        row = Schedule(owner_user_id=user.id, event_id=event.id, version=0)
        db.add(row)
    for key, value in payload.model_dump(exclude={'version'}).items():
        setattr(row, key, value.strip() if isinstance(value, str) else value)
    row.roles = sorted(set(row.roles)); row.version += 1
    event.title = f'{LABELS[row.action]} · {row.structure_name}'[:255]
    event.start_at = row.scheduled_at
    event.operational_area = row.moon
    event.instructions = f'Manual moon-drill plan. Operate the drill in EVE; EQM does not fire it or verify online status.\n{row.details}'
    event.lifecycle_status = {'planned':'scheduled', 'completed':'completed', 'cancelled':'cancelled'}[row.status]
    event.registration_status = 'open' if row.status == 'planned' else 'closed'
    event.completed_at = now() if row.status == 'completed' else None
    event.cancelled_at = now() if row.status == 'cancelled' else None
    db.commit()
    return serialize(row, user)


@router.post('', status_code=201)
def create(payload: ScheduleInput, user: User = Depends(access), db: Session = Depends(get_db)):
    return save(db, user, payload)


@router.put('/{schedule_id}')
def edit(schedule_id: int, payload: ScheduleInput, user: User = Depends(access), db: Session = Depends(get_db)):
    row = db.scalar(select(Schedule).where(Schedule.id == schedule_id, Schedule.owner_user_id == user.id).with_for_update())
    if row is None:
        raise HTTPException(404, 'Schedule not found')
    return save(db, user, payload, row)
