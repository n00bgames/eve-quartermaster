from fastapi import APIRouter,Depends,HTTPException,Query
from sqlalchemy import select,func
from sqlalchemy.orm import Session
from app.api.auth import get_current_user,require_role
from app.api.integration_keys import private
from app.core.config import get_settings
from app.db.session import get_db
from app.models import User,EveType
from app.models.eqmbot import EQMBotConfig,EQMBotGuild,EQMBotLink,EQMBotWatch,EQMBotDelivery,EQMBotJob
from app.models.integration_key import IntegrationKey
from app.schemas.eqmbot import BotConfigInput,GuildInput,PairInput,WatchInput
from app.schemas.integration_key import CreateKey
from app.services import integration_keys as keys,eqmbot_accounts as accounts
from app.services.eqmbot_security import now,seal,unseal,PUBLIC_SCOPES
from app.services.eqmbot_registry import COMMANDS,discord_command,manifest
from app.services.eqmbot_discord import Discord,DiscordError
from app.services.audit import record_audit_event

router=APIRouter(prefix='/eqmbot',tags=['EQMBot configuration'],dependencies=[Depends(private)])


def admin(user:User=Depends(get_current_user),db:Session=Depends(get_db)):
    require_role(user,'admin',db);return user


def config_payload(row):
    return dict(enabled=row.enabled if row else False,application_id=row.application_id if row else '',public_key=row.public_key if row else '',
        bot_token_set=bool(row and row.bot_token_encrypted),public_api_key_set=bool(row and row.public_api_key_encrypted),
        allow_personal_dms=row.allow_personal_dms if row else True,
        interactions_url=get_settings().frontend_url.rstrip('/')+get_settings().api_prefix+'/eqmbot/interactions')


def get_config(db):
    row=db.get(EQMBotConfig,1)
    if row is None:row=EQMBotConfig(id=1,enabled=False,application_id='',public_key='',allow_personal_dms=True,updated_at=now());db.add(row);db.flush()
    return row


@router.get('/config')
def settings(user:User=Depends(admin),db:Session=Depends(get_db)):
    row=db.get(EQMBotConfig,1)
    key=db.get(IntegrationKey,row.public_api_key_id) if row and row.public_api_key_id else None
    return {**config_payload(row),'commands':manifest(),'public_key':row.public_key if row else '',
        'public_credential':{'prefix':key.prefix,'expires_at':key.expires_at,'revoked':bool(key.revoked_at)} if key else None,
        'guilds':[dict(guild_id=r.guild_id,label=r.label,enabled=r.enabled,allow_public_results=r.allow_public_results,command_rules=r.command_rules) for r in db.scalars(select(EQMBotGuild).order_by(EQMBotGuild.label))],
        'recent_jobs':[dict(id=r.id,command=r.command,status=r.status,created_at=r.created_at,error=r.error) for r in db.scalars(select(EQMBotJob).order_by(EQMBotJob.created_at.desc()).limit(20))]}


@router.put('/config')
def save(body:BotConfigInput,user:User=Depends(admin),db:Session=Depends(get_db)):
    if (body.bot_token is not None and body.clear_bot_token) or (body.public_api_key is not None and body.clear_public_api_key):raise HTTPException(422,'Choose either replacing or clearing each credential')
    bot_cipher=public_cipher=public_id=None
    if body.bot_token is not None:
        if any(c.isspace() for c in body.bot_token):raise HTTPException(422,'Bot token contains whitespace')
        bot_cipher=seal(body.bot_token)
    if body.public_api_key is not None:
        principal=keys.authenticate(db,'Bearer '+body.public_api_key,None)
        key=db.get(IntegrationKey,principal.key_id)
        if not set(key.scopes)<=PUBLIC_SCOPES:raise HTTPException(422,'The shared bot credential must contain only public-tool scopes')
        public_cipher=seal(body.public_api_key);public_id=key.id
    row=get_config(db)
    if bot_cipher:row.bot_token_encrypted=bot_cipher
    if public_cipher:row.public_api_key_encrypted=public_cipher;row.public_api_key_id=public_id
    if body.clear_bot_token:row.bot_token_encrypted=None
    if body.clear_public_api_key:row.public_api_key_encrypted=None;row.public_api_key_id=None
    row.application_id=body.application_id;row.public_key=body.public_key.lower();row.allow_personal_dms=body.allow_personal_dms
    if body.enabled and not (row.application_id and row.public_key and row.bot_token_encrypted):raise HTTPException(422,'Configure application ID, Ed25519 public key and bot token before enabling EQMBot')
    row.enabled=body.enabled;row.updated_at=now()
    record_audit_event(db,event_kind='eqmbot',title='EQMBot configuration changed',actor_user=user,body=f'enabled={row.enabled}')
    db.commit();return config_payload(row)


@router.post('/public-key')
def generate_public_key(user:User=Depends(admin),db:Session=Depends(get_db)):
    seal('configuration-check');row=get_config(db)
    old=db.get(IntegrationKey,row.public_api_key_id) if row.public_api_key_id else None
    if old and old.owner_user_id==user.id and old.name=='EQMBot public tools':old.revoked_at=now()
    scopes=sorted(PUBLIC_SCOPES.intersection(keys.available_scopes(db,user)))
    if not scopes:raise HTTPException(403,'No grantable public bot scopes')
    result=keys.create_key(db,user,CreateKey(name='EQMBot public tools',scopes=scopes,expires_in_days=90,requests_per_minute=60,heavy_per_hour=60),commit=False)
    row.public_api_key_id=result['key']['id'];row.public_api_key_encrypted=seal(result['token']);row.updated_at=now();db.commit()
    return {'stored':True,'prefix':result['key']['prefix'],'scopes':scopes,'expires_at':result['key']['expires_at']}


@router.put('/guilds/{guild_id}')
def save_guild(guild_id:str,body:GuildInput,user:User=Depends(admin),db:Session=Depends(get_db)):
    if guild_id!=body.guild_id or set(body.command_rules)-set(COMMANDS):raise HTTPException(422,'Invalid server or command policy')
    row=db.get(EQMBotGuild,guild_id)
    if row is None:row=EQMBotGuild(guild_id=guild_id);db.add(row)
    row.label=body.label.strip();row.enabled=body.enabled;row.allow_public_results=body.allow_public_results
    row.command_rules={name:rule.model_dump() for name,rule in body.command_rules.items()}
    record_audit_event(db,event_kind='eqmbot',title='EQMBot server policy changed',actor_user=user,body=f'guild={guild_id}; enabled={row.enabled}')
    db.commit();return {'saved':True}


@router.get('/guilds/{guild_id}/discord')
async def guild_metadata(guild_id:str,user:User=Depends(admin),db:Session=Depends(get_db)):
    from app.services.eqmbot_security import SNOWFLAKE
    if not SNOWFLAKE.fullmatch(guild_id):raise HTTPException(422,'Invalid Discord server ID')
    config=db.get(EQMBotConfig,1)
    if not config or not config.bot_token_encrypted:raise HTTPException(409,'Configure a bot token first')
    client=Discord(unseal(config.bot_token_encrypted));db.rollback()
    try:return {'roles':await client.roles(guild_id),'channels':await client.channels(guild_id)}
    except DiscordError as exc:raise HTTPException(exc.status if exc.status<500 else 502,str(exc)) from None
    finally:await client.close()


@router.post('/register')
async def register(user:User=Depends(admin),db:Session=Depends(get_db)):
    row=db.get(EQMBotConfig,1)
    if not row or not row.application_id or not row.bot_token_encrypted:raise HTTPException(409,'Configure the application and bot token first')
    app_id=row.application_id;client=Discord(unseal(row.bot_token_encrypted));db.rollback()
    try:
        result=await client.request('POST',f'/applications/{app_id}/commands',discord_command())
        record_audit_event(db,event_kind='eqmbot',title='EQMBot commands registered',actor_user=user);db.commit()
        return {'registered':True,'command_id':result.get('id'),'command_count':len(COMMANDS)}
    except DiscordError as exc:raise HTTPException(exc.status if exc.status<500 else 502,str(exc)) from None
    finally:await client.close()


@router.get('/me')
def my_link(user:User=Depends(get_current_user),db:Session=Depends(get_db)):
    row=db.scalar(select(EQMBotLink).where(EQMBotLink.owner_user_id==user.id))
    key=db.get(IntegrationKey,row.api_key_id) if row and row.api_key_id else None
    allowed=keys.available_scopes(db,user);config=db.get(EQMBotConfig,1)
    return {'enabled':bool(config and config.enabled),'available_scopes':[dict(id=s,description=keys.SCOPES[s]) for s in allowed],
        'link':dict(discord_user_id=row.discord_user_id,created_at=row.created_at,key=keys.metadata(key,allowed) if key else None) if row else None}


@router.post('/me/pair')
def pair(body:PairInput,user:User=Depends(get_current_user),db:Session=Depends(get_db)):
    return accounts.pairing_code(db,user,body.scopes)


@router.delete('/me/link')
def unlink(user:User=Depends(get_current_user),db:Session=Depends(get_db)):
    accounts.unlink(db,user.id);return {'unlinked':True}


def watch_payload(r):return dict(id=r.id,guild_id=r.guild_id,channel_id=r.channel_id,label=r.label,kind=r.kind,enabled=r.enabled,
    interval_minutes=r.interval_minutes,options=r.options,next_check_at=r.next_check_at,last_checked_at=r.last_checked_at,last_status=r.last_status)


@router.get('/watches')
def watches(user:User=Depends(admin),db:Session=Depends(get_db)):
    return {'watches':[watch_payload(r) for r in db.scalars(select(EQMBotWatch).order_by(EQMBotWatch.id))],
        'deliveries':[dict(id=r.id,watch_id=r.watch_id,state=r.state,message_id=r.message_id,created_at=r.created_at,error=r.error) for r in db.scalars(select(EQMBotDelivery).order_by(EQMBotDelivery.created_at.desc()).limit(30))]}


def save_watch(db,body,row=None):
    if db.get(EQMBotGuild,body.guild_id) is None:raise HTTPException(422,'Add this Discord server before adding watches')
    if row is None and (db.scalar(select(func.count()).select_from(EQMBotWatch)) or 0)>=100:raise HTTPException(409,'Keep at most 100 watches')
    if body.kind=='market':
        item=db.get(EveType,body.type_id)
        if item is None:raise HTTPException(422,'Choose a valid imported SDE item')
        options={'type_id':item.type_id,'name':item.name,'hub':body.hub,'side':body.side,'direction':body.direction,'threshold':body.threshold,'change_percent':body.change_percent}
    elif body.kind=='character_kills':options={'character_name':body.character_name.strip()}
    else:options={'corporation_name':body.corporation_name.strip()}
    if row is None:row=EQMBotWatch();db.add(row)
    if row.options!=options:row.cursor={}
    row.guild_id=body.guild_id;row.channel_id=body.channel_id;row.label=body.label.strip();row.kind=body.kind;row.options=options
    row.enabled=body.enabled;row.interval_minutes=body.interval_minutes;row.lease=None;row.lease_until=0;row.next_check_at=0
    db.commit();return watch_payload(row)


@router.post('/watches')
def create_watch(body:WatchInput,user:User=Depends(admin),db:Session=Depends(get_db)):return save_watch(db,body)


@router.put('/watches/{watch_id}')
def update_watch(watch_id:int,body:WatchInput,user:User=Depends(admin),db:Session=Depends(get_db)):
    row=db.get(EQMBotWatch,watch_id)
    if row is None:raise HTTPException(404,'Watch not found')
    return save_watch(db,body,row)


@router.delete('/watches/{watch_id}')
def delete_watch(watch_id:int,user:User=Depends(admin),db:Session=Depends(get_db)):
    row=db.get(EQMBotWatch,watch_id)
    if row:db.delete(row);db.commit()
    return {'deleted':True}


@router.get('/items')
def items(q:str=Query(min_length=1,max_length=120),user:User=Depends(admin),db:Session=Depends(get_db)):
    return [dict(type_id=r.type_id,name=r.name) for r in db.scalars(select(EveType).where(EveType.name.ilike('%'+q+'%')).order_by(EveType.name).limit(20))]
