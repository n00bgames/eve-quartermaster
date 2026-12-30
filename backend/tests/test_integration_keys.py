import asyncio
from datetime import timedelta
import hashlib
import importlib.util
from pathlib import Path
import time
import pytest
from fastapi import Depends, FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, func, inspect, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from alembic.migration import MigrationContext
from alembic.operations import Operations
from app.models import Base, User, UserSectionPermission, AuditEvent, EveSystem
from app.models.integration_key import IntegrationKey
from app.models.intel import IntelSourceCache
from app.models.local_scan import LocalScanReport
from app.db.session import get_db
from app.api.auth import get_current_user
from app.api import integration_keys as management, integrations as api, integration_tools as tools
from app.core.security import create_session_token
from app.services import integration_keys as service


@pytest.fixture
def env():
    engine=create_engine('sqlite+pysqlite:///:memory:',connect_args={'check_same_thread':False},poolclass=StaticPool)
    Base.metadata.create_all(engine);factory=sessionmaker(bind=engine)
    with factory() as db:
        db.add_all([User(id=i,email=f'demo{i}@example.test',display_name=f'Demo {i}',role=role) for i,role in [(1,'host'),(2,'host'),(3,'member')]])
        db.add(EveSystem(system_id=30000001,name='Demo System',security_status=.4))
        db.commit()
        app=FastAPI();app.include_router(management.router);app.include_router(api.router);app.include_router(tools.router)
        app.dependency_overrides[get_db]=lambda:db
        @app.get('/private')
        def private(user=Depends(get_current_user)):return {'id':user.id}
        yield db,TestClient(app),factory
    engine.dispose()


def auth(db,who=1):return {'Authorization':'Bearer '+create_session_token(db.get(User,who))}
def create(env,scopes=None,who=1,**kwargs):
    db,c,_=env;response=c.post('/integration-keys',headers=auth(db,who),json={'name':'Demo Quafetron','scopes':scopes or ['intel:read','intel:resolve'],**kwargs})
    assert response.status_code==201,response.text
    return response.json()
def bearer(key):return {'Authorization':'Bearer '+key['token']}


def test_create_secret_is_shown_once_hashed_and_never_listed_or_audited(env):
    db,c,_=env;k=create(env)
    row=db.get(IntegrationKey,k['key']['id'])
    assert row.secret_hash==hashlib.sha256(k['token'].encode()).hexdigest() and row.secret_hash!=k['token']
    listing=c.get('/integration-keys',headers=auth(db));assert listing.status_code==200
    assert listing.headers['cache-control']=='private, no-store' and k['token'] not in listing.text
    assert 'secret_hash' not in listing.text and 'token' not in listing.json()['keys'][0]
    events=db.scalars(select(AuditEvent)).all();assert events and all(k['token'] not in (r.body or '') for r in events)
    assert c.get('/integration-keys',headers=auth(db,2)).json()['keys']==[]
    assert c.post(f"/integration-keys/{row.id}/revoke",headers=auth(db,2)).status_code==404


def test_only_regular_sessions_manage_keys_and_keys_cannot_become_sessions(env):
    db,c,_=env;k=create(env)
    assert c.get('/private',headers=bearer(k)).status_code==401
    assert c.get('/integration-keys',headers=bearer(k)).status_code==401
    assert c.post('/integration-keys',headers=bearer(k),json={'name':'escape','scopes':['intel:read']}).status_code==401
    assert c.get('/integrations/v1/capabilities',headers=auth(db)).status_code==401
    assert c.get('/integrations/v1/capabilities',params={'api_key':k['token']}).status_code==401
    c.cookies.set('eq_remember_session',k['token'])
    assert c.get('/integrations/v1/capabilities').status_code==401


@pytest.mark.parametrize('body',[
    {'scopes':['admin:*']},{'scopes':[]},{'scopes':['intel:read','intel:read']},
    {'expires_in_days':0},{'expires_in_days':366},{'requests_per_minute':61},
    {'name':'   '},{'owner_user_id':2},{'expires_in_days':True},
])
def test_invalid_or_overbroad_key_requests_fail_without_creating_keys(env,body):
    db,c,_=env;payload={'name':'Demo','scopes':['intel:read'],**body}
    assert c.post('/integration-keys',headers=auth(db),json=payload).status_code==422
    assert db.scalar(select(func.count()).select_from(IntegrationKey))==0


def test_each_scope_is_independent_and_creation_cannot_exceed_owner_permissions(env):
    db,c,_=env
    assert c.post('/integration-keys',headers=auth(db,3),json={'name':'No','scopes':['intel:read']}).status_code==403
    k=create(env,['market:read'],who=3)
    assert c.get('/integrations/v1/capabilities',headers=bearer(k)).json()['scopes']==['market:read']
    assert c.post('/integrations/v1/intel/resolve',headers=bearer(k),json={'name':'Demo System','kind':'system'}).status_code==403
    assert c.get('/integrations/v1/market/items',headers=bearer(k),params={'q':'Tritanium'}).status_code==200


@pytest.mark.parametrize('change',['revoke','expire','password','reset_required','delete','role','section'])
def test_keys_stop_after_revocation_expiry_or_owner_authorization_changes(env,change):
    db,c,_=env;k=create(env);row=db.get(IntegrationKey,k['key']['id']);user=db.get(User,1)
    assert c.get('/integrations/v1/capabilities',headers=bearer(k)).status_code==200
    if change=='revoke':c.post(f'/integration-keys/{row.id}/revoke',headers=auth(db))
    elif change=='expire':row.expires_at=service.now()-timedelta(seconds=1)
    elif change=='password':user.auth_version+=1
    elif change=='reset_required':user.password_reset_required=True
    elif change=='delete':user.deleted_at=service.now()
    elif change=='role':user.role='member'
    else:user.role='officer';db.add(UserSectionPermission(user_id=1,section='intel_reports',can_view=False))
    db.commit()
    expected=403 if change in ['role','section'] else 401
    assert c.get('/integrations/v1/capabilities',headers=bearer(k)).status_code==expected


def test_demoted_view_only_owner_can_still_revoke_keys(env):
    db,c,_=env;k=create(env);db.get(User,1).role='quartermaster';db.commit()
    assert c.post(f"/integration-keys/{k['key']['id']}/revoke",headers=auth(db)).status_code==200


def test_read_only_owner_can_create_only_currently_allowed_public_tool_keys(env):
    db,c,_=env;db.get(User,1).role='quartermaster';db.commit()
    key=create(env,['market:read'])
    assert c.get('/integrations/v1/market/items',headers=bearer(key),params={'q':'Tritanium'}).status_code==200
    assert c.post('/integration-keys',headers=auth(db),json={'name':'No escalation','scopes':['intel:refresh']}).status_code==403


def test_rate_limit_is_persisted_shared_between_sessions_and_resets(env):
    db,c,factory=env;k=create(env,requests_per_minute=1)
    assert c.get('/integrations/v1/capabilities',headers=bearer(k)).status_code==200
    with factory() as second:
        with pytest.raises(Exception) as error:service.authenticate(second,bearer(k)['Authorization'],None)
        assert error.value.status_code==429
    r=c.get('/integrations/v1/capabilities',headers=bearer(k));assert r.status_code==429 and int(r.headers['retry-after'])>0
    row=db.get(IntegrationKey,k['key']['id']);row.request_window-=1;db.commit()
    assert c.get('/integrations/v1/capabilities',headers=bearer(k)).status_code==200


def test_heavy_budget_is_shared_across_scopes(env):
    db,c,_=env;k=create(env,['intel:refresh','navigation:intel','scans:local'])
    row=db.get(IntegrationKey,k['key']['id']);row.refresh_window=int(time.time()//3600);row.refresh_count=6;db.commit()
    for path,body in [('/integrations/v1/intel/refresh',{'kind':'system','eve_id':30000001}),('/integrations/v1/scans/local',{'text':'Demo Pilot'})]:
        assert c.post(path,headers=bearer(k),json=body).status_code==429
    assert c.get('/integrations/v1/navigation/system-intel',headers=bearer(k),params={'system':'Demo System'}).status_code==429


def test_resolve_uses_shared_public_cache_and_checks_inflight_revocation(env,monkeypatch):
    db,c,_=env;k=create(env);calls=[]
    class Source:
        async def resolve(self,names):calls.append(names);return {'alliances':[{'id':99000001,'name':'Demo Alliance'}]}
        async def close(self):pass
    monkeypatch.setattr(api,'PublicSource',Source)
    for expected in [False,True]:
        r=c.post('/integrations/v1/intel/resolve',headers=bearer(k),json={'name':'Demo Alliance'});assert r.status_code==200 and r.json()['cached']==expected
        assert r.json()['rows']==[{'kind':'alliance','eve_id':99000001,'name':'Demo Alliance'}]
    assert len(calls)==1
    async def revoked(self,names):
        db.get(IntegrationKey,k['key']['id']).revoked_at=service.now();db.commit()
        return {'alliances':[{'id':99000002,'name':'Other Alliance'}]}
    monkeypatch.setattr(Source,'resolve',revoked)
    r=c.post('/integrations/v1/intel/resolve',headers=bearer(k),json={'name':'Other Alliance'});assert r.status_code==401
    assert db.get(IntelSourceCache,'intel-report-target:alliance:99000002') is None


def test_report_returns_only_existing_public_projection_not_staff_response(env,monkeypatch):
    db,c,_=env;k=create(env,['intel:read'])
    r=c.get('/integrations/v1/intel/report',headers=bearer(k),params={'kind':'system','eve_id':30000001,'days':1})
    assert r.status_code==200,r.text
    assert set(r.json())=={'schema_version','report','refresh','profile','refresh_policy','evidence_status','notice','days'}
    assert r.json()['days']==1 and r.json()['report']['summary']['killmails']==0
    assert r.json()['evidence_status']=='uncollected'
    assert 'internal_sightings' not in r.text and 'notes' not in r.json()['report']


def test_refresh_coalesces_and_revocation_prevents_persist(env,monkeypatch):
    db,c,_=env;k=create(env,['intel:refresh']);calls=[]
    class Source:
        async def close(self):pass
    async def fetch(*args):calls.append(1);return ([],[],[],{'pages':1,'page_limit':10,'stop_reason':'feed_exhausted','discovered':0})
    monkeypatch.setattr(api,'PublicSource',Source);monkeypatch.setattr(api.refresh,'fetch',fetch)
    body={'kind':'system','eve_id':30000001}
    for cached in [False,True]:
        r=c.post('/integrations/v1/intel/refresh',headers=bearer(k),json=body);assert r.status_code==200,r.text;assert r.json()['cached']==cached
    assert len(calls)==1
    db.get(IntelSourceCache,api.refresh.key('system',30000001)).expires_at=service.now()-timedelta(seconds=1);db.commit()
    async def revoked(*args):
        db.get(IntegrationKey,k['key']['id']).revoked_at=service.now();db.commit();return await fetch(*args)
    monkeypatch.setattr(api.refresh,'fetch',revoked)
    r=c.post('/integrations/v1/intel/refresh',headers=bearer(k),json=body);assert r.status_code==401
    assert db.get(IntelSourceCache,api.refresh.key('system',30000001)).payload['status']=='running'
    assert all(row.payload=={} for row in db.scalars(select(IntelSourceCache).where(IntelSourceCache.key.like('integration-refresh-slot:%'))))


def test_four_durable_operation_slots_are_shared_and_crash_recoverable(env):
    db,_,factory=env
    slots=[api.claim_slot(db) for _ in range(4)]
    with factory() as other:
        with pytest.raises(Exception) as issue:api.claim_slot(other)
        assert issue.value.status_code==429
    row=db.get(IntelSourceCache,slots[0][0]);row.expires_at=service.now()-timedelta(seconds=1);db.commit()
    new=api.claim_slot(db);assert new[0]==slots[0][0] and new[1]!=slots[0][1]
    api.release_slot(db,slots[0]);assert db.get(IntelSourceCache,new[0]).payload['lease']==new[1]
    api.release_slot(db,new)


def test_tool_adapters_forward_bounded_inputs_and_force_public_jump_mode(env,monkeypatch):
    db,c,_=env;k=create(env,list(service.SCOPES));seen={}
    def route(db,origin,destination,**kw):seen['route']=(origin,destination,kw);return {'systems':[]}
    def jump(db,origin,destination,**kw):seen['jump']=kw;return {'jumps':[]}
    async def prices(db,text,hubs):seen['prices']=(text,hubs);return {'items':[]}
    async def intel(db,system,**kw):seen['intel']=kw;return {'system':system}
    monkeypatch.setattr(tools.navigation,'plan_gate_route',route);monkeypatch.setattr(tools.jump,'plan_jump_freighter_route',jump)
    monkeypatch.setattr(tools.market,'appraise_market',prices);monkeypatch.setattr(tools.gate,'system_pvp_intel',intel)
    assert c.post('/integrations/v1/navigation/route',headers=bearer(k),json={'origin':'A','destination':'B','highsec_only':True}).status_code==200
    assert seen['route'][2]['highsec_only'] is True
    assert c.post('/integrations/v1/navigation/jump/route',headers=bearer(k),json={'origin':'A','destination':'B','ship':'Nyx'}).status_code==200
    assert seen['jump']['public_only'] is True
    assert c.post('/integrations/v1/market/prices',headers=bearer(k),json={'text':'Tritanium 1','hubs':['jita']}).status_code==200
    assert seen['prices']==('Tritanium 1',['jita'])
    assert c.get('/integrations/v1/navigation/system-intel',headers=bearer(k),params={'system':'Demo System'}).status_code==200
    assert seen['intel']['force_refresh'] is False


def test_scans_are_ephemeral_and_do_not_call_private_standings_or_write_reports(env,monkeypatch):
    db,c,_=env;k=create(env,['scans:local','scans:dscan'])
    class Source:
        async def close(self):pass
    async def enrich(names,source):return {'character_count':1,'pilots':[{'name':'Demo Pilot'}],'warnings':[]}
    monkeypatch.setattr(tools.local_scan,'ScanSource',Source);monkeypatch.setattr(tools.local_scan,'enrich',enrich)
    assert c.post('/integrations/v1/scans/local',headers=bearer(k),json={'text':'Demo Pilot'}).status_code==200
    r=c.post('/integrations/v1/scans/dscan',headers=bearer(k),json={'text':'Demo ship\tRifter\t100 km'});assert r.status_code==200,r.text
    assert db.scalar(select(func.count()).select_from(LocalScanReport))==0
    assert c.post('/integrations/v1/scans/local',headers=bearer(k),json={'text':'Demo Pilot','corporation_id':1}).status_code==422
    assert c.post('/integrations/v1/scans/dscan',headers=bearer(k),json={'text':'Demo ship\tRifter\t100 km','manual_recons':{'Nyx':2}}).status_code==422


@pytest.mark.parametrize('path,body',[
    ('market/prices',{'text':'x\n'*21}),('market/prices',{'text':'Tritanium 1','hubs':['private-hub']}),
    ('navigation/route',{'origin':'A','destination':'B','avoid_systems':['x']*51}),
    ('navigation/jump/route',{'origin':'A','destination':'B','jump_drive_calibration':6}),
    ('scans/local',{'text':'\n'.join(f'Demo Pilot {i}' for i in range(251))}),
])
def test_tool_workload_caps_fail_before_external_calls(env,path,body):
    db,c,_=env;k=create(env,list(service.SCOPES));assert c.post('/integrations/v1/'+path,headers=bearer(k),json=body).status_code==422


def test_migration_roundtrip_preserves_previous_data():
    path=Path(__file__).parents[1]/'alembic/versions/0117_integration_keys.py';spec=importlib.util.spec_from_file_location('key_migration',path);mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod)
    engine=create_engine('sqlite+pysqlite:///:memory:')
    with engine.begin() as connection:
        connection.exec_driver_sql('CREATE TABLE users (id INTEGER PRIMARY KEY)');connection.exec_driver_sql('INSERT INTO users VALUES (7)')
        mod.op=Operations(MigrationContext.configure(connection));mod.upgrade();assert 'integration_keys' in inspect(connection).get_table_names()
        mod.downgrade();assert connection.exec_driver_sql('SELECT id FROM users').scalar()==7


def test_public_supercapital_jump_route_never_reads_private_keepstars(env,monkeypatch):
    from app.services import jump_freighter as jump
    db,_,_=env;origin=db.get(EveSystem,30000001);origin.x=origin.y=origin.z=0
    db.add(EveSystem(system_id=30000002,name='Demo Destination',security_status=.2,x=jump.LIGHT_YEAR_METERS,y=0,z=0));db.commit()
    def forbidden(*args,**kwargs):raise AssertionError('Public-only route must not read private Keepstars')
    monkeypatch.setattr(jump,'_keepstar_locations',forbidden)
    monkeypatch.setattr(jump,'refresh_system_jump_observations',lambda *args:{'refreshed':False})
    monkeypatch.setattr(jump,'evaluate_jump_route_with_engine',lambda *,payload,python_result:python_result())
    result=jump.plan_jump_freighter_route(db,'Demo System','Demo Destination',ship_name='Nyx',public_only=True,context_gate_hops=0)
    assert result['jumps'] and result['station_safety']['mode']=='pos'
