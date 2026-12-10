from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
import hashlib
import hmac
import re
import secrets
import time
import uuid
from fastapi import HTTPException
from sqlalchemy import select, func
from app.models import User
from app.models.integration_key import IntegrationKey
from app.domain.intel import utc
from app.services.audit import record_audit_event
from app.services.intel_reports import require_intel
from app.services.permissions import can_view_section, quartermaster_read_only

SCOPES = {
    'intel:resolve': 'Resolve public EVE character, corporation, alliance and system names',
    'intel:read': 'Read public combat reports from retained killmail evidence',
    'intel:refresh': 'Request bounded public killmail refreshes using the shared heavy allowance',
    'market:read': 'Look up SDE items and public prices at the five main NPC trade hubs',
    'navigation:route': 'Search systems and plot normal gate routes with avoidance settings',
    'navigation:jump': 'Plot jump routes, fuel and public station/range guidance',
    'navigation:keepstar': 'Use imported Keepstar locations for private jump routes (Navigation access required)',
    'navigation:intel': 'Check public system combat/industrial intel and route gatechecks',
    'scans:dscan': 'Analyze pasted directional scans using the SDE',
    'scans:local': 'Analyze pasted local/fleet pilot lists using public ESI affiliations',
    'sde:read': 'Search public SDE types, skill groups and solar systems',
    'pi:read': 'Read only your own consented characters’ cached PI states (personal data)',
    'pi:resources': 'Read planet surveys including your personal overrides (personal data)',
    'pi:resources:public': 'Read only public SDE/community planet resource rankings (shareable; no manual surveys)',
    'skills:read': 'Read only your own consented characters’ cached queues and SP categories (personal data)',
}
HEAVY_SCOPES = {'intel:refresh', 'navigation:intel', 'scans:local'}
TOKEN_PATTERN = re.compile(r'^eqm_([0-9a-f]{32})_([A-Za-z0-9_-]{43})$')


@dataclass(frozen=True)
class Principal:
    key_id: str
    owner_id: int


def now():
    return datetime.now(timezone.utc)


def available_scopes(db, user):
    if user.deleted_at or user.password_reset_required:
        return []
    allowed = []
    try:
        require_intel(user, db)
    except HTTPException:
        pass
    else:
        allowed.extend(['intel:resolve', 'intel:read'])
        if not quartermaster_read_only(user, db):allowed.append('intel:refresh')
    for section, scopes in [('market', ['market:read']), ('navigation', ['navigation:route', 'navigation:jump', 'navigation:intel']), ('dscan', ['scans:dscan']), ('local_scan', ['scans:local'])]:
        if can_view_section(user, section, db):
            allowed.extend(scopes)
    if can_view_section(user, 'navigation', db):allowed.append('navigation:keepstar')
    if any(can_view_section(user, s, db) for s in ['market', 'navigation', 'industry']):allowed.append('sde:read')
    if can_view_section(user, 'planetary_industry', db):allowed.extend(['pi:read', 'pi:resources', 'pi:resources:public'])
    if can_view_section(user, 'skills', db):allowed.append('skills:read')
    return allowed


def metadata(row, allowed):
    effective = [s for s in row.scopes if s in allowed]
    status = 'revoked' if row.revoked_at else 'expired' if utc(row.expires_at) <= now() else 'active'
    if status == 'active' and not effective:
        status = 'permissions unavailable'
    return dict(id=row.id, name=row.name, prefix=row.prefix, scopes=row.scopes, effective_scopes=effective,
        requests_per_minute=row.requests_per_minute, heavy_per_hour=row.heavy_per_hour, created_at=row.created_at, expires_at=row.expires_at,
        revoked_at=row.revoked_at, last_used_at=row.last_used_at, status=status)


def create_key(db, user, body, *, commit=True):
    # Serialize creations by the same owner so concurrent requests cannot bypass the cap.
    user = db.scalar(select(User).where(User.id == user.id).with_for_update().execution_options(populate_existing=True))
    allowed = available_scopes(db, user)
    if not set(body.scopes) <= set(allowed):
        raise HTTPException(403, 'Your current permissions do not allow the selected scopes')
    count = db.scalar(select(func.count()).select_from(IntegrationKey).where(
        IntegrationKey.owner_user_id == user.id, IntegrationKey.revoked_at.is_(None), IntegrationKey.expires_at > now()))
    if count >= 20:
        raise HTTPException(409, 'Revoke an existing key before creating more than 20 active keys')
    key_id = uuid.uuid4().hex
    token = f'eqm_{key_id}_{secrets.token_urlsafe(32)}'
    row = IntegrationKey(id=key_id, owner_user_id=user.id, name=body.name, prefix=f'eqm_{key_id[:12]}',
        secret_hash=hashlib.sha256(token.encode()).hexdigest(), scopes=body.scopes,
        auth_version=user.auth_version or 0, requests_per_minute=body.requests_per_minute, heavy_per_hour=body.heavy_per_hour,
        created_at=now(), expires_at=now()+timedelta(days=body.expires_in_days))
    db.add(row)
    record_audit_event(db, event_kind='integration_key', title='Integration API key created', actor_user=user,
        body=f'Key {key_id}; scopes={",".join(row.scopes)}; expires={row.expires_at.isoformat()}')
    if commit:db.commit()
    else:db.flush()
    return {'key': metadata(row, allowed), 'token': token}


def checked(db, principal, scope):
    row = db.get(IntegrationKey, principal.key_id, populate_existing=True)
    user = db.get(User, principal.owner_id, populate_existing=True)
    if row is None or user is None or row.owner_user_id != principal.owner_id or row.revoked_at or utc(row.expires_at) <= now() or user.deleted_at or user.password_reset_required or row.auth_version != user.auth_version:
        raise HTTPException(401, 'API key is invalid, expired or revoked', headers={'WWW-Authenticate': 'Bearer'})
    allowed = available_scopes(db, user)
    if (scope is not None and (scope not in row.scopes or scope not in allowed)) or (scope is None and not set(row.scopes) & set(allowed)):
        raise HTTPException(403, 'This key or its owner does not have the required scope')
    return row, user


def authenticate(db, authorization, scope):
    if not authorization or not authorization.lower().startswith('bearer '):
        raise HTTPException(401, 'An integration API key is required', headers={'WWW-Authenticate': 'Bearer'})
    token = authorization[7:]
    match = TOKEN_PATTERN.fullmatch(token)
    row = db.get(IntegrationKey, match[1]) if match else None
    if row is None or not hmac.compare_digest(row.secret_hash, hashlib.sha256(token.encode()).hexdigest()):
        raise HTTPException(401, 'API key is invalid, expired or revoked', headers={'WWW-Authenticate': 'Bearer'})
    principal = Principal(row.id, row.owner_user_id)
    checked(db, principal, scope)
    # A database row lock makes quotas shared across workers and browser/bot processes.
    row = db.scalar(select(IntegrationKey).where(IntegrationKey.id == row.id).with_for_update().execution_options(populate_existing=True))
    checked(db, principal, scope)
    minute, hour = int(time.time() // 60), int(time.time() // 3600)
    count = row.request_count if row.request_window == minute else 0
    refresh_count = row.refresh_count if row.refresh_window == hour else 0
    if count >= row.requests_per_minute:
        db.rollback()
        raise HTTPException(429, 'API key request limit reached', headers={'Retry-After': str(60-int(time.time())%60)})
    if scope in HEAVY_SCOPES and refresh_count >= row.heavy_per_hour:
        db.rollback()
        raise HTTPException(429, 'API key heavy-operation limit reached', headers={'Retry-After': str(3600-int(time.time())%3600)})
    row.request_window, row.request_count = minute, count+1
    if scope in HEAVY_SCOPES:
        row.refresh_window, row.refresh_count = hour, refresh_count+1
    row.last_used_at = now()
    db.commit()
    return principal


def charge_refresh(db, principal, scope='intel:refresh'):
    """Charge an optional auto-refresh once, under the same durable key lock."""
    if scope not in HEAVY_SCOPES:raise ValueError('Not a heavy-operation scope')
    checked(db, principal, scope)
    row = db.scalar(select(IntegrationKey).where(IntegrationKey.id == principal.key_id)
        .with_for_update().execution_options(populate_existing=True))
    checked(db, principal, scope)
    hour = int(time.time() // 3600)
    count = row.refresh_count if row.refresh_window == hour else 0
    if count >= row.heavy_per_hour:
        db.rollback()
        raise HTTPException(429, 'API key heavy-operation limit reached',
            headers={'Retry-After': str(3600-int(time.time())%3600)})
    row.refresh_window, row.refresh_count = hour, count+1
    db.commit()
