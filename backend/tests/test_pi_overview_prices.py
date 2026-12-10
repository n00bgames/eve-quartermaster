import asyncio
import time
import pytest
from tests.test_pi_resources import store
from app.models.market_orders import MarketOrderCache
from app.services.pi_overview_prices import overview_prices, KEY
from app.services import pi_chain_prices
from datetime import date, datetime, timezone
from fastapi import FastAPI
from fastapi.testclient import TestClient
from app.api import planetary_industry as api
from app.api.auth import get_current_user
from app.db.session import get_db
from app.models import User, EveCharacter, EsiToken, PlanetaryColony, PlanetaryPin, EveType, EvePlanetSchematic, EvePlanetSchematicInput, UserSectionPermission
from app.models.pi_resources import PiResourceSurvey
from tests.test_pi_resources import P1


class Feed:
    def __init__(self, failing=False): self.calls=0; self.failing=failing
    async def get_with_headers(self, path):
        self.calls+=1
        assert path == '/markets/prices/'
        if self.failing: raise RuntimeError('DO NOT DISCLOSE UPSTREAM BODY')
        return [{'type_id':2267,'average_price':5}, {'type_id':2268,'average_price':float('nan')},
                {'type_id':2269,'average_price':-1}, {'type_id':2270,'adjusted_price':99}, {'type_id':True,'average_price':1}], {}


def test_one_shared_price_feed_positive_validation_and_cache_reuse(store):
    db,_=store; feed=Feed()
    result=asyncio.run(overview_prices(db,feed))
    assert result['prices'] == {'2267':5} and result['status']=='fresh'
    assert asyncio.run(overview_prices(db,feed))['prices'] == result['prices']
    assert feed.calls==1


def test_price_failure_retains_stale_and_backoff(store):
    db,_=store; good=Feed(); asyncio.run(overview_prices(db,good))
    row=db.get(MarketOrderCache,KEY); row.expires_at=time.time()-1; db.commit()
    bad=Feed(True); result=asyncio.run(overview_prices(db,bad))
    assert result['status']=='stale' and result['prices']=={'2267':5}
    assert 'DO NOT DISCLOSE' not in str(result)
    assert asyncio.run(overview_prices(db,bad))['status']=='stale' and bad.calls==1


def test_shared_lease_does_not_duplicate_requests_and_empty_is_unknown(store):
    db,_=store
    db.add(MarketOrderCache(key=KEY,payload=None,fetched_at=0,expires_at=0,retry_at=0,lease_until=time.time()+20,lease='other'));db.commit()
    feed=Feed(); result=asyncio.run(overview_prices(db,feed))
    assert result['status']=='unavailable' and result['busy'] and result['prices']=={} and feed.calls==0


def test_hub_quotes_minimum_no_orders_and_partial_failure(monkeypatch):
    async def book(client,hub,type_id):
        assert hub=='jita'
        if type_id==3: raise RuntimeError('private upstream details')
        return dict(asks=[{'price':22},{'price':17}] if type_id==1 else [],fetched_at='2026-01-01',expires_at='2026-01-02')
    monkeypatch.setattr(pi_chain_prices,'fetch_book',book)
    result=asyncio.run(pi_chain_prices.chain_prices([1,2,3],'jita'))
    assert result['1']['price']==17 and result['1']['status']=='available'
    assert result['2']['price'] is None and result['2']['status']=='no_orders'
    assert result['3']['price'] is None and result['3']['status']=='unavailable'
    assert 'private upstream' not in str(result)


def api_client(db, user=1):
    app=FastAPI();app.include_router(api.router)
    app.dependency_overrides[get_db]=lambda:db
    app.dependency_overrides[get_current_user]=lambda:db.get(User,user)
    return TestClient(app)


def test_real_pi_payload_adds_account_geometry_storage_and_only_visible_surveys(store):
    db,_=store
    db.add_all([EveCharacter(id=1,character_id=900001,name='Visible pilot',owner_user_id=1),
                EveCharacter(id=2,character_id=900002,name='Hidden pilot',owner_user_id=3),
                EveType(type_id=2256,name='Lava Launchpad',volume=1),
                PiResourceSurvey(owner_user_id=3,scope='personal',planet_id=P1,densities={},reported_size_km=111,size_basis='radius',observed_on=date(2026,1,1),notes='hidden'),
                PiResourceSurvey(owner_user_id=1,scope='personal',planet_id=P1,densities={},reported_size_km=2620,size_basis='unspecified',observed_on=date(2026,1,1),notes='visible')]);db.flush()
    db.add_all([EsiToken(user_id=1,character_id=1,scopes='',encrypted_refresh_token='synthetic-unused'),EsiToken(user_id=3,character_id=2,scopes='',encrypted_refresh_token='synthetic-unused')])
    for id in [1,2]:
        db.add(PlanetaryColony(id=id,character_id=id,planet_id=P1,planet_name='Demo Home I',planet_type='Lava',solar_system_id=10,last_synced_at=datetime.now(timezone.utc)))
    db.flush();db.add(PlanetaryPin(colony_id=1,pin_id=111,type_id=2256,contents_json=[],extractor_heads_json=[]));db.commit()
    result=api_client(db).get('/planetary-industry')
    assert result.status_code==200,result.text
    data=result.json()
    assert [c['name'] for c in data['characters']]==['Visible pilot']
    assert data['characters'][0]['account_name']=='Demo 1' and data['characters'][0]['account_id']==1
    colony=data['colonies'][0]
    assert len(data['colonies'])==1 and colony['radius_km']==5000 and colony['diameter_km']==10000
    assert colony['reported_size']['value']==2620 and colony['pins'][0]['capacity_m3']==10000
    assert 'hidden' not in str(data)


def test_price_api_validates_catalog_scope_and_rechecks_permissions(store,monkeypatch):
    db,_=store
    db.add_all([EveType(type_id=2267,name='Base Metals'),EveType(type_id=2398,name='Reactive Metals')]);db.flush()
    recipe=EvePlanetSchematic(schematic_id=1,name='Reactive Metals',cycle_time=1800,output_type_id=2398,output_quantity=20)
    db.add(recipe);db.flush();db.add(EvePlanetSchematicInput(schematic_id=1,type_id=2267,quantity=3000));db.commit()
    c=api_client(db)
    assert c.post('/planetary-industry/chain-prices',json={'type_ids':[999999]}).status_code==422
    assert c.post('/planetary-industry/chain-prices',json={'type_ids':[2267]*10}).status_code==422
    assert c.post('/planetary-industry/chain-prices',json={'hub':'arbitrary','type_ids':[2267]}).status_code==422
    async def response(ids,hub):
        assert ids==[2267]
        return {'2267':{'price':7,'status':'available'}}
    monkeypatch.setattr(pi_chain_prices,'chain_prices',response)
    assert c.post('/planetary-industry/chain-prices',json={'type_ids':[2267]}).json()['quotes']['2267']['price']==7
    async def revoked(ids,hub):
        db.add(UserSectionPermission(user_id=1,section='planetary_industry',can_view=False));db.commit()
        return {'2267':{'price':7}}
    monkeypatch.setattr(pi_chain_prices,'chain_prices',revoked)
    assert c.post('/planetary-industry/chain-prices',json={'type_ids':[2267]}).status_code==403
    assert c.post('/planetary-industry/overview-prices').status_code==403
