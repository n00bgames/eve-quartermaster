from datetime import datetime
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Query, Response
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from app.api.auth import get_current_user
from app.db.session import get_db
from app.domain.intel import utc
from app.models import EsiToken, EveCharacter, EveGroup, EveType, User
from app.models.notification_delivery import NotificationDelivery as Delivery, NotificationPreference as Preference, UndockRule as Rule, UndockTracker as Tracker
from app.services import notification_delivery as service, undocked
from app.services.esi_scope_policy import allowed_scopes, effective_token_scopes

router = APIRouter(prefix='/notification-delivery', tags=['notification delivery'])


def account(response: Response, user: User = Depends(get_current_user)):
    response.headers['Cache-Control'] = 'private, no-store'
    return user


class PreferenceInput(BaseModel):
    model_config = ConfigDict(extra='forbid')
    enabled: bool = False
    browser: bool = False
    email: bool = False
    lead_minutes: int = Field(default=15, ge=1, le=1440)
    calendar_scope: Literal['attending', 'visible'] = 'attending'


class RuleInput(BaseModel):
    model_config = ConfigDict(extra='forbid')
    name: str = Field(min_length=1, max_length=100)
    character_id: int | None = Field(default=None, gt=0)
    filter_kind: Literal['any', 'hull', 'class'] = 'any'
    filter_id: int | None = Field(default=None, gt=0)
    duration_seconds: int = Field(default=300, ge=0, le=604800)
    enabled: bool = False
    browser: bool = False
    email: bool = False


def check_email(user, enabled, db):
    if enabled and (not service.smtp_ready() or not service.email_address(user)):
        raise HTTPException(409, 'Email needs a deliverable account email address and administrator SMTP configuration')


def own_rule(db, user, rule_id):
    row = db.scalar(select(Rule).where(Rule.id == rule_id, Rule.user_id == user.id).with_for_update())
    if row is None:
        raise HTTPException(404, 'Rule not found')
    return row


def require_reporter(user, db):
    if not service.reporter_access(user, db):
        raise HTTPException(403, 'Undocked Reporter permission is required')


def rules_payload(db, user):
    return [dict(id=r.id, name=r.name, character_id=r.character_id, filter_kind=r.filter_kind, filter_id=r.filter_id,
        duration_seconds=r.duration_seconds, enabled=r.enabled, browser=r.browser, email=r.email)
        for r in db.scalars(select(Rule).where(Rule.user_id == user.id).order_by(Rule.id))]


@router.get('/settings')
def settings(user: User = Depends(account), db: Session = Depends(get_db)):
    preferences = {p.source: p for p in db.scalars(select(Preference).where(Preference.user_id == user.id))}
    result = []
    for source in sorted(service.SOURCES):
        p = preferences.get(source)
        result.append(dict(source=source, allowed=service.source_access(user, source, db),
            enabled=bool(p and p.enabled), browser=bool(p and p.browser), email=bool(p and p.email),
            lead_minutes=p.lead_minutes if p else 15, calendar_scope=p.calendar_scope if p else 'attending'))
    recent = db.scalars(select(Delivery).where(Delivery.user_id == user.id).order_by(Delivery.id.desc()).limit(30)).all()
    return {'sources': result, 'reporter_allowed': service.reporter_access(user, db), 'smtp_configured': service.smtp_ready(),
        'email_available': bool(service.smtp_ready() and service.email_address(user)),
        'email_destination': service.email_address(user), 'push_status': 'planned',
        'recent': [dict(id=d.id, source=d.source, email_state=d.email_state, created_at=utc(d.created_at).isoformat(), **content)
            for d in recent if (content := service.payload(db, d, live=False))]}


@router.put('/settings/{source}')
def save_preference(source: Literal['structure', 'calendar', 'private_message'], payload: PreferenceInput,
                    user: User = Depends(account), db: Session = Depends(get_db)):
    if payload.enabled and not service.source_access(user, source, db):
        raise HTTPException(403, 'Permission for that notification source is required')
    check_email(user, payload.enabled and payload.email, db)
    db.scalar(select(User).where(User.id == user.id).with_for_update())
    row = service.preference(db, user.id, source)
    if row is None:
        row = Preference(user_id=user.id, source=source, enabled_since=service.now()); db.add(row)
    if not row.enabled and payload.enabled:
        row.enabled_since = service.now()
    for key, value in payload.model_dump().items():
        setattr(row, key, value)
    db.commit()
    return settings(user, db)


@router.get('/browser')
def browser(after_id: int | None = Query(default=None, ge=0), user: User = Depends(account), db: Session = Depends(get_db)):
    # First visit establishes a baseline; opening a tab never replays old PMs.
    if after_id is None:
        latest = db.scalar(select(func.max(Delivery.id)).where(Delivery.user_id == user.id)) or 0
        return {'cursor': latest, 'items': []}
    rows = db.scalars(select(Delivery).where(Delivery.user_id == user.id, Delivery.id > after_id).order_by(Delivery.id).limit(100)).all()
    return {'cursor': rows[-1].id if rows else after_id,
        'items': [dict(id=d.id, source=d.source, **content) for d in rows
            if d.browser and service.channels(db, d)[0] and (content := service.payload(db, d))]}


@router.get('/undocked')
def reporter(user: User = Depends(account), db: Session = Depends(get_db)):
    require_reporter(user, db)
    characters = db.scalars(select(EveCharacter).where(EveCharacter.owner_user_id == user.id).order_by(EveCharacter.name)).all()
    trackers = {t.character_id: t for t in db.scalars(select(Tracker).where(Tracker.user_id == user.id))}
    def character(c):
        t = trackers.get(c.id)
        return dict(id=c.id, name=c.name, authorized=undocked.character_token(db, user.id, c.id) is not None,
            opted_out=c.sync_opt_out, state=t.state if t else 'paused', ship_type_id=t.ship_type_id if t else None,
            undocked_since=utc(t.undocked_since).isoformat() if t and t.undocked_since else None,
            checked_at=utc(t.checked_at).isoformat() if t and t.checked_at else None)
    groups = db.scalars(select(EveGroup).where(EveGroup.category_id == 6, EveGroup.published.is_(True)).order_by(EveGroup.name)).all()
    ships = db.scalars(select(EveType).join(EveGroup, EveGroup.group_id == EveType.group_id)
        .where(EveGroup.category_id == 6, EveType.published.is_(True)).order_by(EveType.name).limit(2000)).all()
    return {'rules': rules_payload(db, user), 'characters': [character(c) for c in characters],
        'classes': [dict(id=g.group_id, name=g.name) for g in groups],
        'hulls': [dict(id=t.type_id, name=t.name, group_id=t.group_id) for t in ships]}


def apply_rule(db, user, payload, row):
    require_reporter(user, db)
    if not payload.name.strip():
        raise HTTPException(422, 'Give the rule a name')
    if payload.character_id:
        c = db.get(EveCharacter, payload.character_id)
        if not c or c.owner_user_id != user.id:
            raise HTTPException(404, 'Linked character not found')
        if payload.enabled and not undocked.character_token(db, user.id, c.id):
            raise HTTPException(409, 'Authorize location, online and ship access first; opted-out characters cannot be tracked')
    if payload.filter_kind == 'any':
        if payload.filter_id is not None:
            raise HTTPException(422, 'Any ship does not take a hull or class ID')
    else:
        entity = db.get(EveType if payload.filter_kind == 'hull' else EveGroup, payload.filter_id) if payload.filter_id else None
        group = db.get(EveGroup, entity.group_id) if entity and payload.filter_kind == 'hull' else entity
        if not entity or not group or group.category_id != 6 or not entity.published:
            raise HTTPException(422, 'Choose an installed ship hull or ship class')
    check_email(user, payload.enabled and payload.email, db)
    for key, value in payload.model_dump().items():
        setattr(row, key, value.strip() if key == 'name' else value)
    db.add(row); db.flush(); db.commit(); undocked.reconcile(db, user.id)


@router.post('/undocked/rules', status_code=201)
def create_rule(payload: RuleInput, user: User = Depends(account), db: Session = Depends(get_db)):
    require_reporter(user, db)
    db.scalar(select(User).where(User.id == user.id).with_for_update())
    if db.scalar(select(func.count()).select_from(Rule).where(Rule.user_id == user.id)) >= 30:
        raise HTTPException(409, 'Maximum 30 undock rules per account')
    apply_rule(db, user, payload, Rule(user_id=user.id))
    return reporter(user, db)


@router.put('/undocked/rules/{rule_id}')
def edit_rule(rule_id: int, payload: RuleInput, user: User = Depends(account), db: Session = Depends(get_db)):
    require_reporter(user, db); apply_rule(db, user, payload, own_rule(db, user, rule_id))
    return reporter(user, db)


@router.delete('/undocked/rules/{rule_id}')
def delete_rule(rule_id: int, user: User = Depends(account), db: Session = Depends(get_db)):
    # Owners can erase their rules even after losing enrollment permission.
    db.delete(own_rule(db, user, rule_id)); db.commit(); undocked.reconcile(db, user.id)
    return {'deleted': True}


def validate_consent_character(db, user_id, mode, eve_id):
    try:
        expected = int(mode.removeprefix('undocked_'))
    except ValueError as exc:
        raise HTTPException(400, 'Invalid undock authorization') from exc
    character = db.scalar(select(EveCharacter).where(EveCharacter.character_id == expected))
    if expected != eve_id or not character or character.owner_user_id != user_id or not service.reporter_access(db.get(User, user_id), db):
        raise HTTPException(403, 'Authorize the selected linked pilot for your own account')


@router.get('/undocked/characters/{character_id}/auth-url')
def consent(character_id: int, user: User = Depends(account), db: Session = Depends(get_db)):
    from app.api.esi import build_auth_url
    require_reporter(user, db)
    character = db.get(EveCharacter, character_id)
    if not character or character.owner_user_id != user.id or character.sync_opt_out:
        raise HTTPException(404, 'Eligible linked character not found')
    if not undocked.SCOPES <= allowed_scopes(db, user):
        raise HTTPException(403, 'Location consent is unavailable for this account')
    token = db.scalar(select(EsiToken).where(EsiToken.user_id == user.id, EsiToken.character_id == character.id,
        EsiToken.revoked_at.is_(None)).order_by(EsiToken.created_at.desc(), EsiToken.id.desc()))
    scopes = (effective_token_scopes(token, db) if token else set()) | undocked.SCOPES | {'publicData'}
    return build_auth_url(sorted(scopes), user, f'undocked_{character.character_id}')
