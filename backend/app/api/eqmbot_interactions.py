import json
from datetime import timedelta
import re
from fastapi import APIRouter,BackgroundTasks,Depends,HTTPException,Request
from sqlalchemy import select,func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from app.db.session import get_db
from app.models.eqmbot import EQMBotConfig,EQMBotJob
from app.services.eqmbot_security import verify_signature,check_context,SNOWFLAKE,now,seal
from app.services.eqmbot_registry import COMMANDS,parse_options,private_reply

router=APIRouter(prefix='/eqmbot',tags=['signed Discord interactions'])


def reply(message):return {'type':4,'data':{'content':message[:1800],'flags':64,'allowed_mentions':{'parse':[]}}}


@router.post('/interactions')
async def interaction(request:Request,background:BackgroundTasks,db:Session=Depends(get_db)):
    config=db.get(EQMBotConfig,1)
    if config is None or not config.public_key:raise HTTPException(401,'Discord application is not configured')
    chunks=[];size=0
    async for chunk in request.stream():
        size+=len(chunk)
        if size>65536:raise HTTPException(413,'Interaction is too large')
        chunks.append(chunk)
    raw=b''.join(chunks)
    verify_signature(config.public_key,request.headers.get('x-signature-ed25519'),request.headers.get('x-signature-timestamp'),raw)
    try:payload=json.loads(raw)
    except ValueError:raise HTTPException(400,'Invalid interaction JSON') from None
    if not isinstance(payload,dict):raise HTTPException(400,'Invalid interaction')
    if payload.get('application_id') not in [None,config.application_id]:raise HTTPException(401,'Discord application mismatch')
    if payload.get('type')==1:return {'type':1}
    if not config.enabled:return reply('EQMBot is paused. Ask its administrator to enable it in EQM.')
    if payload.get('type')!=2 or payload.get('application_id')!=config.application_id:return reply('Unsupported EQMBot interaction')
    try:
        interaction_id=payload.get('id','');guild_id=payload.get('guild_id');channel_id=payload.get('channel_id')
        member=payload.get('member') or {};user=member.get('user') or payload.get('user') or {};user_id=user.get('id','')
        if not all(isinstance(v,str) and SNOWFLAKE.fullmatch(v) for v in [interaction_id,user_id]):raise ValueError('Invalid Discord identity')
        if any(v is not None and (not isinstance(v,str) or not SNOWFLAKE.fullmatch(v)) for v in [guild_id,channel_id]):raise ValueError('Invalid Discord context')
        roles=member.get('roles',[])
        if not isinstance(roles,list) or len(roles)>250 or any(not isinstance(r,str) or not SNOWFLAKE.fullmatch(r) for r in roles):raise ValueError('Invalid Discord roles')
        data=payload.get('data',{});subcommands=data.get('options',[])
        if data.get('name')!='eqm' or not isinstance(subcommands,list) or len(subcommands)!=1 or subcommands[0].get('type')!=1:raise ValueError('Choose an EQMBot subcommand')
        command=subcommands[0].get('name');options=parse_options(command,subcommands[0].get('options',[]))
        guild=check_context(db,config,guild_id,user_id,channel_id,command,roles)
        ephemeral=private_reply(command,options) or not (options.get('public') and guild and guild.allow_public_results)
        if command=='help':return reply('EQMBot commands: '+', '.join('/eqm '+c for c in COMMANDS)+'. Use Profile → EQMBot account link for personal PI/skills access. Commands remain subject to server roles, channels and API scopes.')
        token=payload.get('token','')
        if not isinstance(token,str) or not re.fullmatch(r'[A-Za-z0-9._-]{1,512}',token):raise ValueError('Invalid interaction token')
        existing=db.get(EQMBotJob,interaction_id)
        if existing:return {'type':5,'data':{'flags':64} if existing.ephemeral else {}}
        # Serialize admission, not execution. No Discord/ESI call occurs before ACK.
        db.execute(select(EQMBotConfig.id).where(EQMBotConfig.id==1).with_for_update()).first()
        recent=db.scalar(select(func.count()).select_from(EQMBotJob).where(EQMBotJob.discord_user_id==user_id,EQMBotJob.created_at>now()-timedelta(minutes=1))) or 0
        pending=db.scalar(select(func.count()).select_from(EQMBotJob).where(EQMBotJob.status.in_(['queued','running']))) or 0
        if recent>=10 or pending>=100:return reply('EQMBot is busy or you reached its command limit. Retry shortly.')
        row=EQMBotJob(id=interaction_id,discord_user_id=user_id,guild_id=guild_id,channel_id=channel_id,command=command,
            options_encrypted=seal(json.dumps(options)),interaction_token_encrypted=seal(token),application_id=config.application_id,
            ephemeral=ephemeral,status='queued',created_at=now(),expires_at=now()+timedelta(minutes=6),lease_until=0,attempts=0)
        db.add(row)
        try:db.commit()
        except IntegrityError:
            db.rollback();existing=db.get(EQMBotJob,interaction_id)
            if existing is None:raise
            return {'type':5,'data':{'flags':64} if existing.ephemeral else {}}
        from app.services.eqmbot_worker import enqueue_command
        background.add_task(enqueue_command,interaction_id)
        return {'type':5,'data':{'flags':64} if ephemeral else {}}
    except (ValueError,TypeError,KeyError,AttributeError):
        db.rollback();return reply('Invalid command options or context. Check /eqm help and try again.')
    except HTTPException as error:
        db.rollback();return reply(str(error.detail))
