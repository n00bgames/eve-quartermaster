"""Synthetic Discord signatures and mocked transports; never contacts Discord/ESI."""
import asyncio
from datetime import timedelta
import hashlib
import importlib.util
import json
from pathlib import Path
import time
import pytest
import httpx
from cryptography.fernet import Fernet
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding,PublicFormat
from fastapi import FastAPI,HTTPException
from sqlalchemy import select,func,inspect
from alembic.migration import MigrationContext
from alembic.operations import Operations
from tests.test_integration_keys import env,auth,create,bearer
from app.api import eqmbot as api,eqmbot_interactions as inbound,integration_personal as personal,integration_esi_public as public_esi
from app.core.config import get_settings
from app.models import User,EveCharacter,EsiToken,EveType,EveGroup,EveCategory,CharacterSkill,CharacterSkillQueueEntry,AuditEvent
from app.models.eqmbot import EQMBotConfig,EQMBotGuild,EQMBotLink,EQMBotPair,EQMBotJob,EQMBotWatch,EQMBotDelivery
from app.models.integration_key import IntegrationKey
from app.services import integration_keys as keys,eqmbot_accounts as accounts,eqmbot_worker as worker,eqmbot_watches as watches
from app.services.eqmbot_registry import COMMANDS,discord_command,parse_options,required_scopes
from app.services.eqmbot_operations import EQMClient,BotError,execute,render
from app.services.eqmbot_security import now,seal,unseal,PUBLIC_SCOPES
from app.services.eqmbot_discord import Discord,DiscordError,SecretURLFilter

APP='111111111111111111';GUILD='222222222222222222';CHANNEL='333333333333333333';ROLE='444444444444444444';USER='555555555555555555';OTHER='666666666666666666'


@pytest.fixture
def bot(env,monkeypatch):
    db,c,factory=env
    monkeypatch.setattr(get_settings(),'token_encryption_key',Fernet.generate_key().decode())
    for router in [api.router,inbound.router,personal.router,public_esi.router]:c.app.include_router(router)
    signer=Ed25519PrivateKey.generate()
    db.add(EQMBotConfig(id=1,enabled=True,application_id=APP,public_key=signer.public_key().public_bytes(Encoding.Raw,PublicFormat.Raw).hex(),bot_token_encrypted=seal('synthetic-discord-bot-token'),allow_personal_dms=True,updated_at=now()))
    db.add(EQMBotGuild(guild_id=GUILD,label='Synthetic Star Reach',enabled=True,allow_public_results=True,command_rules={name:dict(enabled=True,role_ids=[ROLE],channel_ids=[CHANNEL]) for name in COMMANDS}))
    db.commit()
    monkeypatch.setattr(worker,'SessionLocal',factory);monkeypatch.setattr(watches,'SessionLocal',factory)
    monkeypatch.setattr(worker,'enqueue_command',lambda job_id:True)
    return env,signer


def payload(command='price',options=None,*,identity='777777777777777777',guild=True,roles=None):
    result=dict(type=2,id=identity,application_id=APP,channel_id=CHANNEL,token='synthetic-interaction-token',data={'name':'eqm','options':[{'type':1,'name':command,'options':[{'name':k,'value':v} for k,v in (options if options is not None else {'item':'Tritanium'}).items()]}]})
    if guild:result.update(guild_id=GUILD,member={'user':{'id':USER},'roles':roles if roles is not None else [ROLE]})
    else:result['user']={'id':USER}
    return result


def signed(bot,data,timestamp=None,raw=None):
    (_,c,_),signer=bot;body=raw if raw is not None else json.dumps(data).encode();stamp=str(timestamp if timestamp is not None else int(time.time()))
    return c.post('/eqmbot/interactions',content=body,headers={'Content-Type':'application/json','X-Signature-Timestamp':stamp,'X-Signature-Ed25519':signer.sign(stamp.encode()+body).hex()})


def public_key(bot):
    env,_=bot;db,c,_=env
    response=c.post('/eqmbot/public-key',headers=auth(db));assert response.status_code==200,response.text
    row=db.get(EQMBotConfig,1);return row.public_api_key_id


def pair(bot,scopes=None,who=1,discord=USER):
    env,_=bot;db,c,_=env
    result=c.post('/eqmbot/me/pair',headers=auth(db,who),json={'scopes':scopes or ['skills:read','pi:read','pi:resources']})
    assert result.status_code==200,result.text
    return accounts.consume_pair(db,discord,result.json()['code'])


def pilots(db):
    scopes=' '.join(set(personal.SKILL_SYNC_SCOPES)|{personal.pi.PLANET_SCOPE})
    for i,owner in [(11,1),(12,2),(13,1)]:
        db.add(EveCharacter(id=i,character_id=90000000+i,name=f'Synthetic Pilot {i}',owner_user_id=owner,total_skill_points=1234567,unallocated_skill_points=100))
        db.add(EsiToken(user_id=owner,character_id=i,scopes=scopes,encrypted_refresh_token='never-used'))
    db.commit()


def test_signed_ping_and_invalid_or_stale_signatures(bot):
    (db,c,_),_=bot
    assert signed(bot,{'type':1,'application_id':APP}).json()=={'type':1}
    db.get(EQMBotConfig,1).enabled=False;db.commit()
    assert signed(bot,{'type':1}).status_code==200
    assert c.post('/eqmbot/interactions',content=b'{}').status_code==401
    assert signed(bot,{'type':1},timestamp=time.time()-301).status_code==401
    assert signed(bot,{'type':1,'application_id':OTHER}).status_code==401
    assert signed(bot,{},raw=b'x'*65537).status_code==413
    assert signed(bot,{},raw=b'not json').status_code==400


def test_commands_ack_without_network_encrypt_payload_and_deduplicate(bot):
    (db,c,_),_=bot
    response=signed(bot,payload());assert response.json()=={'type':5,'data':{'flags':64}}
    job=db.get(EQMBotJob,'777777777777777777');assert job.status=='queued'
    assert 'Tritanium' not in job.options_encrypted and 'synthetic-interaction-token' not in job.interaction_token_encrypted
    assert json.loads(unseal(job.options_encrypted))=={'item':'Tritanium'}
    assert signed(bot,payload()).json()==response.json()
    assert db.scalar(select(func.count()).select_from(EQMBotJob))==1
    settings=c.get('/eqmbot/config',headers=auth(db));assert 'synthetic-interaction-token' not in settings.text and 'Tritanium' not in settings.text


@pytest.mark.parametrize('change',['roles','channel','guild','command','dm','public_private','invalid','duplicate','unknown'])
def test_runtime_policy_denies_and_personal_commands_never_public(bot,change):
    (db,c,_),_=bot;p=payload()
    if change=='roles':p['member']['roles']=[]
    if change=='channel':p['channel_id']=OTHER
    if change=='guild':p['guild_id']=OTHER
    if change=='command':db.get(EQMBotGuild,GUILD).command_rules={};db.commit()
    if change=='dm':p=payload(guild=False)
    if change=='public_private':p=payload('skills',{'public':True})
    if change=='invalid':p['data']['options'][0]['options']=[{'name':'quantity','value':True}]
    if change=='duplicate':p['data']['options'][0]['options']*=2
    if change=='unknown':p['data']['options'][0]['name']='raw-url'
    response=signed(bot,p);assert response.status_code==200 and response.json()['type']==4
    assert response.json()['data']['flags']==64
    assert db.scalar(select(func.count()).select_from(EQMBotJob))==0


def test_public_reply_requires_explicit_opt_in_and_guild_consent(bot):
    (db,c,_),_=bot
    assert signed(bot,payload(options={'item':'Tritanium','public':True})).json()=={'type':5,'data':{}}
    db.get(EQMBotGuild,GUILD).allow_public_results=False;db.commit()
    assert signed(bot,payload(options={'item':'Tritanium','public':True},identity='777777777777777778')).json()['data']=={'flags':64}
    assert signed(bot,payload('skills',{},identity='777777777777777779')).json()['data']=={'flags':64}


def test_everyone_role_explicit_and_admission_limit(bot):
    (db,c,_),_=bot;g=db.get(EQMBotGuild,GUILD);g.command_rules={'price':dict(enabled=True,role_ids=[GUILD],channel_ids=[])};db.commit()
    for i in range(10):assert signed(bot,payload(identity=str(777777777777777770+i),roles=[])).json()['type']==5
    assert signed(bot,payload(identity='777777777777777799',roles=[])).json()['type']==4


def test_admin_configuration_encrypts_secrets_and_limits_shared_scopes(bot):
    (db,c,_),_=bot
    assert c.get('/eqmbot/config',headers=auth(db,3)).status_code==403
    response=c.put('/eqmbot/config',headers=auth(db),json={'application_id':APP,'public_key':db.get(EQMBotConfig,1).public_key,'bot_token':'replacement-test-token'})
    assert response.status_code==200 and response.json()['bot_token_set']
    assert 'replacement-test-token' not in response.text and db.get(EQMBotConfig,1).bot_token_encrypted!='replacement-test-token'
    private=create(bot[0],['skills:read'])
    r=c.put('/eqmbot/config',headers=auth(db),json={'public_api_key':private['token']});assert r.status_code==422
    assert db.get(EQMBotConfig,1).public_api_key_encrypted is None
    public_key(bot);config=c.get('/eqmbot/config',headers=auth(db)).json();assert config['public_credential']['prefix'] and config['public_api_key_set']
    row=db.get(IntegrationKey,db.get(EQMBotConfig,1).public_api_key_id);assert set(row.scopes)==PUBLIC_SCOPES and row.heavy_per_hour==60
    assert all('replacement-test-token' not in (a.body or '') for a in db.scalars(select(AuditEvent)))
    assert c.put('/eqmbot/guilds/'+GUILD,headers=auth(db),json={'guild_id':GUILD,'label':'bad','command_rules':{'raw-url':{'enabled':True}}}).status_code==422


def test_pairing_one_time_expiry_scope_and_unlink_revoke(bot):
    (db,c,_),_=bot
    response=c.post('/eqmbot/me/pair',headers=auth(db),json={'scopes':['skills:read']});assert response.status_code==200
    code=response.json()['code'];row=db.get(EQMBotPair,hashlib.sha256(code.encode()).hexdigest());assert row and row.code_hash!=code
    assert code not in c.get('/eqmbot/me',headers=auth(db)).text
    result=accounts.consume_pair(db,USER,code);assert result['scopes']==['skills:read']
    with pytest.raises(HTTPException):accounts.consume_pair(db,USER,code)
    link=db.get(EQMBotLink,USER);key_id=link.api_key_id;assert unseal(link.api_key_encrypted).startswith('eqm_')
    assert c.get('/eqmbot/me',headers=auth(db,2)).json()['link'] is None
    assert c.post('/eqmbot/me/pair',headers=auth(db),json={'scopes':['skills:read','skills:read']}).status_code==422
    assert c.delete('/eqmbot/me/link',headers=auth(db)).status_code==200
    assert db.get(EQMBotLink,USER) is None and db.get(IntegrationKey,key_id).revoked_at
    code=c.post('/eqmbot/me/pair',headers=auth(db),json={'scopes':['skills:read']}).json()['code']
    db.get(EQMBotPair,hashlib.sha256(code.encode()).hexdigest()).expires_at=now()-timedelta(seconds=1);db.commit()
    with pytest.raises(HTTPException):accounts.consume_pair(db,USER,code)


def test_pair_cannot_take_over_another_account_or_outlive_permission(bot):
    (db,c,_),_=bot;pair(bot,['skills:read'])
    code=accounts.pairing_code(db,db.get(User,2),['skills:read'])['code']
    with pytest.raises(HTTPException) as error:accounts.consume_pair(db,USER,code)
    assert error.value.status_code==409;db.rollback()
    code=accounts.pairing_code(db,db.get(User,1),['intel:refresh'])['code']
    db.get(User,1).role='member';db.commit()
    with pytest.raises(HTTPException):accounts.consume_pair(db,USER,code)
    db.rollback();assert db.get(EQMBotPair,hashlib.sha256(code.encode()).hexdigest()).used_at is None


def test_password_change_invalidates_outstanding_pairing_codes(bot):
    (db,c,_),_=bot
    code=accounts.pairing_code(db,db.get(User,1),['skills:read'])['code']
    db.get(User,1).auth_version+=1;db.commit()
    with pytest.raises(HTTPException) as error:accounts.consume_pair(db,USER,code)
    assert error.value.status_code==403 and db.get(EQMBotLink,USER) is None


@pytest.mark.parametrize('change',['other_owner','revoked','optout','token_owner','missing_scope','transfer'])
def test_personal_api_owner_and_current_esi_consent_cannot_be_bypassed_by_host(bot,change):
    env,_=bot;db,c,_=env;pilots(db);k=create(env,['skills:read','pi:read'])
    target=11;token=db.scalar(select(EsiToken).where(EsiToken.character_id==11))
    if change=='other_owner':target=12
    if change=='revoked':token.revoked_at=now()
    if change=='optout':db.get(EveCharacter,11).sync_opt_out=True
    if change=='token_owner':token.user_id=2
    if change=='missing_scope':token.scopes=''
    if change=='transfer':db.get(EveCharacter,11).owner_user_id=2
    db.commit()
    assert c.get(f'/integrations/v1/personal/skills/{target}',headers=bearer(k)).status_code==404
    assert c.get('/integrations/v1/personal/pi',params={'character_id':target},headers=bearer(k)).status_code==404
    assert c.get('/integrations/v1/personal/characters',headers=bearer(k)).json()['private']


def test_cached_personal_skills_pi_and_sde_driver_use_real_scoped_api(bot):
    env,_=bot;db,c,_=env;pilots(db)
    db.add(EveCategory(category_id=16,name='Skill'));db.add(EveGroup(group_id=256,category_id=16,name='Missiles'))
    db.add(EveType(type_id=3300,name='Synthetic Missile',group_id=256,volume=.01));db.flush()
    db.add(CharacterSkill(character_id=11,skill_type_id=3300,trained_skill_level=4,active_skill_level=4,skillpoints_in_skill=45255))
    db.add(CharacterSkillQueueEntry(character_id=11,skill_type_id=3300,queue_position=0,finished_level=5))
    db.commit();key=create(env,['skills:read','pi:read','sde:read'])
    app=FastAPI();app.mount('/api',c.app)
    async def run():
        client=EQMClient(key['token'],app)
        try:
            result=await execute(client,'skills',{'character':'Synthetic Pilot 11','view':'categories'})
            assert result['categories']==[{'name':'Missiles','skill_points':45255}]
            assert 'Synthetic Pilot 11' in render('skills',result)[0] and result['private']
            result=await execute(client,'pi',{'character':'Synthetic Pilot 11'});assert result['private']
            result=await execute(client,'sde',{'query':'Synthetic','kind':'skill'});assert result['rows'][0]['type_id']==3300
            with pytest.raises(BotError):await execute(client,'skills',{'character':'Synthetic Pilot 12'})
        finally:await client.close()
    asyncio.run(run())


def test_registry_strict_options_and_all_commands_have_handlers():
    assert len(discord_command()['options'])==len(COMMANDS)==16
    assert required_scopes('esi',{'kind':'type'})==['sde:read']
    assert 'intel:refresh' in required_scopes('intel',{'refresh':True})
    for name,c in COMMANDS.items():
        valid={p['name']:p.get('choices',[{'value':'Example'}])[0]['value'] if p['type']==3 else p.get('min_value',1) if p['type']==4 else True for p in c.options if p.get('required')}
        assert parse_options(name,[{'name':k,'value':v} for k,v in valid.items()])==valid
    for name,options in [('route',[{'name':'origin','value':'A'}]),('skills',[{'name':'public','value':True}]),('price',[{'name':'item','value':'X'},{'name':'quantity','value':True}])]:
        with pytest.raises(ValueError):parse_options(name,options)


@pytest.mark.parametrize('command,options,method,path',[
    ('price',{'item':'Tritanium'},'POST','market/prices'),('route',{'origin':'A','destination':'B'},'POST','navigation/route'),
    ('jump',{'origin':'A','destination':'B','calibration':4},'POST','navigation/jump/route'),
    ('gatecheck',{'origin':'A','destination':'B'},'POST','navigation/gatecheck'),('system',{'name':'A'},'GET','navigation/system-intel'),
    ('dscan',{'text':'Scan'},'POST','scans/dscan'),('local',{'text':'Pilot'},'POST','scans/local'),
    ('esi',{'kind':'character','id':90000001},'GET','esi/public/character/90000001'),
    ('planets',{'near':'A','resource':'Felsic Magma'},'GET','personal/pi/resources'),
])
def test_registered_operations_route_to_bounded_allowlist(command,options,method,path):
    calls=[]
    class Client:
        async def request(self,*args,**kwargs):calls.append((args,kwargs));return {}
    asyncio.run(execute(Client(),command,options));assert calls[0][0][:2]==(method,path)
    if command=='jump':assert calls[0][0][2]['jump_drive_calibration']==4


def test_fixed_discord_transport_mentions_nonce_and_sanitized_errors():
    requests=[]
    def handle(request):requests.append(request);return httpx.Response(200,json={'id':'987654321987654321'})
    async def run():
        discord=Discord('secret-test-token');await discord.client.aclose()
        discord.client=httpx.AsyncClient(base_url='https://discord.com/api/v10/',transport=httpx.MockTransport(handle))
        await discord.send_watch(CHANNEL,'@everyone test','stable-nonce')
        await discord.edit_response(APP,'interaction-test-token','private',b'{}');await discord.close()
    asyncio.run(run())
    assert str(requests[0].url)==f'https://discord.com/api/v10/channels/{CHANNEL}/messages'
    body=json.loads(requests[0].content);assert body['allowed_mentions']=={'parse':[]} and body['enforce_nonce']
    assert requests[0].headers['Authorization']=='Bot secret-test-token' and 'Authorization' not in requests[1].headers
    import logging
    assert not SecretURLFilter().filter(logging.LogRecord('httpx',20,'',0,'HTTP PATCH https://discord.com/api/v10/webhooks/1/secret',(),None))
    assert not SecretURLFilter().filter(logging.LogRecord('httpcore.http11',10,'',0,"send_request_headers.started request=<Request b'/api/v10/webhooks/1/secret'>",(),None))
    assert 'secret' not in str(DiscordError())


class FakeDiscord:
    outputs=[];role_ids=[ROLE];changed=None
    def __init__(self,token):pass
    async def close(self):pass
    async def member(self,g,u):return {'roles':self.role_ids}
    async def channel(self,c):return {'guild_id':GUILD}
    async def edit_response(self,app,token,content,attachment=None):self.outputs.append((content,attachment))


@pytest.mark.parametrize('change',['none','role','revoke','unlink','optout','pause','app','bot_token'])
def test_worker_rechecks_authorization_before_disclosing_personal_results(bot,monkeypatch,change):
    (db,c,factory),_=bot;pilots(db);pair(bot,['skills:read'])
    FakeDiscord.outputs=[];FakeDiscord.role_ids=[ROLE];monkeypatch.setattr(worker,'Discord',FakeDiscord)
    class Client:
        def __init__(self,token):pass
        async def close(self):pass
    async def operation(client,command,options):
        with factory() as other:
            if change=='role':FakeDiscord.role_ids=[]
            if change=='revoke':other.get(IntegrationKey,other.get(EQMBotLink,USER).api_key_id).revoked_at=now()
            if change=='unlink':accounts.unlink(other,1)
            if change=='optout':other.get(EveCharacter,11).sync_opt_out=True
            if change=='pause':other.get(EQMBotConfig,1).enabled=False
            if change=='app':other.get(EQMBotConfig,1).application_id=OTHER
            if change=='bot_token':other.get(EQMBotConfig,1).bot_token_encrypted=seal('rotated-test-token')
            other.commit()
        return {'private':True,'character':{'id':11,'name':'Private Pilot'},'total_skill_points':987654321,'queue':[]}
    monkeypatch.setattr(worker,'EQMClient',Client);monkeypatch.setattr(worker,'execute',operation)
    response=signed(bot,payload('skills',{}));assert response.json()['type']==5
    worker.run_command('777777777777777777');db.expire_all();job=db.get(EQMBotJob,'777777777777777777')
    assert job.status==('completed' if change=='none' else 'error')
    assert job.options_encrypted==job.interaction_token_encrypted==''
    shown=str(FakeDiscord.outputs)
    if change=='none':assert '987,654,321' in shown
    else:assert 'Private Pilot' not in shown and '987654321' not in shown and '987,654,321' not in shown


def test_job_expiry_and_lease_prevent_repeat_execution(bot,monkeypatch):
    (db,c,_),_=bot;signed(bot,payload());job=db.get(EQMBotJob,'777777777777777777')
    job.expires_at=now()-timedelta(seconds=1);db.commit();worker.run_command(job.id);db.refresh(job)
    assert job.status=='expired' and job.options_encrypted==''
    job.status='running';job.lease_until=time.time()+60;db.commit()
    monkeypatch.setattr(worker,'perform',lambda *args:pytest.fail('Active lease must not execute again'))
    worker.run_command(job.id)


def watch_row(bot,kind='market'):
    (db,c,_),_=bot;public_key(bot)
    row=EQMBotWatch(guild_id=GUILD,channel_id=CHANNEL,label='Synthetic watch',kind=kind,enabled=True,interval_minutes=60,lease='lease',lease_until=time.time()+180,next_check_at=0,
        options={'name':'Tritanium','hub':'jita','side':'sell','direction':'above','threshold':100,'change_percent':5} if kind=='market' else {'corporation_name':'Synthetic Corp'},cursor={})
    db.add(row);db.commit();return row.id


def test_watch_crud_and_defaults_are_disabled(bot):
    (db,c,_),_=bot;db.add(EveType(type_id=34,name='Tritanium'));db.commit()
    body=dict(guild_id=GUILD,channel_id=CHANNEL,label='Minerals',kind='market',type_id=34)
    assert c.post('/eqmbot/watches',headers=auth(db,3),json=body).status_code==403
    r=c.post('/eqmbot/watches',headers=auth(db),json=body);assert r.status_code==200,r.text
    assert not r.json()['enabled'] and r.json()['options']['name']=='Tritanium'
    assert c.put('/eqmbot/watches/'+str(r.json()['id']),headers=auth(db),json={**body,'enabled':True,'direction':'above'}).status_code==422
    assert c.delete('/eqmbot/watches/'+str(r.json()['id']),headers=auth(db)).status_code==200


def test_multiple_corporation_watches_remain_independent_when_edited_or_deleted(bot):
    (db,c,_),_=bot
    watches=[]
    for name in ['Synthetic Corp One','Synthetic Corp Two','Synthetic Corp Three']:
        response=c.post('/eqmbot/watches',headers=auth(db),json={'guild_id':GUILD,'channel_id':CHANNEL,'label':name+' feed','kind':'corporation_kills','corporation_name':name,'interval_minutes':15})
        assert response.status_code==200,response.text
        watches.append(response.json())
    assert len({w['id'] for w in watches})==3
    assert len(c.get('/eqmbot/watches',headers=auth(db)).json()['watches'])==3
    updated=c.put('/eqmbot/watches/'+str(watches[0]['id']),headers=auth(db),json={'guild_id':GUILD,'channel_id':OTHER,'label':'Revised feed','kind':'corporation_kills','corporation_name':'Synthetic Corp One','interval_minutes':30})
    assert updated.status_code==200 and updated.json()['channel_id']==OTHER
    c.delete('/eqmbot/watches/'+str(watches[1]['id']),headers=auth(db))
    saved=c.get('/eqmbot/watches',headers=auth(db)).json()['watches']
    assert {w['id'] for w in saved}=={watches[0]['id'],watches[2]['id']}
    third=next(w for w in saved if w['id']==watches[2]['id'])
    assert third['options']['corporation_name']=='Synthetic Corp Three' and third['channel_id']==CHANNEL and third['interval_minutes']==15


def test_character_killboard_watches_are_independent_and_allow_five_minute_interval(bot):
    (db,c,_),_=bot
    rows=[]
    for name in ['Odd Pilot One','Odd Pilot Two']:
        response=c.post('/eqmbot/watches',headers=auth(db),json={'guild_id':GUILD,'channel_id':CHANNEL,'label':name+' feed','kind':'character_kills','character_name':name,'interval_minutes':5})
        assert response.status_code==200,response.text
        rows.append(response.json())
    assert {r['options']['character_name'] for r in rows}=={'Odd Pilot One','Odd Pilot Two'}
    assert all(r['interval_minutes']==5 for r in rows)
    updated=c.put('/eqmbot/watches/'+str(rows[0]['id']),headers=auth(db),json={'guild_id':GUILD,'channel_id':OTHER,'label':'Revised pilot feed','kind':'character_kills','character_name':'Odd Pilot One','interval_minutes':5})
    assert updated.status_code==200 and updated.json()['options']['character_name']=='Odd Pilot One'
    saved=c.get('/eqmbot/watches',headers=auth(db)).json()['watches']
    assert next(r for r in saved if r['id']==rows[1]['id'])['options']['character_name']=='Odd Pilot Two'


@pytest.mark.parametrize('interval',[3,4,15.5,1441])
def test_invalid_watch_intervals_do_not_create_or_overwrite_watches(bot,interval):
    (db,c,_),_=bot
    body={'guild_id':GUILD,'channel_id':CHANNEL,'label':'Valid feed','kind':'corporation_kills','corporation_name':'Synthetic Corp','interval_minutes':60}
    response=c.post('/eqmbot/watches',headers=auth(db),json=body);assert response.status_code==200
    watch_id=response.json()['id']
    assert c.post('/eqmbot/watches',headers=auth(db),json={**body,'interval_minutes':interval}).status_code==422
    assert c.put('/eqmbot/watches/'+str(watch_id),headers=auth(db),json={**body,'interval_minutes':interval}).status_code==422
    saved=c.get('/eqmbot/watches',headers=auth(db)).json()['watches']
    assert len(saved)==1 and saved[0]['id']==watch_id and saved[0]['interval_minutes']==60


@pytest.mark.parametrize('outcome',['sent','uncertain','wrong_guild','disabled','lookup_failed'])
def test_delivery_deduplicates_and_rechecks_destination_before_send(bot,outcome):
    (db,c,_),_=bot;watch_id=watch_row(bot);config=db.get(EQMBotConfig,1);_,principal,_=worker.public_credential(db,config,['market:read'])
    class Transport:
        sent=0
        async def channel(self,channel):
            if outcome=='lookup_failed':raise DiscordError(403)
            if outcome=='disabled':
                db.get(EQMBotWatch,watch_id).enabled=False;db.commit()
            return {'guild_id':OTHER if outcome=='wrong_guild' else GUILD}
        async def send_watch(self,*args):
            self.sent+=1
            if outcome=='uncertain':raise DiscordError(502)
            return {'id':'987654321987654321'}
    transport=Transport()
    async def run():return await watches.deliver(db,transport,watch_id,'lease',principal,['market:read'],'event-1','Watch test')
    if outcome in ['wrong_guild','disabled','lookup_failed']:
        with pytest.raises((BotError,DiscordError)):asyncio.run(run())
        assert transport.sent==0 and db.scalar(select(EQMBotDelivery)).state=='failed'
    else:
        assert asyncio.run(run())==outcome
        assert asyncio.run(run())==outcome and transport.sent==1


def test_market_watch_baselines_then_crosses_only_once_and_backoff(bot,monkeypatch):
    (db,c,_),_=bot;watch_id=watch_row(bot);values=[90,110,120];FakeDiscord.outputs=[]
    class Transport(FakeDiscord):
        async def send_watch(self,*args):self.outputs.append(args);return {'id':'987654321987654321'}
    class Client:
        def __init__(self,token):pass
        async def close(self):pass
        async def request(self,*args,**kwargs):return {'result':{'items':[{'hubs':{'jita':{'sell':values.pop(0)}}}]}}
    monkeypatch.setattr(watches,'Discord',Transport);monkeypatch.setattr(watches,'EQMClient',Client)
    for expected in [0,1,1]:
        db.get(EQMBotWatch,watch_id).lease_until=time.time()+180;db.commit();asyncio.run(watches.perform(watch_id,'lease'));db.expire_all()
        assert len(FakeDiscord.outputs)==expected
    assert db.get(EQMBotWatch,watch_id).cursor['price']==120
    async def unavailable(*args,**kwargs):raise BotError('Unavailable',502)
    monkeypatch.setattr(Client,'request',unavailable);row=db.get(EQMBotWatch,watch_id);row.lease_until=time.time()+180;db.commit()
    asyncio.run(watches.perform(watch_id,'lease'));db.refresh(row)
    assert row.cursor['price']==120 and row.next_check_at>time.time()+3500


def test_corporation_watch_cold_start_and_new_records_only(bot,monkeypatch):
    (db,c,_),_=bot;watch_id=watch_row(bot,'corporation_kills');records=[dict(killmail_id=1,time='2026-12-09T00:00:00Z',hull_name='Rifter')];FakeDiscord.outputs=[]
    class Transport(FakeDiscord):
        async def send_watch(self,*args):self.outputs.append(args);return {'id':'987654321987654321'}
    class Client:
        def __init__(self,token):pass
        async def close(self):pass
        async def request(self,method,path,*args,**kwargs):
            if path=='intel/resolve':return {'rows':[{'kind':'corporation','eve_id':98000001,'name':'Synthetic Corp'}]}
            if path=='intel/refresh':return {'status':'completed'}
            return {'report':{'recent_killmails':records}}
    monkeypatch.setattr(watches,'Discord',Transport);monkeypatch.setattr(watches,'EQMClient',Client)
    asyncio.run(watches.perform(watch_id,'lease'));assert not FakeDiscord.outputs
    records.insert(0,dict(killmail_id=2,time='2026-12-09T01:00:00Z',hull_name='Rifter'))
    for _ in range(2):
        db.expire_all();db.get(EQMBotWatch,watch_id).lease_until=time.time()+180;db.commit();asyncio.run(watches.perform(watch_id,'lease'))
    assert len(FakeDiscord.outputs)==1 and '/kill/2/' in FakeDiscord.outputs[0][1]


def test_character_watch_cold_start_and_new_records_only(bot,monkeypatch):
    (db,c,_),_=bot;watch_id=watch_row(bot,'character_kills');row=db.get(EQMBotWatch,watch_id);row.options={'character_name':'Odd Pilot'};db.commit();records=[dict(killmail_id=11,time='2026-12-09T00:00:00Z',hull_name='Jackdaw')];FakeDiscord.outputs=[]
    class Transport(FakeDiscord):
        async def send_watch(self,*args):self.outputs.append(args);return {'id':'987654321987654321'}
    class Client:
        def __init__(self,token):pass
        async def close(self):pass
        async def request(self,method,path,*args,**kwargs):
            if path=='intel/resolve':return {'rows':[{'kind':'character','eve_id':99000001,'name':'Odd Pilot'}]}
            if path=='intel/refresh':return {'status':'completed'}
            return {'report':{'recent_killmails':records}}
    monkeypatch.setattr(watches,'Discord',Transport);monkeypatch.setattr(watches,'EQMClient',Client)
    asyncio.run(watches.perform(watch_id,'lease'));assert not FakeDiscord.outputs
    records.insert(0,dict(killmail_id=12,time='2026-12-09T01:00:00Z',hull_name='Jackdaw'))
    db.expire_all();db.get(EQMBotWatch,watch_id).lease_until=time.time()+180;db.commit();asyncio.run(watches.perform(watch_id,'lease'))
    assert len(FakeDiscord.outputs)==1 and '/kill/12/' in FakeDiscord.outputs[0][1] and 'Odd Pilot' in FakeDiscord.outputs[0][1]


def test_bot_migration_roundtrip_preserves_integration_key(bot):
    (db,c,_),_=bot;created=create(bot[0]);engine=db.get_bind();db.rollback()
    with engine.begin() as connection:
        module_path=Path(__file__).resolve().parents[1]/'alembic/versions/0118_eqmbot.py'
        spec=importlib.util.spec_from_file_location('bot_migration',module_path);module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
        module.op=Operations(MigrationContext.configure(connection));module.downgrade();module.upgrade()
        assert 'eqmbot_jobs' in inspect(connection).get_table_names()
    db.expire_all();assert db.get(IntegrationKey,created['key']['id'])


def test_pi_resource_api_retains_owner_precedence_and_reports_selected_resource(bot):
    env,_=bot;db,c,_=env
    from app.models.system_objects import EveSystemObject
    from app.models.pi_resources import PiResourceProvider,PiResourceSurvey
    from app.models import EveSystem,EveStargate
    db.add(EveSystem(system_id=30000002,name='Demo Neighbor',security_status=.4))
    db.add_all([EveStargate(stargate_id=1,system_id=30000001,destination_system_id=30000002),EveStargate(stargate_id=2,system_id=30000002,destination_system_id=30000001)])
    db.add(EveSystemObject(object_id=40000001,system_id=30000001,kind='planet',name='Demo System I',type_id=2015))
    db.add(PiResourceProvider(planet_id=40000001,densities={'felsic_magma':30},measured={'felsic_magma':{'index':125,'samples':4}},fetched_at=time.time()))
    for owner,value in [(1,60),(2,99)]:db.add(PiResourceSurvey(planet_id=40000001,owner_user_id=owner,scope='personal',densities={'felsic_magma':value},observed_on=now().date()))
    db.commit();key=create(env,['pi:resources'])
    r=c.get('/integrations/v1/personal/pi/resources',headers=bearer(key),params={'center':'Demo System','resource':'felsic_magma'})
    assert r.status_code==200,r.text
    result=r.json();assert result['planets'][0]['cells']['felsic_magma']['density']['value']==60 and result['private']
    text,_=render('planets',result);assert '60%' in text and '125' in text and '99%' not in text
    assert 'capabilities' not in result and 'revisions' not in result
    text,attachment=render('planet',result);assert 'Felsic Magma' in text and 'samples' in attachment.decode()


def test_public_esi_allowlist_cache_failure_and_key_recheck(bot,monkeypatch):
    env,_=bot;db,c,_=env;key=create(env,['sde:read']);calls=[]
    class Source:
        def __init__(self):self.esi=self
        async def close(self):pass
        async def get(self,path):calls.append(path);return {'name':'Synthetic Type'}
    monkeypatch.setattr(public_esi,'PublicSource',Source)
    for cached in [False,True]:
        r=c.get('/integrations/v1/esi/public/type/34',headers=bearer(key));assert r.status_code==200 and r.json()['cached']==cached
    assert len(calls)==1
    assert c.get('/integrations/v1/esi/public/wallet/34',headers=bearer(key)).status_code==422
    async def broken(self,path):raise RuntimeError('Sensitive source diagnostics')
    monkeypatch.setattr(Source,'get',broken)
    r=c.get('/integrations/v1/esi/public/type/35',headers=bearer(key));assert r.status_code==502 and 'Sensitive' not in r.text


def test_render_bounds_mentions_and_large_attachment():
    content,attachment=render('local',{'pilots':[{'name':'@everyone **spoiler**','corporation_name':'Demo'}],'character_count':1,'input_count':1})
    assert '@everyone' not in content and len(content)<=1850
    content,attachment=render('esi',{'result':{'name':'Demo','data':'x'*(2*1024*1024)}})
    assert len(attachment)<2*1024*1024 and 'too large' in content
