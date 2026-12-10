"""Durable command queue, permission rechecks and disabled-by-default dispatcher."""
import asyncio
from datetime import timedelta
import json
import logging
import time
import uuid
from sqlalchemy import delete,or_,select,update
from fastapi import HTTPException
from app.db.session import SessionLocal
from app.domain.intel import utc
from app.models.eqmbot import EQMBotConfig,EQMBotGuild,EQMBotLink,EQMBotJob,EQMBotPair,EQMBotWatch,EQMBotDelivery
from app.models.integration_key import IntegrationKey
from app.services.eqmbot_security import now,unseal,check_context,PUBLIC_SCOPES
from app.services.eqmbot_registry import required_scopes
from app.services.eqmbot_discord import Discord
from app.services.eqmbot_operations import EQMClient,BotError,execute,render,contains_personal
from app.services import integration_keys as keys,eqmbot_accounts as accounts

_task=None


def queue():
    from rq import Queue
    from app.services.sde_maintenance import queue_connection
    return Queue('eqmbot',connection=queue_connection())


def enqueue_command(job_id):
    try:
        q=queue();identifier='eqmbot-command-'+job_id
        prior=q.fetch_job(identifier)
        if prior and prior.get_status() in ['queued','started','deferred','scheduled']:return True
        if prior:prior.delete()
        q.enqueue('app.services.eqmbot_worker.run_command',job_id,job_id=identifier,job_timeout=180,result_ttl=0,failure_ttl=3600)
        return True
    except Exception:
        logging.getLogger(__name__).warning('EQMBot queue unavailable; durable jobs will be retried')
        return False


def config_snapshot(db):
    config=db.get(EQMBotConfig,1,populate_existing=True)
    if config is None or not config.enabled:raise BotError('EQMBot is paused')
    return config


def credential(db,config,discord_user_id,scopes,guild_id):
    link=db.get(EQMBotLink,discord_user_id,populate_existing=True)
    if link and link.api_key_id:
        key=db.get(IntegrationKey,link.api_key_id,populate_existing=True)
        if key and set(scopes)<=set(key.scopes):
            principal=keys.Principal(key.id,link.owner_user_id)
            for scope in scopes:keys.checked(db,principal,scope)
            return unseal(link.api_key_encrypted),principal,'personal'
    if not set(scopes)<=PUBLIC_SCOPES or not guild_id:
        if 'navigation:keepstar' in scopes:raise BotError('Pair your own EQM account in Profile with navigation:jump and navigation:keepstar to use private Keepstar routes.')
        raise BotError('Link your own EQM account and grant the required scopes in Profile')
    return public_credential(db,config,scopes)


def public_credential(db,config,scopes):
    key=db.get(IntegrationKey,config.public_api_key_id,populate_existing=True) if config.public_api_key_id else None
    if key is None or not config.public_api_key_encrypted:raise BotError('The bot has no configured public-tools credential')
    if not set(key.scopes)<=PUBLIC_SCOPES:raise BotError('The shared bot credential contains an invalid private-data scope')
    principal=keys.Principal(key.id,key.owner_user_id)
    for scope in scopes:keys.checked(db,principal,scope)
    return unseal(config.public_api_key_encrypted),principal,'public'


async def current_context(db,config,job,discord):
    roles=[]
    if job['guild_id']:
        db.rollback();member=await discord.member(job['guild_id'],job['discord_user_id'])
        roles=member.get('roles',[])
        channel=await discord.channel(job['channel_id'])
        if channel.get('guild_id')!=job['guild_id']:raise BotError('Discord channel does not belong to the configured server')
    return check_context(db,config,job['guild_id'],job['discord_user_id'],job['channel_id'],job['command'],roles)


def private_ownership(db,principal,command,result):
    if command not in ['pi','skills']:return
    from app.api.integration_personal import owned_characters
    dataset='pi' if command=='pi' else 'skills'
    allowed={c.id for c in owned_characters(db,principal.owner_id,dataset)}
    requested={c['id'] for c in result.get('characters',[])} if command=='pi' else {result['character']['id']}
    if not requested<=allowed:raise BotError('Character ownership, consent or collection preference changed; retry the command')


def active_job(db,job_id,lease):
    row=db.get(EQMBotJob,job_id,populate_existing=True)
    if row is None or row.status!='running' or row.lease!=lease or row.lease_until<=time.time() or utc(row.expires_at)<=now():raise BotError('This command expired or was superseded')
    return row


async def perform(job_id,lease,job):
    discord=client=None
    principal=source_kind=None;scopes=[]
    with SessionLocal() as db:
        try:
            config=config_snapshot(db)
            if config.application_id!=job['application_id']:raise BotError('Discord application configuration changed; retry the command')
            bot_cipher=config.bot_token_encrypted
            discord=Discord(unseal(config.bot_token_encrypted))
            await current_context(db,config,job,discord)
            config=config_snapshot(db);active_job(db,job_id,lease)
            options=json.loads(unseal(job['options_encrypted']))
            if job['command']=='link':
                result=accounts.consume_pair(db,job['discord_user_id'],options['code'])
                content='Your Discord identity is linked to your EQM account. Granted scopes: '+', '.join(result['scopes'])+'. Personal results remain private.'
                attachment=None
            else:
                scopes=required_scopes(job['command'],options)
                token,principal,source_kind=credential(db,config,job['discord_user_id'],scopes,job['guild_id'])
                client=EQMClient(token);db.rollback()
                result=await asyncio.wait_for(execute(client,job['command'],options),timeout=120)
                if contains_personal(result) and not job['ephemeral']:raise BotError('Private data cannot be returned to this channel')
                content,attachment=render(job['command'],result)
                if job['command'] in ['planet','planets']:
                    from app.services.eqmbot_operations import planet_resource_text
                    text=planet_resource_text(job['command'],result).encode('utf-8')
                    if len(text)>2*1024*1024:raise BotError('Planet list exceeds 2 MiB. Request fewer planets.')
                    attachment=[('eqm-planet-resources.txt',text,'text/plain; charset=utf-8'),('eqm-result.json',attachment,'application/json')]
                if job['command'] in ['jump','route']:
                    from app.services.eqmbot_operations import jump_route_text, gate_route_text
                    text=(jump_route_text(result) if job['command']=='jump' else gate_route_text(result)).encode('utf-8')
                    if len(text)>2*1024*1024:raise BotError('Route text exceeds 2 MiB. Use fewer waypoints.')
                    filename='eqm-jump-route.txt' if job['command']=='jump' else 'eqm-gate-route.txt'
                    attachment=[(filename,text,'text/plain; charset=utf-8'),('eqm-result.json',attachment,'application/json')]
                if job['command'] in ['intel','dscan','local'] and (job['command'] != 'intel' or 'report' in result):
                    from app.services.integration_report_pdf import render as render_pdf, MAX_BYTES
                    pdf=await asyncio.to_thread(render_pdf,job['command'],result)
                    if len(pdf)>MAX_BYTES:raise BotError('Report exceeds 2 MiB. Narrow the input or report window.')
                    attachment=[('eqm-'+job['command']+'-report.pdf',pdf,'application/pdf'),('eqm-result.json',attachment,'application/json')]
            config=config_snapshot(db)
            guild=await current_context(db,config,job,discord)
            config=config_snapshot(db);active_job(db,job_id,lease)
            if config.application_id!=job['application_id'] or config.bot_token_encrypted!=bot_cipher:raise BotError('Discord application credentials changed; retry the command')
            if not job['ephemeral'] and (guild is None or not guild.allow_public_results):raise BotError('Public replies were disabled; retry privately')
            if principal:
                for scope in scopes:keys.checked(db,principal,scope)
                if source_kind=='personal':
                    link=db.get(EQMBotLink,job['discord_user_id'],populate_existing=True)
                    if not link or link.api_key_id!=principal.key_id:raise BotError('Account link changed; retry after relinking')
                elif config.public_api_key_id!=principal.key_id:raise BotError('Bot credential changed; retry the command')
                private_ownership(db,principal,job['command'],result)
            db.rollback()
            await discord.edit_response(job['application_id'],unseal(job['interaction_token_encrypted']),content,attachment)
            finish(db,job_id,lease,'completed')
        except Exception as error:
            db.rollback()
            # Keep the diagnostic record generic; private character/scan values
            # and credentials must never appear in the admin job list.
            try:
                config=config_snapshot(db);active_job(db,job_id,lease)
                if discord and config.application_id==job['application_id']:
                    detail=str(error) if isinstance(error,(BotError,HTTPException)) else 'The command could not complete. Retry later or ask the bot administrator to review its configuration.'
                    if isinstance(error,HTTPException):detail=str(error.detail)
                    await discord.edit_response(job['application_id'],unseal(job['interaction_token_encrypted']),detail[:1800])
            except Exception:pass
            finish(db,job_id,lease,'error','Command failed; private response contains the user-facing explanation')
        finally:
            if client:await client.close()
            if discord:await discord.close()


def finish(db,job_id,lease,status,error=None):
    db.rollback()
    db.execute(update(EQMBotJob).where(EQMBotJob.id==job_id,EQMBotJob.lease==lease).values(status=status,error=error,
        lease_until=0,options_encrypted='',interaction_token_encrypted=''))
    db.commit()


def run_command(job_id):
    with SessionLocal() as db:
        row=db.scalar(select(EQMBotJob).where(EQMBotJob.id==job_id).with_for_update().execution_options(populate_existing=True))
        if row is None or row.status not in ['queued','running'] or row.lease_until>time.time():return
        if utc(row.expires_at)<=now() or row.attempts>=3:
            row.status='expired';row.options_encrypted=row.interaction_token_encrypted='';db.commit();return
        lease=uuid.uuid4().hex;row.lease=lease;row.lease_until=time.time()+180;row.status='running';row.attempts+=1
        values={name:getattr(row,name) for name in ['id','guild_id','channel_id','discord_user_id','command','application_id','ephemeral','options_encrypted','interaction_token_encrypted']}
        db.commit()
    asyncio.run(perform(job_id,lease,values))


def tick():
    with SessionLocal() as db:
        expired=db.scalars(select(EQMBotJob).where(EQMBotJob.status.in_(['queued','running']),EQMBotJob.expires_at<=now())).all()
        for row in expired:row.status='expired';row.options_encrypted=row.interaction_token_encrypted=''
        db.execute(delete(EQMBotJob).where(EQMBotJob.created_at<now()-timedelta(days=1)))
        db.execute(delete(EQMBotPair).where(EQMBotPair.expires_at<now()-timedelta(days=1)))
        db.execute(delete(EQMBotDelivery).where(EQMBotDelivery.created_at<now()-timedelta(days=90)))
        config=db.get(EQMBotConfig,1)
        if config is None or not config.enabled:db.commit();return
        ids=db.scalars(select(EQMBotJob.id).where(EQMBotJob.status.in_(['queued','running']),EQMBotJob.expires_at>now(),EQMBotJob.lease_until<=time.time()).limit(20)).all()
        db.commit()
    for job_id in ids:enqueue_command(job_id)
    from app.services.eqmbot_watches import enqueue_due
    enqueue_due()


async def loop():
    while True:
        try:await asyncio.to_thread(tick)
        except asyncio.CancelledError:raise
        except Exception:logging.getLogger(__name__).warning('EQMBot dispatcher unavailable; retrying')
        await asyncio.sleep(15)


def start_worker():
    global _task
    if _task is None or _task.done():_task=asyncio.create_task(loop())


async def stop_worker():
    global _task
    if _task:
        _task.cancel()
        try:await _task
        except asyncio.CancelledError:pass
        _task=None
