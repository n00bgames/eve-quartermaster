from datetime import datetime,timezone
import json
import re
import time
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
from cryptography.exceptions import InvalidSignature
from fastapi import HTTPException
from app.core.config import get_settings
from app.core.security import encrypt_secret,decrypt_secret
from app.models.eqmbot import EQMBotGuild,EQMBotLink
from app.services.eqmbot_registry import COMMANDS

SNOWFLAKE = re.compile(r'^[0-9]{17,20}$')
PUBLIC_SCOPES = {'intel:resolve','intel:read','intel:refresh','market:read','navigation:route','navigation:jump','navigation:intel','scans:dscan','scans:local','sde:read','pi:resources:public'}


def now():return datetime.now(timezone.utc)


def seal(value):
    try:return encrypt_secret(value,get_settings().token_encryption_key)
    except Exception:raise HTTPException(503,'Configure EQM token encryption before enabling EQMBot') from None


def unseal(value):
    try:return decrypt_secret(value,get_settings().token_encryption_key)
    except Exception:raise HTTPException(503,'EQMBot credential is unavailable; reconfigure or relink it') from None


def verify_signature(public_key,signature,timestamp,body):
    try:
        if not timestamp or abs(time.time()-int(timestamp))>300:raise ValueError()
        if len(body)>65536:raise ValueError()
        key=Ed25519PublicKey.from_public_bytes(bytes.fromhex(public_key))
        key.verify(bytes.fromhex(signature or ''),timestamp.encode()+body)
    except (ValueError,TypeError,InvalidSignature):raise HTTPException(401,'Invalid Discord request signature') from None


def guild_access(db,guild_id,user_id,channel_id,command,roles):
    guild=db.get(EQMBotGuild,guild_id,populate_existing=True)
    if guild is None or not guild.enabled:raise HTTPException(403,'This Discord server is not enabled for EQMBot')
    rule=guild.command_rules.get(command,{})
    if not rule.get('enabled'):raise HTTPException(403,'This command is disabled for this server')
    allowed=set(rule.get('role_ids',[]))
    if guild_id not in allowed and not allowed.intersection(roles):raise HTTPException(403,'Your Discord roles cannot use this command')
    if rule.get('channel_ids') and channel_id not in rule['channel_ids']:raise HTTPException(403,'This command is not allowed in this channel')
    return guild


def check_context(db,config,guild_id,user_id,channel_id,command,roles):
    if command not in COMMANDS:raise HTTPException(422,'Unknown command')
    if guild_id:return guild_access(db,guild_id,user_id,channel_id,command,roles)
    if not config.allow_personal_dms:raise HTTPException(403,'EQMBot direct messages are disabled')
    if command not in ['help','link'] and db.get(EQMBotLink,user_id) is None:raise HTTPException(403,'Link your EQM account before using commands in a direct message')
    return None
