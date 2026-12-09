import asyncio
from datetime import date, timedelta
import importlib.util
import time
from pathlib import Path
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, func, inspect, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from alembic.migration import MigrationContext
from alembic.operations import Operations
from app.models import Base, EveRegion, EveConstellation, EveSystem, EveStargate, User, UserSectionPermission
from app.models.system_objects import EveSystemObject
from app.models.pi_resources import PiResourceImport, PiResourceProvider, PiResourceState, PiResourceSurvey
from app.services import pi_resource_provider as provider
from app.services.pi_resource_catalog import catalog
from app.services.pi_resource_surveys import parse_surveys
from app.api import pi_resources as api
from app.api.auth import get_current_user
from app.db.session import get_db

P1=40000002;P2=40000003;P3=40000004


@pytest.fixture
def store():
    engine=create_engine('sqlite+pysqlite:///:memory:',connect_args={'check_same_thread':False},poolclass=StaticPool)
    Base.metadata.create_all(engine);factory=sessionmaker(bind=engine)
    with factory() as db:
        db.add_all([User(id=i,email=f'{i}@example.test',display_name=f'Demo {i}',role=role) for i,role in [(1,'member'),(2,'host'),(3,'member'),(4,'officer'),(5,'view_only')]])
        db.add(EveRegion(region_id=1,name='Demo Region'));db.add(EveConstellation(constellation_id=2,region_id=1,name='Demo Constellation'))
        db.add_all([EveSystem(system_id=i,name=name,constellation_id=2,security_status=.3) for i,name in [(10,'Demo Home'),(20,'Demo Neighbor'),(30,'Demo Far')]])
        db.add_all([EveSystemObject(object_id=i,system_id=s,kind='planet',name=name,type_id=t,radius=5000000) for i,s,name,t in [(P1,10,'Demo Home I',2015),(P2,20,'Demo Neighbor II',11),(P3,30,'Demo Far III',13)]])
        db.add_all([EveStargate(stargate_id=i,system_id=a,destination_system_id=b) for i,a,b in [(1,10,20),(2,20,10),(3,20,30),(4,30,20)]])
        db.add(UserSectionPermission(user_id=5,section='planetary_industry',can_view=True));db.commit()
        yield db,factory
    engine.dispose()


def client(db,user_id=1):
    app=FastAPI();app.include_router(api.router);app.dependency_overrides[get_db]=lambda:db;app.dependency_overrides[get_current_user]=lambda:db.get(User,user_id)
    return TestClient(app)


def payload(text=None,scope='personal'):
    return dict(text=text or f'Planet ID,Resource,Density\n{P1},Felsic Magma,55',scope=scope,observed_on='2026-01-01',notes='Demo survey')


def survey(c,body=None):
    r=c.post('/planetary-industry/resources/surveys/preview',json=body or payload());assert r.status_code==200,r.text
    return r.json()


def apply(c,p):return c.post(f"/planetary-industry/resources/surveys/{p['id']}/apply",json={})


def listing(c,**params):
    r=c.get('/planetary-industry/resources',params=params);assert r.status_code==200,r.text;return r.json()


def home(table):return next(p for p in table['planets'] if p['planet_id']==P1)


def feed(value=36,**fields):
    return {'planets':[{'system':'Demo Home','planet_num':1,'planet_type':'Lava','base_metals':value,**fields}]}


def test_get_is_saved_data_only_and_unknown_is_not_zero(store,monkeypatch):
    db,_=store
    async def forbidden():raise AssertionError('GET may not contact the provider')
    monkeypatch.setattr(provider,'download_provider',forbidden)
    r=client(db).get('/planetary-industry/resources');assert r.status_code==200 and r.headers['cache-control']=='private, no-store'
    rows=r.json()['planets'];assert len(rows)==3 and home(r.json())['cells']['felsic_magma']['density'] is None
    assert 'autotrophs' not in home(r.json())['cells'] and r.json()['provider']['fetched_at'] is None


def test_personal_shared_community_precedence_and_host_privacy(store):
    db,_=store;db.add(PiResourceProvider(planet_id=P1,densities={'felsic_magma':20},measured={'felsic_magma':{'index':130,'samples':4}},fetched_at=100));db.commit()
    officer=client(db,4);assert apply(officer,survey(officer,payload(scope='shared'))).status_code==200
    one=client(db);p=survey(one,payload(f'Planet ID,Resource,Density\n{P1},Felsic Magma,0'));assert apply(one,p).status_code==200
    mine=home(listing(one))['cells']['felsic_magma'];assert mine['density']['value']==0 and mine['density']['source']=='personal'
    assert mine['measured']=={'index':130,'samples':4}
    for user_id in [2,3,4]:
        other=home(listing(client(db,user_id)))['cells']['felsic_magma'];assert other['density']['value']==55 and other['density']['source']=='shared'
        history=client(db,user_id).get(f'/planetary-industry/resources/{P1}/history').json()['surveys'];assert len(history)==1 and history[0]['scope']=='shared'


def test_preview_is_nonmutating_owner_bound_single_use_and_expiring(store):
    db,_=store;c=client(db);p=survey(c)
    assert db.scalar(select(func.count()).select_from(PiResourceSurvey))==0
    assert apply(client(db,3),p).status_code==404
    assert apply(c,p).status_code==200;assert apply(c,p).status_code==409
    p2=survey(c);db.get(PiResourceImport,p2['id']).expires_at=0;db.commit();assert apply(c,p2).status_code==409
    assert db.scalar(select(func.count()).select_from(PiResourceSurvey))==1


def test_stale_preview_cannot_overwrite_an_intervening_survey(store):
    db,_=store;c=client(db);a=survey(c);b=survey(c)
    assert apply(c,a).status_code==200 and apply(c,b).status_code==409
    assert db.scalar(select(func.count()).select_from(PiResourceSurvey))==1


def test_partial_surveys_and_clear_keep_history_and_restore_inherited_values(store):
    db,_=store;c=client(db);db.add(PiResourceProvider(planet_id=P1,densities={'felsic_magma':20,'base_metals':22},measured={},fetched_at=100));db.commit()
    assert apply(c,survey(c)).status_code==200
    assert apply(c,survey(c,payload(f'Planet ID,Resource,Density\n{P1},Base Metals,70'))).status_code==200
    table=listing(c);row=home(table);assert row['cells']['felsic_magma']['density']['value']==55 and row['cells']['base_metals']['density']['value']==70
    clear=c.post(f'/planetary-industry/resources/{P1}/clear',json={'scope':'personal','revision':table['revisions']['personal']});assert clear.status_code==200
    assert home(listing(c))['cells']['felsic_magma']['density']['value']==20
    assert db.scalar(select(func.count()).select_from(PiResourceSurvey))==3


def test_section_and_role_checks_apply_to_all_mutations(store):
    db,_=store;member=client(db);assert member.post('/planetary-industry/resources/surveys/preview',json=payload(scope='shared')).status_code==403
    assert client(db,5).post('/planetary-industry/resources/surveys/preview',json=payload()).status_code==403
    assert member.post('/planetary-industry/resources/refresh',json={}).status_code==403
    officer=client(db,4);p=survey(officer,payload(scope='shared'));db.get(User,4).role='member';db.commit();assert apply(officer,p).status_code==403
    db.add(UserSectionPermission(user_id=1,section='planetary_industry',can_view=False));db.commit()
    for path in ['/planetary-industry/resources',f'/planetary-industry/resources/{P1}/history']:assert member.get(path).status_code==403
    assert member.post('/planetary-industry/resources/surveys/preview',json=payload()).status_code==403


def test_anonymous_access_requires_authentication():
    app=FastAPI();app.include_router(api.router)
    def no_db():yield None
    app.dependency_overrides[get_db]=no_db;c=TestClient(app)
    assert c.get('/planetary-industry/resources').status_code==401
    assert c.post('/planetary-industry/resources/refresh',json={}).status_code==401


@pytest.mark.parametrize('value',['NaN','Infinity','-1','101','hello'])
def test_invalid_manual_density_rejects_whole_preview(store,value):
    db,_=store;c=client(db);r=c.post('/planetary-industry/resources/surveys/preview',json=payload(f'Planet ID,Resource,Density\n{P1},Felsic Magma,50\n{P1},Base Metals,{value}'))
    assert r.status_code==422 and db.scalar(select(func.count()).select_from(PiResourceSurvey))==0
    assert db.scalar(select(func.count()).select_from(PiResourceImport))==0


@pytest.mark.parametrize('text',[
    f'Planet ID,Resource,Density\n{P1},Felsic Magma,50\n{P1},Felsic Magma,60',
    f'Planet ID,Resource,Density\n{P1},Autotrophs,50',
    'System,Planet,Base Metals\nUnknown,1,50',
    f'Planet ID,Resource,Density\n{P1},NOT REAL,50',
])
def test_duplicates_wrong_resources_and_unknown_identity_are_rejected(store,text):
    db,_=store;assert client(db).post('/planetary-industry/resources/surveys/preview',json=payload(text)).status_code==422


def test_spreadsheet_wide_roman_planet_dates_and_blank_cells(store):
    db,_=store;rows=parse_surveys('System\tPlanet\tBase Metals\tFelsic Magma\tObserved On\nDemo Home\tI\t45%\t\t2026-01-02',catalog(db),date(2026,1,1),'demo')
    assert rows[0]['planet_id']==P1 and rows[0]['densities']=={'base_metals':45} and rows[0]['observed_on']=='2026-01-02'
    p=payload();p['observed_on']=(date.today()+timedelta(days=10)).isoformat();assert client(db).post('/planetary-industry/resources/surveys/preview',json=p).status_code==422


def test_filtering_nearby_paging_and_unknowns_sort_last(store):
    db,_=store;c=client(db);db.add_all([PiResourceProvider(planet_id=P1,densities={'base_metals':10},measured={},fetched_at=100),PiResourceProvider(planet_id=P3,densities={'base_metals':80},measured={},fetched_at=100)]);db.commit()
    assert listing(c,center='Demo Home',jumps=1)['total']==2
    assert listing(c,q='Demo Far')['total']==1
    assert listing(c,resource='base_metals',minimum=50)['planets'][0]['planet_id']==P3
    for direction,expected in [('asc',[P1,P3,P2]),('desc',[P3,P1,P2])]:assert [p['planet_id'] for p in listing(c,sort='base_metals',direction=direction)['planets']]==expected
    assert listing(c,coverage='missing')['total']==1
    assert len(listing(c,limit=1,offset=1)['planets'])==1


def test_provider_parser_keeps_measurements_distinct_and_unknown_zeros(store):
    db,_=store;parsed,_=provider.parse_provider(feed(0,measured={'base_metals':{'pct':130,'n':7}}),catalog(db))
    assert parsed[P1]['densities']=={} and parsed[P1]['measured']['base_metals']=={'index':130,'samples':7}


@pytest.mark.parametrize('data',[feed(float('nan')),feed(-1),feed(101),feed(True),{'planets':[]},{'planets':feed()['planets']*2},feed(30,autotrophs=2)])
def test_invalid_provider_payload_cannot_replace_cache(store,data):
    db,_=store
    with pytest.raises(ValueError):provider.parse_provider(data,catalog(db))


def test_refresh_coalesces_and_respects_daily_cache(store,monkeypatch):
    db,factory=store;calls=[]
    async def scenario():
        entered=asyncio.Event();release=asyncio.Event()
        async def fetch():calls.append(1);entered.set();await release.wait();return feed()
        monkeypatch.setattr(provider,'download_provider',fetch)
        with factory() as first,factory() as second:
            task=asyncio.create_task(provider.refresh_provider(first));await entered.wait()
            other=await provider.refresh_provider(second);assert other['refreshing']
            release.set();await task
            assert not (await provider.refresh_provider(second))['refreshing']
    asyncio.run(scenario());assert len(calls)==1
    db.expire_all();assert db.get(PiResourceProvider,P1).densities['base_metals']==36
    assert db.get(PiResourceState,'community').expires_at>time.time()+86000


def test_failed_refresh_retains_last_good_data_and_retries_later(store,monkeypatch):
    db,_=store;db.add(PiResourceProvider(planet_id=P1,densities={'base_metals':66},measured={},fetched_at=100));db.commit()
    async def fail():raise RuntimeError('untrusted upstream failure')
    monkeypatch.setattr(provider,'download_provider',fail);result=asyncio.run(provider.refresh_provider(db))
    assert result['error'] and result['next_refresh_at']>time.time()+3500
    assert db.get(PiResourceProvider,P1).densities['base_metals']==66
    assert not result['refreshing']


def test_migration_round_trip_preserves_existing_tables():
    path=Path(__file__).parents[1]/'alembic/versions/0116_pi_resources.py';spec=importlib.util.spec_from_file_location('pi_resource_migration',path);module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    engine=create_engine('sqlite+pysqlite:///:memory:')
    with engine.begin() as connection:
        connection.exec_driver_sql('CREATE TABLE users (id INTEGER PRIMARY KEY)');connection.exec_driver_sql('INSERT INTO users VALUES (7)')
        module.op=Operations(MigrationContext.configure(connection));module.upgrade()
        assert 'pi_resource_surveys' in inspect(connection).get_table_names()
        assert connection.exec_driver_sql('SELECT count(*) FROM pi_resource_state').scalar()==2
        module.downgrade();assert connection.exec_driver_sql('SELECT id FROM users').scalar()==7
        assert not any(t.startswith('pi_resource_') for t in inspect(connection).get_table_names())


def test_shared_preview_conflicts_across_editors_and_clear_requires_fresh_revision(store):
    db,_=store;one=client(db,4);two=client(db,2)
    a=survey(one,payload(scope='shared'));b=survey(two,payload(scope='shared'))
    assert apply(one,a).status_code==200 and apply(two,b).status_code==409
    assert two.post(f'/planetary-industry/resources/{P1}/clear',json={'scope':'shared','revision':0}).status_code==409
    assert home(listing(two))['cells']['felsic_magma']['density']['value']==55


def test_changed_sde_rolls_back_every_row_and_does_not_consume_preview(store):
    db,_=store;c=client(db)
    p=survey(c,payload(f'Planet ID,Resource,Density\n{P1},Felsic Magma,50\n{P2},Autotrophs,60'))
    db.get(EveSystemObject,P2).type_id=2015;db.commit()
    assert apply(c,p).status_code==409
    assert db.scalar(select(func.count()).select_from(PiResourceSurvey))==0
    assert db.get(PiResourceImport,p['id']).applied_at is None


def test_history_and_preview_are_not_publicly_cacheable(store):
    db,_=store;c=client(db)
    for r in [c.get(f'/planetary-industry/resources/{P1}/history'),c.post('/planetary-industry/resources/surveys/preview',json=payload())]:
        assert r.status_code==200 and r.headers['cache-control']=='private, no-store'


def test_nearby_name_does_not_interpret_sql_wildcards(store):
    db,_=store;assert client(db).get('/planetary-industry/resources',params={'center':'Demo %'}).status_code==422


def test_planet_id_and_number_must_agree(store):
    db,_=store;text=f'Planet ID,System,Planet,Felsic Magma\n{P1},Demo Home,II,50'
    assert client(db).post('/planetary-industry/resources/surveys/preview',json=payload(text)).status_code==422


def test_expired_refresh_lease_recovers_and_missing_planets_keep_original_timestamp(store,monkeypatch):
    db,_=store;db.add(PiResourceState(key='community',lease='crashed',lease_until=time.time()-1))
    db.add(PiResourceProvider(planet_id=P2,densities={'autotrophs':66},measured={},fetched_at=123));db.commit()
    async def fetch():return feed()
    monkeypatch.setattr(provider,'download_provider',fetch);r=asyncio.run(provider.refresh_provider(db))
    assert not r['error'] and db.get(PiResourceProvider,P2).fetched_at==123
    assert db.get(PiResourceProvider,P2).densities=={'autotrophs':66}


def test_invalid_provider_rows_are_quarantined_without_erasing_previous_good_observations(store,monkeypatch):
    db,_=store
    db.add(PiResourceProvider(planet_id=P2,densities={'autotrophs':66},measured={},fetched_at=123));db.commit()
    data=feed();data['planets'].append(dict(system='Demo Neighbor',planet_num=2,planet_type='Temperate',autotrophs=120))
    async def fetch():return data
    monkeypatch.setattr(provider,'download_provider',fetch);r=asyncio.run(provider.refresh_provider(db))
    assert r['summary']=={'received':2,'matched':1,'unresolved':0,'rejected':1}
    assert db.get(PiResourceProvider,P1).densities=={'base_metals':36}
    assert db.get(PiResourceProvider,P2).densities=={'autotrophs':66} and db.get(PiResourceProvider,P2).fetched_at==123


@pytest.mark.parametrize('response',[
    (200,{'content-type':'text/html'},b'<html>not JSON</html>'),
    (302,{'location':'https://example.test/'},b''),
    (200,{'content-type':'application/json'},b'x'*(provider.MAX_BYTES+1)),
])
def test_provider_transport_is_fixed_anonymous_bounded_and_does_not_redirect(monkeypatch,response):
    import httpx
    original=httpx.AsyncClient;calls=[]
    def handler(request):
        calls.append(request)
        return httpx.Response(response[0],headers=response[1],content=response[2])
    def factory(**kwargs):return original(**kwargs,transport=httpx.MockTransport(handler))
    monkeypatch.setattr(provider.httpx,'AsyncClient',factory)
    with pytest.raises((ValueError,httpx.HTTPStatusError)):asyncio.run(provider.download_provider())
    assert len(calls)==1 and str(calls[0].url)==provider.PROVIDER_URL
    assert 'authorization' not in calls[0].headers and 'cookie' not in calls[0].headers
