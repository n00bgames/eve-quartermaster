from datetime import timedelta
import hashlib
import secrets
from fastapi import HTTPException
from sqlalchemy import delete,select
from app.domain.intel import utc
from app.models import User
from app.models.eqmbot import EQMBotPair,EQMBotLink
from app.models.integration_key import IntegrationKey
from app.schemas.integration_key import CreateKey
from app.services import integration_keys as keys
from app.services.eqmbot_security import now,seal


def pairing_code(db,user,scopes):
    # Validate every grant against the owner before minting the pairing capability.
    checked=CreateKey(name='EQMBot account',scopes=scopes)
    if not set(checked.scopes)<=set(keys.available_scopes(db,user)):raise HTTPException(403,'Selected scopes are unavailable')
    seal('configuration-check')
    db.execute(delete(EQMBotPair).where(EQMBotPair.owner_user_id==user.id))
    code=secrets.token_urlsafe(18);expires=now()+timedelta(minutes=10)
    db.add(EQMBotPair(code_hash=hashlib.sha256(code.encode()).hexdigest(),owner_user_id=user.id,owner_auth_version=user.auth_version,scopes=checked.scopes,expires_at=expires))
    db.commit()
    return {'code':code,'expires_at':expires,'scopes':checked.scopes}


def consume_pair(db,discord_user_id,code):
    hashed=hashlib.sha256(code.strip().encode()).hexdigest()
    pair=db.scalar(select(EQMBotPair).where(EQMBotPair.code_hash==hashed).with_for_update().execution_options(populate_existing=True))
    if pair is None or pair.used_at or utc(pair.expires_at)<=now():raise HTTPException(403,'Pairing code is invalid or expired; generate a new code in your own EQM Profile')
    user=db.get(User,pair.owner_user_id,populate_existing=True)
    if user is None or user.deleted_at or user.password_reset_required or user.auth_version!=pair.owner_auth_version:raise HTTPException(403,'EQM account authorization changed; generate a new pairing code')
    other=db.scalar(select(EQMBotLink).where(EQMBotLink.owner_user_id==user.id).with_for_update())
    linked=db.get(EQMBotLink,discord_user_id)
    if (other and other.discord_user_id!=discord_user_id) or (linked and linked.owner_user_id!=user.id):
        raise HTTPException(409,'A different account is already linked. Unlink it from its EQM Profile first')
    seal('configuration-check')
    if linked and linked.api_key_id:
        old=db.get(IntegrationKey,linked.api_key_id)
        if old and old.owner_user_id==user.id:old.revoked_at=now()
    credential=keys.create_key(db,user,CreateKey(name=f'EQMBot Discord {discord_user_id[-4:]}',scopes=pair.scopes,expires_in_days=90,requests_per_minute=30,heavy_per_hour=12),commit=False)
    pair.used_at=now()
    if linked is None:
        linked=EQMBotLink(discord_user_id=discord_user_id,owner_user_id=user.id,created_at=now());db.add(linked)
    linked.api_key_id=credential['key']['id'];linked.api_key_encrypted=seal(credential['token'])
    db.commit()
    return {'linked':True,'scopes':credential['key']['scopes'],'expires_at':credential['key']['expires_at']}


def unlink(db,user_id):
    row=db.scalar(select(EQMBotLink).where(EQMBotLink.owner_user_id==user_id).with_for_update())
    if row:
        key=db.get(IntegrationKey,row.api_key_id) if row.api_key_id else None
        if key and key.owner_user_id==user_id:key.revoked_at=now()
        db.delete(row)
    db.execute(delete(EQMBotPair).where(EQMBotPair.owner_user_id==user_id));db.commit()
