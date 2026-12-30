import asyncio
from datetime import date
import json
import time
import pytest
from fastapi import FastAPI
from sqlalchemy import event
from app.api import integration_pi_resources as api
from app.models import EveSystem, EveStargate, EveType, UserSectionPermission, User
from app.models.system_objects import EveSystemObject
from app.models.pi_resources import PiResourceProvider, PiResourceSurvey
from app.models.integration_key import IntegrationKey
from app.models.eqmbot import EQMBotJob, EQMBotGuild
from app.services import eqmbot_worker as worker
from app.services.eqmbot_registry import discord_command, parse_options, required_scopes, private_reply
from app.services.eqmbot_operations import EQMClient, execute, render, planet_resource_text
from tests.test_integration_keys import env, create, bearer, auth
from tests.test_eqmbot import bot, signed, payload, public_key, pair, FakeDiscord, ROLE, GUILD

PUBLIC='/integrations/v1/pi/resources'
PRIVATE='/integrations/v1/personal/pi/resources'
P=[40001001+i for i in range(8)]


@pytest.fixture
def pi_data(bot):
    (db,c,factory),_=bot
    c.app.include_router(api.router)
    db.get(EveSystem,30000001).name='Demo Center'
    for n in range(2,13):db.add(EveSystem(system_id=30000000+n,name=f'Demo System {n}',security_status=.3))
    for n in range(1,12):
        db.add_all([EveStargate(stargate_id=n*2,system_id=30000000+n,destination_system_id=30000001+n),
                    EveStargate(stargate_id=n*2+1,system_id=30000001+n,destination_system_id=30000000+n)])
    identities=[(1,'Demo Center I',2015),(1,'Demo Center II',13),(2,'Demo System 2 I',13),
                (2,'Demo System 2 II',13),(3,'Demo System 3 III',13),(3,'Demo System 3 IV',13),
                (1,'Demo Center VI',11),(12,'Demo System 12 I',13)]
    for pid,(system,name,kind) in zip(P,identities):
        db.add(EveSystemObject(object_id=pid,system_id=30000000+system,name=name,kind='planet',type_id=kind,radius=5000000))
    for pid,density in zip(P,[65,65,65,0,65,None,99,100]):
        if density is None:continue
        measured={'base_metals':{'index':200 if pid==P[1] else 300,'samples':4}} if pid in P[1:3] else {}
        db.add(PiResourceProvider(planet_id=pid,densities={'base_metals':density},measured=measured,fetched_at=time.time()-2*86400 if pid==P[4] else time.time()))
    db.add(PiResourceSurvey(owner_user_id=1,scope='personal',planet_id=P[0],densities={'base_metals':95},observed_on=date(2026,1,1),notes='PRIVATE SURVEY NOTE',reported_size_km=4321,size_basis='unspecified'))
    db.add(PiResourceSurvey(owner_user_id=2,scope='shared',planet_id=P[1],densities={'base_metals':98},observed_on=date(2026,1,1),notes='SHARED SURVEY NOTE'))
    db.add(PiResourceSurvey(owner_user_id=2,scope='personal',planet_id=P[2],densities={'base_metals':100},observed_on=date(2026,1,1),notes='OTHER OWNER SECRET'))
    db.add(EveType(type_id=2267,name='Base Metals'));db.commit()
    return bot


def lookup(pi_data,public=True,**params):
    (db,c,factory),_=pi_data
    key=create((db,c,factory),['pi:resources:public' if public else 'pi:resources'])
    response=c.get(PUBLIC if public else PRIVATE,headers=bearer(key),params={'center':'Demo Center','jumps':2,'resource':'Base Metals','limit':6,**params})
    assert response.status_code==200,response.text
    return response


def test_public_ranking_has_requested_count_distance_eligibility_zero_and_unknown(pi_data):
    response=lookup(pi_data)
    result=response.json();rows=result['planets']
    assert [r['planet_id'] for r in rows]==[P[0],P[1],P[2],P[4],P[3],P[5]]
    assert [r['jumps'] for r in rows]==[0,0,1,2,1,2]
    assert [r['rank'] for r in rows]==[1,2,3,4,5,None]
    assert rows[-2]['selected']['value']==0 and rows[-1]['selected']['value'] is None
    assert result['resource']=={'key':'base_metals','name':'Base Metals','type_id':2267}
    assert result['total']==result['count']==6 and result['known_count']==5 and result['unknown_count']==1
    assert not result['private'] and result['data_scope']=='public_community'
    assert response.headers['cache-control']=='private, no-store'
    assert rows[3]['provider_stale'] and rows[0]['radius_km']==5000


def test_security_filter_limits_nearby_planets_before_resource_ranking(pi_data):
    (db,c,factory),_=pi_data
    db.add_all([
        EveSystem(system_id=30000020,name='Demo High',security_status=.9),
        EveSystem(system_id=30000021,name='Demo Null',security_status=-.2),
        EveStargate(stargate_id=300020,system_id=30000001,destination_system_id=30000020),
        EveStargate(stargate_id=300021,system_id=30000020,destination_system_id=30000001),
        EveStargate(stargate_id=300022,system_id=30000001,destination_system_id=30000021),
        EveStargate(stargate_id=300023,system_id=30000021,destination_system_id=30000001),
        EveSystemObject(object_id=40001100,system_id=30000020,name='Demo High I',kind='planet',type_id=13,radius=5000000),
        EveSystemObject(object_id=40001101,system_id=30000021,name='Demo Null I',kind='planet',type_id=13,radius=5000000),
        PiResourceProvider(planet_id=40001100,densities={'base_metals':90},measured={},fetched_at=time.time()),
        PiResourceProvider(planet_id=40001101,densities={'base_metals':91},measured={},fetched_at=time.time()),
    ])
    db.commit()
    for value,expected in [('high',{'Demo High I'}),('low',{'Demo Center I','Demo Center II','Demo System 2 I','Demo System 2 II','Demo System 3 III','Demo System 3 IV'}),('null',{'Demo Null I'}),('no_null',{'Demo High I','Demo Center I','Demo Center II','Demo System 2 I','Demo System 2 II','Demo System 3 III','Demo System 3 IV'})]:
        rows=lookup(pi_data,security=value,limit=50).json()['planets']
        assert {row['name'] for row in rows} == expected


def test_public_projection_never_reads_or_exposes_manual_surveys(pi_data):
    (db,c,factory),_=pi_data
    key=create((db,c,factory),['pi:resources:public']);queries=[]
    def capture(conn,cursor,statement,parameters,context,executemany):queries.append(statement.lower())
    event.listen(db.bind,'before_cursor_execute',capture)
    try:response=c.get(PUBLIC,headers=bearer(key),params={'center':'Demo Center','resource':'base_metals'})
    finally:event.remove(db.bind,'before_cursor_execute',capture)
    assert response.status_code==200,response.text
    assert not any('pi_resource_surveys' in q for q in queries)
    assert all(not p['personal_override'] and not p['shared_override'] and p['reported_size'] is None for p in response.json()['planets'])
    assert all(secret not in response.text for secret in ['PRIVATE SURVEY NOTE','SHARED SURVEY NOTE','OTHER OWNER SECRET','4321'])


def test_private_ranking_retains_owner_shared_precedence_not_other_owners(pi_data):
    result=lookup(pi_data,False).json();rows=result['planets']
    assert [r['planet_id'] for r in rows[:3]]==[P[1],P[0],P[2]]
    assert [r['selected']['value'] for r in rows[:3]]==[98,95,65]
    assert rows[1]['reported_size']['value']==4321
    assert result['private'] and 'OTHER OWNER SECRET' not in json.dumps(result)


@pytest.mark.parametrize('jumps,expected',[(0,2),(1,4),(2,6),(10,6),(11,7)])
def test_gate_range_is_applied_before_ranking(pi_data,jumps,expected):
    result=lookup(pi_data,jumps=jumps,limit=50).json()
    assert result['total']==expected
    assert all(r['jumps']<=jumps for r in result['planets'])
    assert (result['planets'][0]['planet_id']==P[-1])==(jumps==11)


def test_measured_indices_are_separate_from_density_and_include_samples(pi_data):
    result=lookup(pi_data,metric='measured',limit=2).json()
    assert [r['planet_id'] for r in result['planets']]==[P[2],P[1]]
    assert result['planets'][0]['selected']==dict(metric='measured',value=300,unit='yield_index',source='community',observed_on=None,samples=4)
    text,_=render('planets',result)
    assert 'yield index 300 (n=4)' in text and '300%' not in text


@pytest.mark.parametrize('alias',['base_metals','Base Metals','base-metals','BASE METALS'])
def test_api_resource_aliases_are_canonicalized(pi_data,alias):
    assert lookup(pi_data,resource=alias).json()['filters']['resource']=='base_metals'


@pytest.mark.parametrize('params',[{'jumps':-1},{'jumps':21},{'limit':0},{'limit':51},{'metric':'profit'},
 {'resource':'Tritanium'},{'center':'not a real system'},{'exact':True,'q':''}])
def test_invalid_requests_fail_clearly(pi_data,params):
    (db,c,factory),_=pi_data;key=create((db,c,factory),['pi:resources:public'])
    assert c.get(PUBLIC,headers=bearer(key),params={'center':'Demo Center','resource':'Base Metals',**params}).status_code==422


@pytest.mark.parametrize('public',[True,False])
def test_exact_planet_lookup_happens_before_limit_and_returns_all_applicable_cells(pi_data,public):
    result=lookup(pi_data,public,q='  demo system 3 iv  ',exact=True,resource='',limit=1).json()
    assert result['total']==1 and result['planets'][0]['planet_id']==P[5]
    assert len(result['planets'][0]['cells'])==5


@pytest.mark.parametrize('path,scope',[(PUBLIC,'pi:resources'),(PRIVATE,'pi:resources:public')])
def test_public_and_personal_scopes_are_not_interchangeable(pi_data,path,scope):
    (db,c,factory),_=pi_data;key=create((db,c,factory),[scope])
    assert c.get(path,headers=bearer(key)).status_code==403
    assert c.get(path,headers=auth(db)).status_code==401
    assert c.get(path).status_code==401


@pytest.mark.parametrize('change',['revoke','permission'])
def test_api_rechecks_current_authorization_after_query(pi_data,monkeypatch,change):
    (db,c,factory),_=pi_data;key=create((db,c,factory),['pi:resources:public']);real=api.search
    def changed(*args,**kwargs):
        result=real(*args,**kwargs)
        if change=='revoke':db.get(IntegrationKey,key['key']['id']).revoked_at=worker.now()
        else:
            db.get(User,1).role='member'
            db.add(UserSectionPermission(user_id=1,section='planetary_industry',can_view=False))
        db.commit();return result
    monkeypatch.setattr(api,'search',changed)
    assert c.get(PUBLIC,headers=bearer(key)).status_code in [401,403]


@pytest.mark.parametrize('public',[True,False])
def test_discord_schema_parser_scope_and_forwarding(public):
    options={'near':'Demo Center','resource':'Base Metals','jumps':10,'count':6,'sec':'no null','public':public}
    assert parse_options('planets',[{'name':k,'value':v} for k,v in options.items()])==options
    assert required_scopes('planets',options)==['pi:resources:public' if public else 'pi:resources']
    assert private_reply('planets',options)==(not public)
    command=next(r for r in discord_command()['options'] if r['name']=='planets')
    assert {'near','resource','count','jumps','sec','public'}<={p['name'] for p in command['options']}
    calls=[]
    class Client:
        async def request(self,*args,**kwargs):calls.append((args,kwargs));return {'planets':[]}
    asyncio.run(execute(Client(),'planets',options))
    assert calls==[(('GET','pi/resources' if public else 'personal/pi/resources'),{'params':dict(limit=6,center='Demo Center',jumps=10,resource='base_metals',metric='density',security='no_null')})]


@pytest.mark.parametrize('field,value',[('count',0),('count',21),('count',True),('count',1.5),('jumps',21),('jumps',True)])
def test_discord_numeric_bounds(field,value):
    options=dict(near='Demo Center',resource='Base Metals',**{field:value})
    with pytest.raises(ValueError):parse_options('planets',[{'name':k,'value':v} for k,v in options.items()])


def test_defaults_and_readable_attachment_do_not_silently_drop_requested_rows():
    calls=[]
    class Client:
        async def request(self,*args,**kwargs):calls.append(kwargs);return {'planets':[]}
    asyncio.run(execute(Client(),'planets',{'near':'Demo Center','resource':'Base Metals'}))
    assert calls[0]['params']['limit']==5 and calls[0]['params']['jumps']==3
    result={'private':False,'filters':{'center':'Demo Center','jumps':10,'resource':'base_metals'},'planets':[
        dict(name=f'Demo very long planet name {i}',planet_type='Gas',jumps=i,security=.3,
             cells={'base_metals':dict(density={'value':65,'source':'community'},measured=None)}) for i in range(20)]}
    text,raw=render('planets',result)
    assert len(text)<=1850 and 'Full requested list' in text
    assert 'Demo very long planet name 19' in planet_resource_text('planets',result)
    assert len(json.loads(raw)['planets'])==20


@pytest.mark.parametrize('public',[True,False])
def test_real_worker_api_lookup_and_attachments_respect_disclosure(pi_data,monkeypatch,public):
    (db,c,factory),_=pi_data
    if public:public_key(pi_data)
    else:pair(pi_data,['pi:resources'])
    FakeDiscord.outputs=[];FakeDiscord.role_ids=[ROLE]
    monkeypatch.setattr(worker,'Discord',FakeDiscord)
    mounted=FastAPI();mounted.mount('/api',c.app)
    monkeypatch.setattr(worker,'EQMClient',lambda token:EQMClient(token,app=mounted))
    result=signed(pi_data,payload('planets',{'near':'Demo Center','resource':'Base Metals','count':6,'jumps':10,'public':public})).json()
    assert result=={'type':5,'data':{} if public else {'flags':64}}
    worker.run_command('777777777777777777');db.expire_all()
    assert db.get(EQMBotJob,'777777777777777777').status=='completed',FakeDiscord.outputs
    text,attachments=FakeDiscord.outputs[-1]
    assert 'within 10 gate jumps' in text and 'Returned 6 / 6' in text
    assert [a[0] for a in attachments]==['eqm-planet-resources.txt','eqm-result.json']
    data=json.loads(attachments[1][1]);assert data['private']==(not public)
    assert data['planets'][0]['selected']['value']==(65 if public else 98)
    assert len(data['planets'])==6 and 'OTHER OWNER SECRET' not in str(attachments)


def test_public_request_stays_ephemeral_when_guild_disallows_sharing(pi_data):
    (db,c,_),_=pi_data;db.get(EQMBotGuild,GUILD).allow_public_results=False;db.commit()
    assert signed(pi_data,payload('planets',{'near':'Demo Center','resource':'Base Metals','public':True})).json()['data']=={'flags':64}
