from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy import select
from sqlalchemy.orm import Session
from app.api.auth import get_current_user
from app.db.session import get_db
from app.models import User
from app.models.integration_key import IntegrationKey
from app.schemas.integration_key import CreateKey
from app.services import integration_keys as keys
from app.services.audit import record_audit_event


def private(response: Response):
    response.headers['Cache-Control'] = 'private, no-store'
    response.headers['Referrer-Policy'] = 'no-referrer'


router = APIRouter(prefix='/integration-keys', tags=['integration key management'], dependencies=[Depends(private)])


@router.get('')
def listing(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    allowed = keys.available_scopes(db, user)
    rows = db.scalars(select(IntegrationKey).where(IntegrationKey.owner_user_id == user.id)
        .order_by(IntegrationKey.created_at.desc(), IntegrationKey.id).limit(100)).all()
    values = []
    for row in rows:
        value = keys.metadata(row, allowed)
        if value['status'] == 'active' and row.auth_version != user.auth_version:
            value['status'] = 'account credentials changed'
            value['effective_scopes'] = []
        values.append(value)
    return {'keys': values, 'available_scopes': [{'id': s, 'description': keys.SCOPES[s]} for s in allowed],
        'base_path': '/api/integrations/v1', 'active_limit': 20, 'history_limit': 100}


@router.post('', status_code=201)
def create(body: CreateKey, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return keys.create_key(db, user, body)


@router.post('/{key_id}/revoke')
def revoke(key_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    row = db.scalar(select(IntegrationKey).where(IntegrationKey.id == key_id, IntegrationKey.owner_user_id == user.id).with_for_update())
    if row is None:
        raise HTTPException(404, 'API key not found')
    if not row.revoked_at:
        row.revoked_at = keys.now()
        record_audit_event(db, event_kind='integration_key', title='Integration API key revoked', actor_user=user, body=f'Key {row.id}')
        db.commit()
    return {'revoked': True}
