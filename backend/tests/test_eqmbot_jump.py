import asyncio
from copy import deepcopy
import pytest
from tests.test_integration_keys import env,create,bearer,auth
from tests.test_eqmbot import bot,signed,payload,public_key,pair,FakeDiscord,USER
from app.api import integration_tools as api
from app.models import EveSystem,EveStation,EveType,Location,UserSectionPermission
from app.models.enums import LocationKind
from app.models.eqmbot import EQMBotJob
from app.models.integration_key import IntegrationKey
from app.services import jump_freighter as jump,eqmbot_worker as worker,integration_keys as keys
from app.services.eqmbot_registry import discord_command,parse_options,required_scopes
from app.services.eqmbot_operations import execute,render,jump_route_text

MODES=['green','non-red','any_station','keepstar','pos_safe']


def sample(count=3):
    names=['Demo Origin','Demo Mid A','Demo Mid B','Demo Destination'] if count==3 else [f'Demo System {i}' for i in range(count+1)]
    return {'origin':{'name':names[0]},'destination':{'name':names[-1]},'jump_count':count,'total_distance_ly':24.189,'total_fuel_units':106434,
        'ship':{'name':'Rhea'},'skills':{'jump_drive_calibration':5,'jump_fuel_conservation':4},'station_safety':{'mode':'green','label':'Only green stations'},
        'jumps':[{'from_system':{'name':names[i]},'to_system':{'name':names[i+1]},'distance_ly':8.063,'fuel_units':35478,'required_waypoint':i==1,
            'stations':[{'name':'Synthetic Dock '+str(i)}]} for i in range(count)],'notes':['Synthetic guidance']}


@pytest.mark.parametrize('mode',MODES)
def test_discord_choice_and_adapter_forwarding(mode):
    schema=next(c for c in discord_command()['options'] if c['name']=='jump')
    assert [c['value'] for c in next(p for p in schema['options'] if p['name']=='routing')['choices']]==MODES
    opts={'origin':'A','destination':'B','routing':mode}
    assert parse_options('jump',[{'name':k,'value':v} for k,v in opts.items()])==opts
    calls=[]
    class Client:
        async def request(self,*args,**kwargs):calls.append(args);return {}
    asyncio.run(execute(Client(),'jump',opts));assert calls[0][2]['routing']==mode
    assert ('navigation:keepstar' in required_scopes('jump',opts))==(mode=='keepstar')


@pytest.mark.parametrize('mode,canonical',[('green','green'),('non-red','avoid_red_only'),('any_station','any'),('keepstar','keepstar'),('pos_safe','pos_safe')])
def test_api_modes_and_private_boundary(env,monkeypatch,mode,canonical):
    db,c,_=env;seen=[]
    def plan(*args,**kw):seen.append(kw);return sample()
    monkeypatch.setattr(api.jump,'plan_jump_freighter_route',plan)
    key=create(env,['navigation:jump'])
    body={'origin':'A','destination':'B','routing':mode}
    r=c.post('/integrations/v1/navigation/jump/route',headers=bearer(key),json=body)
    if mode=='keepstar':
        assert r.status_code==403 and not seen
        key=create(env,['navigation:jump','navigation:keepstar'])
        r=c.post('/integrations/v1/navigation/jump/route',headers=bearer(key),json=body)
    assert r.status_code==200,r.text
    assert seen[0]['station_safety']==canonical and seen[0]['public_only']==(mode!='keepstar')
    assert bool(r.json()['result'].get('private'))==(mode=='keepstar')


def test_keepstar_scope_is_not_usable_for_shared_bot_keys(bot):
    (db,c,_),_=bot
    key=create((db,c,None),['navigation:jump','navigation:keepstar'])
    assert c.put('/eqmbot/config',headers=auth(db),json={'public_api_key':key['token']}).status_code==422
    assert c.post('/eqmbot/me/pair',headers=auth(db),json={'scopes':list(keys.SCOPES)}).status_code==200


def test_keepstar_reply_is_always_private_and_ordinary_routes_can_be_public(bot):
    keep=signed(bot,payload('jump',{'origin':'A','destination':'B','routing':'keepstar','public':True})).json()
    assert keep['type']==5 and keep['data']['flags']==64
    normal=signed(bot,payload('jump',{'origin':'A','destination':'B','routing':'green','public':True},identity='777777777777777778')).json()
    assert normal['type']==5 and not normal['data']


def test_scope_rechecked_after_private_route_and_conflicting_inputs_fail(env,monkeypatch):
    db,c,_=env;k=create(env,['navigation:jump','navigation:keepstar'])
    def plan(*args,**kw):db.get(IntegrationKey,k['key']['id']).revoked_at=keys.now();db.commit();return sample()
    monkeypatch.setattr(api.jump,'plan_jump_freighter_route',plan)
    body={'origin':'A','destination':'B','routing':'keepstar'}
    assert c.post('/integrations/v1/navigation/jump/route',headers=bearer(k),json=body).status_code==401
    k=create(env,['navigation:jump'])
    assert c.post('/integrations/v1/navigation/jump/route',headers=bearer(k),json={**body,'routing':'green','station_safety':'any'}).status_code==422


def test_full_route_inline_and_long_route_attachment_never_silently_truncates():
    data=sample();content,raw=render('jump',{'result':data})
    assert 'Demo Origin → Demo Mid A → Demo Mid B → Demo Destination' in content and 'JDC 5 / JFC 4' in content
    assert '3. Demo Mid B → Demo Destination' in content and '8.063 LY' in content and '35478 fuel' in content
    text=jump_route_text({'result':data});assert 'Synthetic Dock 2' in text and 'required waypoint' in text
    data=sample(100);content,_=render('jump',{'result':data});text=jump_route_text({'result':data})
    assert len(content)<=1850 and 'more legs' in content and '100. Demo System 99 -> Demo System 100' in text
    data['origin']['name']='@everyone **test**';content,_=render('jump',{'result':data});assert '@everyone' not in content


@pytest.fixture
def universe(env,monkeypatch):
    db,c,_=env;db.query(EveSystem).delete()
    for i,x in [(1,0),(2,6),(3,12)]:db.add(EveSystem(system_id=30000000+i,name=f'Demo System {i}',x=x*jump.LIGHT_YEAR_METERS,y=0,z=0,security_status=.1))
    db.add_all([EveType(type_id=35834,name='Keepstar'),EveType(type_id=100,name='Green Dock'),EveType(type_id=101,name='Red Dock')])
    for i in (2,3):
        db.add(EveStation(station_id=60000000+i,name=f'Demo Station {i}',system_id=30000000+i,type_id=100 if i==3 else 101))
        db.add(Location(name=f'PRIVATE Keepstar {i}',location_kind=LocationKind.STRUCTURE,eve_location_id=1000000000000+i,type_id=35834,system_id=30000000+i))
    db.commit()
    monkeypatch.setattr(jump,'refresh_system_jump_observations',lambda *args:{'refreshed':False})
    monkeypatch.setattr(jump,'station_cyno_guidance',lambda name:{'risk':'dangerous' if name=='Red Dock' else 'safer'})
    monkeypatch.setattr(jump,'evaluate_jump_route_with_engine',lambda *,payload,python_result:python_result())
    return env


def route(universe,mode,ship='Rhea',**kwargs):
    return jump.plan_jump_freighter_route(universe[0],'Demo System 1','Demo System 3',ship_name=ship,jump_drive_calibration=5,
        station_safety=mode,context_gate_hops=0,**kwargs)


@pytest.mark.parametrize('ship',['Rhea','Avatar'])
def test_explicit_keepstar_requires_all_stops_and_waypoints(universe,ship):
    db,_,_=universe;data=route(universe,'keepstar',ship)
    assert data['jump_count']==2 and all('PRIVATE Keepstar' in row['stations'][0]['name'] for row in data['jumps'])
    db.query(Location).filter(Location.system_id==30000002).delete();db.commit()
    with pytest.raises(ValueError,match='No jump route'):route(universe,'keepstar',ship)
    with pytest.raises(ValueError,match='no known Keepstar'):route(universe,'keepstar',ship,waypoint_queries=['Demo System 2'])


def test_station_filters_and_pos_safe_geometry(universe,monkeypatch):
    assert route(universe,'any')['jump_count']==2
    with pytest.raises(ValueError,match='No jump route'):route(universe,'green')
    with pytest.raises(ValueError,match='No jump route'):route(universe,'avoid_red_only')
    db,_,_=universe;db.query(EveStation).delete();db.commit()
    monkeypatch.setattr(jump,'_keepstar_locations',lambda *args:pytest.fail('POS-safe must not read private Keepstars'))
    for ship in ['Rhea','Avatar']:
        data=route(universe,'pos_safe',ship,public_only=True)
        assert data['jump_count']==2 and data['station_safety']['mode']=='pos_safe'
        assert any('No tower' in text for text in data['notes']) and 'PRIVATE' not in str(data)


def test_worker_attaches_full_text_plus_json(bot,monkeypatch):
    (db,c,factory),_=bot;public_key(bot);FakeDiscord.outputs=[]
    monkeypatch.setattr(worker,'Discord',FakeDiscord)
    class Client:
        def __init__(self,token):pass
        async def close(self):pass
    async def operation(*args):return {'result':sample()}
    monkeypatch.setattr(worker,'EQMClient',Client);monkeypatch.setattr(worker,'execute',operation)
    signed(bot,payload('jump',{'origin':'A','destination':'B','routing':'green'}));worker.run_command('777777777777777777')
    db.expire_all();assert db.get(EQMBotJob,'777777777777777777').status=='completed'
    attachments=FakeDiscord.outputs[-1][1]
    assert attachments[0][0]=='eqm-jump-route.txt' and b'Demo Mid A' in attachments[0][1] and attachments[1][0]=='eqm-result.json'


@pytest.mark.parametrize('revoke',[False,True])
def test_private_keepstar_worker_rechecks_scopes_before_attachments(bot,monkeypatch,revoke):
    (db,c,factory),_=bot;pair(bot,['navigation:jump','navigation:keepstar']);FakeDiscord.outputs=[]
    monkeypatch.setattr(worker,'Discord',FakeDiscord)
    class Client:
        def __init__(self,token):pass
        async def close(self):pass
    async def operation(*args):
        data=sample();data['private']=True;data['station_safety']={'mode':'keepstar','label':'Known Keepstars'}
        if revoke:
            from app.models.eqmbot import EQMBotLink
            with factory() as other:
                key=other.get(IntegrationKey,other.get(EQMBotLink,USER).api_key_id)
                key.scopes=['navigation:jump'];other.commit()
        return {'result':data}
    monkeypatch.setattr(worker,'EQMClient',Client);monkeypatch.setattr(worker,'execute',operation)
    ack=signed(bot,payload('jump',{'origin':'A','destination':'B','routing':'keepstar','public':True})).json()
    assert ack['data']['flags']==64
    worker.run_command('777777777777777777');db.expire_all();row=db.get(EQMBotJob,'777777777777777777')
    assert row.status==('error' if revoke else 'completed') and row.ephemeral
    if revoke:assert 'Synthetic Dock' not in str(FakeDiscord.outputs)
    else:assert b'Synthetic Dock' in FakeDiscord.outputs[-1][1][0][1]
