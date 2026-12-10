"""Opt-in public watches with durable leases, cold-start baselines and deduplication."""
import asyncio
import hashlib
import math
import time
import uuid
from sqlalchemy import select,update
from app.db.session import SessionLocal
from app.models.eqmbot import EQMBotConfig,EQMBotGuild,EQMBotWatch,EQMBotDelivery
from app.services import integration_keys as keys
from app.services.eqmbot_security import now,unseal
from app.services.eqmbot_discord import Discord,DiscordError
from app.services.eqmbot_operations import EQMClient,BotError,clean
from app.services.eqmbot_worker import queue,config_snapshot,public_credential


def enqueue_due():
    with SessionLocal() as db:
        ids=db.scalars(select(EQMBotWatch.id).join(EQMBotGuild,EQMBotGuild.guild_id==EQMBotWatch.guild_id).where(
            EQMBotWatch.enabled.is_(True),EQMBotGuild.enabled.is_(True),EQMBotWatch.next_check_at<=time.time(),EQMBotWatch.lease_until<=time.time()).limit(10)).all()
        for watch_id in ids:
            lease=uuid.uuid4().hex
            claimed=db.execute(update(EQMBotWatch).where(EQMBotWatch.id==watch_id,EQMBotWatch.enabled.is_(True),EQMBotWatch.lease_until<=time.time(),EQMBotWatch.next_check_at<=time.time())
                .values(lease=lease,lease_until=time.time()+180,last_status='queued')).rowcount
            db.commit()
            if not claimed:continue
            try:queue().enqueue('app.services.eqmbot_watches.run_watch',watch_id,lease,job_id=f'eqmbot-watch-{watch_id}-{lease}',job_timeout=180,result_ttl=0,failure_ttl=3600)
            except Exception:
                db.execute(update(EQMBotWatch).where(EQMBotWatch.id==watch_id,EQMBotWatch.lease==lease).values(lease_until=0,next_check_at=time.time()+60,last_status='Queue unavailable; retrying'));db.commit()


def active(db,watch_id,lease,principal,scopes):
    db.rollback();config=config_snapshot(db);row=db.get(EQMBotWatch,watch_id,populate_existing=True)
    if row is None or not row.enabled or row.lease!=lease or row.lease_until<=time.time():raise BotError('Watch was paused, changed or superseded')
    guild=db.get(EQMBotGuild,row.guild_id,populate_existing=True)
    if guild is None or not guild.enabled:raise BotError('Discord server is paused')
    if principal:
        if config.public_api_key_id!=principal.key_id:raise BotError('Public credential changed')
        for scope in scopes:keys.checked(db,principal,scope)
    return config,row


async def deliver(db,discord,watch_id,lease,principal,scopes,event_id,content):
    _,watch=active(db,watch_id,lease,principal,scopes)
    delivery_id=hashlib.sha256(f'{watch_id}:{event_id}'.encode()).hexdigest()
    previous=db.get(EQMBotDelivery,delivery_id)
    if previous:
        if previous.state=='sent':return 'sent'
        if previous.state in ['pending','uncertain']:
            previous.state='uncertain';previous.error='Prior send outcome is uncertain; not automatically resent';db.commit();return 'uncertain'
    else:
        previous=EQMBotDelivery(id=delivery_id,watch_id=watch_id,state='pending',created_at=now());db.add(previous)
    channel=watch.channel_id
    previous.state='pending';db.commit()
    # Channel identity is checked against the configured server, never guessed.
    guild_id=watch.guild_id
    try:
        metadata=await discord.channel(channel)
        if metadata.get('guild_id')!=guild_id:raise BotError('Watch channel belongs to another Discord server')
        active(db,watch_id,lease,principal,scopes)
    except Exception:
        db.rollback();row=db.get(EQMBotDelivery,delivery_id,populate_existing=True)
        row.state='failed';row.error='Pre-send authorization or channel check failed; no message sent';db.commit()
        raise
    db.rollback()
    try:
        result=await discord.send_watch(channel,content,delivery_id[:24])
        row=db.get(EQMBotDelivery,delivery_id,populate_existing=True)
        row.state='sent';row.message_id=result.get('id');row.error=None;db.commit();return 'sent'
    except DiscordError as exc:
        db.rollback();row=db.get(EQMBotDelivery,delivery_id,populate_existing=True)
        row.state='uncertain' if exc.status>=500 else 'failed';row.error=f'Discord request failed ({exc.status})';db.commit()
        if row.state=='uncertain':return 'uncertain'
        raise


def market_event(options,cursor,value):
    previous=cursor.get('price')
    if not isinstance(previous,(int,float)) or previous<=0:return False
    direction=options['direction']
    if direction=='above':return previous<options['threshold']<=value
    if direction=='below':return previous>options['threshold']>=value
    return abs(value-previous)/previous*100>=options['change_percent']


async def perform(watch_id,lease):
    discord=client=None
    with SessionLocal() as db:
        try:
            config,watch=active(db,watch_id,lease,None,[])
            scopes=['market:read'] if watch.kind=='market' else ['intel:resolve','intel:read','intel:refresh']
            token,principal,_=public_credential(db,config,scopes)
            client=EQMClient(token);discord=Discord(unseal(config.bot_token_encrypted))
            options=dict(watch.options);cursor=dict(watch.cursor or {});label=watch.label;kind=watch.kind;guild_id=watch.guild_id
            db.rollback()
            if kind in {'character_kills','corporation_kills'}:
                target=cursor.get('target')
                if not target:
                    target_kind='character' if kind=='character_kills' else 'corporation'
                    target_name=options['character_name'] if kind=='character_kills' else options['corporation_name']
                    found=await client.request('POST','intel/resolve',{'name':target_name,'kind':target_kind})
                    if len(found['rows'])!=1:raise BotError(f'Exact {target_kind} could not be resolved; check the watch name')
                    target=found['rows'][0]
                target_kind='character' if kind=='character_kills' else 'corporation'
                refresh=await client.request('POST','intel/refresh',{'kind':target_kind,'eve_id':target['eve_id']})
                report=await client.request('GET','intel/report',params={'kind':target_kind,'eve_id':target['eve_id'],'days':7})
                records=report['report'].get('recent_killmails',[]);seen=set(cursor.get('seen',[]));uncertain=0;sent=0
                if not cursor.get('initialized') and not records and refresh.get('status') in ['error','running']:
                    raise BotError('Public source unavailable or still refreshing; initial baseline postponed')
                if not cursor.get('initialized'):seen={r['killmail_id'] for r in records}
                else:
                    fresh=[r for r in reversed(records) if r['killmail_id'] not in seen]
                    for r in fresh[:5]:
                        message=f'**EQMBot · {clean(label)}**\nNewly observed public combat record involving {clean(target["name"])}\n{clean(r.get("time"))} · {clean(r.get("hull_name"))}\nhttps://zkillboard.com/kill/{int(r["killmail_id"])}/\nPublic-source coverage may be incomplete.'
                        outcome=await deliver(db,discord,watch_id,lease,principal,scopes,'kill:'+str(r['killmail_id']),message)
                        seen.add(r['killmail_id']);sent+=outcome=='sent';uncertain+=outcome=='uncertain'
                cursor={'initialized':True,'target':target,'seen':sorted(seen,reverse=True)[:200]}
                status=f'Checked {target_kind} retained public records; {sent} delivered, {uncertain} uncertain. Recent-report limit is 25 records.'
            elif kind=='market':
                result=await client.request('POST','market/prices',{'text':options['name']+' 1','hubs':[options['hub']]})
                rows=result['result']['items'];prices=rows[0].get('hubs',{}).get(options['hub'],{}) if rows else {}
                value=prices.get(options['side'])
                if not isinstance(value,(int,float)) or not math.isfinite(value) or value<=0:raise BotError('Market quote unavailable; previous baseline retained')
                status='Baseline saved; no initial alert' if not cursor.get('initialized') else 'Checked quote; no configured trigger'
                if cursor.get('initialized') and market_event(options,cursor,value):
                    message=f'**EQMBot · {clean(label)}**\n{clean(options["name"])} · {clean(options["hub"])} {options["side"]}\nObserved quote: {cursor["price"]:,.2f} → {value:,.2f} ISK/unit\nCached public-market quote; availability and prices can change.'
                    outcome=await deliver(db,discord,watch_id,lease,principal,scopes,f'price:{cursor.get("poll",0)}:{value}',message)
                    status='Price alert '+outcome
                cursor={'initialized':True,'price':value,'poll':cursor.get('poll',0)+1}
            else:raise BotError('Unknown watch type')
            _,watch=active(db,watch_id,lease,principal,scopes)
            watch.cursor=cursor;watch.last_checked_at=now();watch.last_status=status;watch.next_check_at=time.time()+watch.interval_minutes*60;watch.lease_until=0;db.commit()
        except Exception as error:
            db.rollback();watch=db.get(EQMBotWatch,watch_id,populate_existing=True)
            if watch and watch.lease==lease:
                delay=getattr(error,'retry_after',60) if getattr(error,'status',0)==429 else max(300,watch.interval_minutes*60)
                watch.next_check_at=time.time()+max(60,delay);watch.last_checked_at=now();watch.last_status=str(error)[:400] if isinstance(error,(BotError,DiscordError)) else 'Watch could not complete; baseline retained'
                watch.lease_until=0;db.commit()
        finally:
            if client:await client.close()
            if discord:await discord.close()


def run_watch(watch_id,lease):asyncio.run(asyncio.wait_for(perform(watch_id,lease),timeout=160))
