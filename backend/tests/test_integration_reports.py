"""Actual scoped endpoints, canonical combat facts and readable report exports."""
import asyncio
from datetime import timedelta
from io import BytesIO
import json
import time
import pytest
from pypdf import PdfReader
from sqlalchemy import func, select
from tests.test_integration_keys import env, create, bearer
from tests.test_eqmbot import bot, public_key, signed, payload, FakeDiscord, USER
from app.api import integrations as api, integration_tools as tools
from app.models import EveType, EveGroup, EveCategory
from app.models.integration_key import IntegrationKey
from app.models.intel import IntelSourceCache
from app.models.local_scan import LocalScanReport
from app.models.eqmbot import EQMBotJob
from app.services import integration_keys as keys, integration_profiles as profiles, eqmbot_worker as worker
from app.services.eqmbot_operations import execute, render
from app.services.eqmbot_discord import Discord
from app.services.integration_report_pdf import render as pdf

CORP=98000001


class Source:
    pages=[]
    profiles=[]
    async def close(self):pass
    async def profile(self,kind,eid):
        self.profiles.append((kind,eid))
        return {'name':'Synthetic Research Cooperative','ticker':'SYN','member_count':42,'private_note':'MUST NOT EXPORT'}
    async def zget(self,path):
        self.pages.append(path)
        if not path.endswith('/page/1'):return []
        return [{'killmail_id':i,'zkb':{'hash':'fake-hash','totalValue':12000000}} for i in (101,102,103)]
    async def killmail(self,kid,hash):
        return {'killmail_id':kid,'killmail_time':(keys.now()-timedelta(days=104-kid,hours=2)).isoformat(),
            'solar_system_id':30000001,'victim':{'character_id':90000003,'corporation_id':98000003,'ship_type_id':100},
            'attackers':[{'character_id':90000001,'corporation_id':CORP,'ship_type_id':100,'weapon_type_id':200},
                {'character_id':90000002,'corporation_id':98000002,'alliance_id':99000002,'ship_type_id':100},
                {'character_id':90000004,'corporation_id':98000002,'alliance_id':99000002,'ship_type_id':100}]}
    async def names(self,ids):return [{'id':eid,'name':{90000001:'Synthetic Hunter',90000002:'Synthetic Wingmate',98000002:'Synthetic Allies',99000002:'Synthetic Alliance'}.get(eid,f'Synthetic {eid}'),
        'category':'character' if eid<98000000 else 'corporation' if eid<99000000 else 'alliance'} for eid in ids]
    async def type_info(self,tid):return {'id':tid,'name':'Synthetic Cruiser' if tid==100 else 'Synthetic Weapon','group_id':26 if tid==100 else 72}


@pytest.fixture
def fresh(env,monkeypatch):
    db,c,_=env; Source.pages=[];Source.profiles=[]
    db.add(IntelSourceCache(key=f'intel-report-target:corporation:{CORP}',payload={'name':'Synthetic Research Cooperative'},expires_at=keys.now()+timedelta(days=1)))
    ships=EveCategory(category_id=6,name='Ship');cruiser=EveGroup(group_id=26,name='Cruiser',category=ships)
    recon=EveGroup(group_id=833,name='Combat Recon Ship',category=ships)
    db.add_all([ships,cruiser,recon,EveType(type_id=100,name='Synthetic Cruiser',group=cruiser,mass=12000000),
        EveType(type_id=200,name='Synthetic Smartbomb',group_id=72),EveType(type_id=11950,name='Curse',group=recon,mass=11000000)])
    db.commit()
    monkeypatch.setattr(api,'PublicSource',Source);monkeypatch.setattr(profiles,'PublicSource',Source)
    return env


def request(env,key,**params):
    return env[1].get('/integrations/v1/intel/report',headers=bearer(key),params={'kind':'corporation','eve_id':CORP,**params})


def test_new_target_auto_refreshes_and_reuses_shared_cache(fresh):
    db,_,_=fresh;k=create(fresh,['intel:read','intel:refresh'])
    first=request(fresh,k);assert first.status_code==200,first.text
    data=first.json();report=data['report']
    assert data['refresh_policy']['attempted'] and data['evidence_status']=='observed'
    assert report['summary']['kills']==3 and report['summary']['combat_pilots']==1
    assert data['profile']['data']['member_count']==42 and 'private_note' not in first.text
    corp=next(r for r in report['associates'] if r['kind']=='corporation')
    assert corp['kills']==3 and corp['distinct_days']==3 and corp['evidence'] and corp['name']=='Synthetic Allies'
    assert report['activity_hours']['sample_size']==3 and sum(r['killmails'] for r in report['utc_hours'])==3
    assert report['combat_analysis']['smartbomb']['confirmed_kills']==3
    again=request(fresh,k).json();assert not again['refresh_policy']['attempted']
    assert len(Source.pages)==2 and len(Source.profiles)==1 and db.get(IntegrationKey,k['key']['id']).refresh_count==1
    other=create(fresh,['intel:read','intel:refresh'],who=2)
    assert not request(fresh,other).json()['refresh_policy']['attempted']
    assert len(Source.pages)==2 and len(Source.profiles)==1 and db.get(IntegrationKey,other['key']['id']).refresh_count==0
    cache=db.get(IntelSourceCache,api.refresh.key('corporation',CORP));cache.expires_at=keys.now()-timedelta(seconds=1);db.commit()
    assert request(fresh,k).json()['refresh_policy']['attempted'] and len(Source.pages)==4


def test_read_only_and_cached_only_preserve_unknown_and_never_pull_combat(fresh):
    k=create(fresh,['intel:read'])
    data=request(fresh,k).json();assert data['evidence_status']=='uncollected' and data['profile']['data']['member_count']==42
    text,_=render('intel',data);assert 'not been collected' in text and 'Observed kills: 0' not in text
    assert request(fresh,k,refresh_mode='always').status_code==403 and Source.pages==[]
    rich=create(fresh,['intel:read','intel:refresh'])
    assert request(fresh,rich,refresh_mode='never').json()['evidence_status']=='uncollected' and Source.pages==[]


def test_auto_refresh_honors_heavy_budget_without_losing_report(fresh):
    db,_,_=fresh;k=create(fresh,['intel:read','intel:refresh'],heavy_per_hour=1)
    row=db.get(IntegrationKey,k['key']['id']);row.refresh_window=int(time.time()//3600);row.refresh_count=1;db.commit()
    r=request(fresh,k);assert r.status_code==200
    assert r.json()['refresh_policy']['blocked_status']==429 and r.json()['evidence_status']=='uncollected' and Source.pages==[]


@pytest.mark.parametrize('failure',['source','partial','empty'])
def test_failed_partial_and_empty_sources_are_distinct(fresh,monkeypatch,failure):
    k=create(fresh,['intel:read','intel:refresh']);original=Source.zget
    async def read(self,path):
        if failure=='source' or (failure=='partial' and path.endswith('/page/2')):raise RuntimeError('sensitive diagnostic')
        return [] if failure=='empty' else await original(self,path)
    monkeypatch.setattr(Source,'zget',read)
    r=request(fresh,k);assert r.status_code==200 and 'sensitive diagnostic' not in r.text
    assert r.json()['evidence_status']=={'source':'refresh_error','partial':'partial','empty':'no_observations'}[failure]
    if failure=='partial':assert r.json()['report']['summary']['kills']==3


def test_profile_failure_retains_previous_members_as_stale_not_zero(fresh,monkeypatch):
    db,_,_=fresh;k=create(fresh,['intel:read']);assert request(fresh,k).json()['profile']['data']['member_count']==42
    cache=db.get(IntelSourceCache,f'integration-report-profile:corporation:{CORP}');cache.expires_at=keys.now()-timedelta(seconds=1);db.commit()
    async def broken(*args):raise RuntimeError('private diagnostic')
    monkeypatch.setattr(Source,'profile',broken)
    r=request(fresh,k);assert r.json()['profile']['stale'] and r.json()['profile']['data']['member_count']==42 and 'private diagnostic' not in r.text


def test_missing_profile_never_invents_zero_members(fresh,monkeypatch):
    k=create(fresh,['intel:read'])
    async def broken(*args):raise RuntimeError('private diagnostic')
    monkeypatch.setattr(Source,'profile',broken)
    data=request(fresh,k).json();assert not data['profile']['available'] and 'data' not in data['profile']
    text,_=render('intel',data);assert 'members (public ESI): unknown' in text


def test_revocation_during_profile_prevents_output_and_cache(fresh,monkeypatch):
    db,_,_=fresh;k=create(fresh,['intel:read'])
    async def revoked(*args):
        db.get(IntegrationKey,k['key']['id']).revoked_at=keys.now();db.commit()
        return {'name':'Synthetic','member_count':42}
    monkeypatch.setattr(Source,'profile',revoked)
    assert request(fresh,k).status_code==401
    assert db.get(IntelSourceCache,f'integration-report-profile:corporation:{CORP}') is None


def pdf_text(raw):
    reader=PdfReader(BytesIO(raw));assert reader.pages
    return '\n'.join(p.extract_text() for p in reader.pages)


def test_intel_pdf_api_contains_readable_evidence_not_staff_data(fresh,monkeypatch):
    k=create(fresh,['intel:read','intel:refresh']);r=request(fresh,k,format='pdf')
    assert r.status_code==200 and r.content.startswith(b'%PDF') and r.headers['content-type']=='application/pdf'
    assert r.headers['cache-control']=='private, no-store' and 'attachment;' in r.headers['content-disposition']
    text=pdf_text(r.content)
    for value in ('Public Intel Report','Synthetic Research Cooperative','Synthetic Allies','Activity hours','Observed associates','42'):assert value in text
    assert 'MUST NOT EXPORT' not in text and len(r.content)<2*1024*1024


def test_intel_discord_format_returns_summary_and_authorized_pdf_url_without_raw_report(fresh):
    k=create(fresh,['intel:read','intel:refresh'])
    response=request(fresh,k,format='discord')
    assert response.status_code==200,response.text
    data=response.json()
    assert data['schema_version']=='eqm.integration-intel-discord.v1'
    assert data['format']=='discord'
    assert 'EQM PUBLIC INTEL - Synthetic Research Cooperative' in data['message']
    assert 'Observed kills: 3' in data['message']
    assert 'Synthetic Allies' in data['message']
    assert 'report' not in data and 'killmail_id' not in data['message']
    assert data['pdf']['filename']=='eqm-intel-report.pdf'
    assert data['pdf']['requires_authorization'] is True
    assert 'format=pdf' in data['pdf']['url'] and 'refresh_mode=never' in data['pdf']['url']


def local_fixture(names,source):
    async def run():return {'input_count':len(names),'character_count':len(names),'pilots':[{'name':name,'character_id':90000001+i,'corporation_id':CORP,
        'corporation_name':'Synthetic Research Cooperative','alliance_id':None,'alliance_name':None,'affiliation_available':True} for i,name in enumerate(names)],
        'unresolved':[],'warnings':[],'source':'Public ESI affiliations; synthetic transport.'}
    return run()


@pytest.mark.parametrize('kind',['local','dscan'])
def test_scan_pdf_endpoints_reuse_layouts_without_saved_reports_or_extra_scopes(fresh,monkeypatch,kind):
    db,c,_=fresh;k=create(fresh,['scans:'+kind])
    class ScanSource:
        async def close(self):pass
    monkeypatch.setattr(tools.local_scan,'ScanSource',ScanSource);monkeypatch.setattr(tools.local_scan,'enrich',local_fixture)
    body={'text':'Synthetic Pilot'} if kind=='local' else {'text':'Synthetic ship\tSynthetic Cruiser\t100 km','manual_recons':{'Curse':2}}
    r=c.post('/integrations/v1/scans/'+kind+'?format=pdf',headers=bearer(k),json=body)
    assert r.status_code==200,r.text[:300]
    text=pdf_text(r.content);assert ('Synthetic Pilot' if kind=='local' else 'Synthetic Cruiser') in text and 'Scoped API' in text
    assert db.scalar(select(func.count()).select_from(LocalScanReport))==0
    assert c.post('/integrations/v1/scans/'+('dscan' if kind=='local' else 'local')+'?format=pdf',headers=bearer(k),json=body).status_code==403


def test_discord_transports_pdf_and_json_with_mentions_disabled():
    transport=Discord('synthetic');seen={}
    async def send(method,path,payload=None,files=None):seen.update(payload=payload,files=files)
    transport.request=send
    async def run():
        try:await transport.edit_response('111111111111111111','private-token','Report',[('eqm-intel-report.pdf',b'%PDF','application/pdf'),('eqm-result.json',b'{}','application/json')])
        finally:await transport.close()
    asyncio.run(run())
    assert len(seen['files'])==2 and seen['payload']['allowed_mentions']=={'parse':[]}
    assert seen['payload']['attachments'][0]['filename']=='eqm-intel-report.pdf'


def test_pdf_long_names_and_maximum_local_pilots_paginate_safely(fresh):
    k=create(fresh,['intel:read']);data=request(fresh,k,refresh_mode='never').json()
    data['report']['target']['name']='Synthetic <b>long & untrusted name</b> '*6
    raw=pdf('intel',data);assert 'long & untrusted name' in pdf_text(raw)
    local=asyncio.run(local_fixture([f'Synthetic Pilot {i:03}' for i in range(250)],None))
    raw=pdf('local',local);assert 'Synthetic Pilot 249' in pdf_text(raw) and len(raw)<2*1024*1024


def test_bot_auto_refresh_option_uses_single_report_request():
    calls=[]
    class Client:
        async def request(self,method,path,body=None,params=None):
            calls.append((path,params));return {'rows':[{'kind':'corporation','eve_id':CORP}]} if path=='intel/resolve' else {}
    for options,mode in [({},'auto'),({'refresh':False},'never'),({'refresh':True},'always')]:
        asyncio.run(execute(Client(),'intel',{'name':'Synthetic',**options}));assert calls[-1][1]['refresh_mode']==mode
    assert all(path!='intel/refresh' for path,_ in calls)


@pytest.mark.parametrize('revoked',[False,True])
def test_worker_attaches_pdf_and_rechecks_after_render(bot,monkeypatch,revoked):
    (db,c,factory),_=bot;key_id=public_key(bot);FakeDiscord.outputs=[]
    monkeypatch.setattr(worker,'Discord',FakeDiscord)
    class Client:
        def __init__(self,token):pass
        async def close(self):pass
    async def operation(*args):return {'result':{'secret_marker':'synthetic scan'}}
    from app.services import integration_report_pdf
    def rendered(*args):
        if revoked:
            with factory() as other:other.get(IntegrationKey,key_id).revoked_at=keys.now();other.commit()
        return b'%PDF synthetic attachment'
    monkeypatch.setattr(worker,'EQMClient',Client);monkeypatch.setattr(worker,'execute',operation);monkeypatch.setattr(integration_report_pdf,'render',rendered)
    assert signed(bot,payload('dscan',{'text':'Synthetic'})).json()['type']==5
    worker.run_command('777777777777777777');db.expire_all();job=db.get(EQMBotJob,'777777777777777777')
    assert job.status==('error' if revoked else 'completed')
    if revoked:assert 'synthetic attachment' not in str(FakeDiscord.outputs)
    else:assert FakeDiscord.outputs[-1][1][0][2]=='application/pdf' and FakeDiscord.outputs[-1][1][1][2]=='application/json'


@pytest.mark.parametrize("kind",["corporation","alliance"])
def test_discord_fleet_pdf_and_json_are_same_public_projection(bot,fresh,monkeypatch,kind):
    (db,_,_),_=bot
    public_key(bot)
    FakeDiscord.outputs=[]
    monkeypatch.setattr(worker,"Discord",FakeDiscord)
    data=request(fresh,create(fresh,["intel:read","intel:refresh"]),fleet_history=True).json()
    assert data["refresh_policy"]["fleet_status"]=="pending"
    data["report"]["target"]["kind"]=kind
    class Client:
        def __init__(self,token):pass
        async def close(self):pass
        async def request(self,method,path,body=None,params=None):
            if path=="intel/resolve":
                return {"rows":[data["report"]["target"]]}
            assert path=="intel/report" and params["kind"]==kind and params["fleet_history"]
            return data
    monkeypatch.setattr(worker,"EQMClient",Client)
    assert signed(bot,payload("intel",{"name":"Synthetic","kind":kind})).json()["type"]==5
    worker.run_command("777777777777777777")
    db.expire_all()
    job=db.get(EQMBotJob,"777777777777777777")
    assert job.status=="completed" and job.ephemeral
    text,files=FakeDiscord.outputs[-1]
    assert "intelligence signal only" in text and "Collection in progress" in text
    assert "Partial evidence" in text and "eqm-intel-report.pdf" in text and len(text)<=1850
    assert files[0][0]=="eqm-intel-report.pdf" and files[0][2]=="application/pdf"
    readable=pdf_text(files[0][1])
    assert "Fleet intelligence" in readable and "intelligence signal only" in readable
    assert "MUST NOT EXPORT" not in readable and b"MUST NOT EXPORT" not in files[1][1]
    assert json.loads(files[1][1])["report"]["fleet"]==data["report"]["fleet"]


def test_discord_monthly_backfill_honors_refresh_scope_and_cooldowns(fresh):
    from app.models.intel import IntelCollection
    db,_,_=fresh
    read=create(fresh,["intel:read"])
    write=create(fresh,["intel:read","intel:refresh"])
    assert request(fresh,read,fleet_history=True).status_code==200
    assert request(fresh,write,refresh_mode="never",fleet_history=True).status_code==200
    assert not db.scalar(select(IntelCollection.id))
    for _ in range(2):
        data=request(fresh,write,fleet_history=True).json()
        assert data["refresh_policy"]["fleet_status"]=="pending"
    assert db.scalar(select(func.count()).select_from(IntelCollection))==1
    assert db.get(IntegrationKey,write["key"]["id"]).refresh_count==1
    assert db.scalar(select(IntelCollection.id)) not in json.dumps(data)
