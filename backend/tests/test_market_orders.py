import asyncio
import importlib.util
import time
from pathlib import Path

import httpx
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select, text
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.models import Base, User, EveCharacter, EsiToken, UserSectionPermission
from app.models.market_orders import MarketOrderCache, MarketOrderRun
from app.services import market_orders as m
from app.api import market_orders as api
from app.db.session import get_db
from app.api.auth import get_current_user


@pytest.fixture
def store(monkeypatch):
    engine = create_engine("sqlite+pysqlite:///:memory:", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    factory = sessionmaker(bind=engine)
    monkeypatch.setattr(m, "SessionLocal", factory)
    with factory() as db:
        db.add_all([User(id=1, email="one@example.test", display_name="One", role="member"),
                    User(id=2, email="two@example.test", display_name="Two", role="host")])
        db.add_all([EveCharacter(id=1, character_id=90001, name="Pilot One", owner_user_id=1),
                    EveCharacter(id=2, character_id=90002, name="Pilot Two", owner_user_id=2)])
        db.add_all([EsiToken(id=i, user_id=i, character_id=i, scopes=f"{m.ORDER_SCOPE} {m.STRUCTURE_SCOPE}", encrypted_refresh_token="test") for i in [1, 2]])
        db.commit()
        yield db, factory
    engine.dispose()


def order(n=1, price=100, **kw):
    return dict(order_id=n, price=price, type_id=34, location_id=60000001, region_id=10000002,
        is_buy_order=False, is_corporation=False, volume_remain=10, **kw)


def book(rows, **kw):
    return dict(payload={"orders": rows}, fetched=100, expires=time.time()+300, error=None, **kw)


def seed(db, pilot, orders, market=None):
    db.add(MarketOrderCache(key=pilot["prefix"]+":orders", payload={"orders":orders}, fetched_at=90, expires_at=time.time()+1200))
    if market is not None:
        db.add(MarketOrderCache(key=m.book_key(pilot, orders[0]), payload={"orders":market}, fetched_at=100, expires_at=time.time()+300))
    db.commit()


def test_neighbors_are_nearest_five_but_lowest_is_global():
    rows=[order(1)]+[order(n, n) for n in range(2,120) if n!=100]
    r=m.compare(order(),book(rows),{1:"Me"},True)
    assert [o["price"] for o in r["cheaper"]]==[99,98,97,96,95]
    assert [o["price"] for o in r["higher"]]==[101,102,103,104,105]
    assert r["lowest_competing_price"]==2 and r["status"]=="undercut"


def test_own_alts_ties_buy_orders_and_other_stations():
    elsewhere={**order(5,1),"location_id":60000002}
    buy={**order(6,1),"is_buy_order":True}
    rows=[order(),order(2,50),order(3,100),elsewhere,buy]
    assert m.compare(order(),book(rows),{1:"Me",2:"Alt"},True)["status"]=="tied"
    included=m.compare(order(),book(rows),{1:"Me",2:"Alt"},False)
    assert included["cheaper"][0]["own_character"]=="Alt" and included["status"]=="undercut"


def test_newer_book_own_price_prevents_false_undercut():
    r=m.compare(order(price=120),book([order(price=90),order(2,100)]),{1:"Me"},True,feed_fetched=90)
    assert r["price"]==90 and r["price_source"]=="market book" and r["status"]=="best"
    r=m.compare(order(price=120),book([order(price=90),order(2,100)]),{1:"Me"},True,feed_fetched=110)
    assert r["price"]==120 and r["price_source"]=="character feed"


def test_missing_or_stale_book_does_not_claim_order_sold_or_best():
    assert m.compare(order(),book([order(2,110)]),{},True)["status"]=="unknown"
    b=book([order(),order(2,50)]);b["expires"]=0
    r=m.compare(order(),b,{},True)
    assert r["status"]=="unknown" and not r["cheaper"] and r["lowest_competing_price"] is None


def test_host_cannot_read_other_users_orders_and_corp_buys_excluded(store):
    db,_=store;p=m.identities(db,1)[0]
    seed(db,p,[order(),{**order(2),"is_corporation":True},{**order(3),"is_buy_order":True}],[order()])
    assert [x["order_id"] for x in m.snapshot(db,1)["orders"]]==[1]
    assert m.snapshot(db,2)["orders"]==[]


@pytest.mark.parametrize("change",["revoke","transfer","optout","scope","permission","newtoken"])
def test_current_consent_and_ownership_hide_saved_private_data(store,change):
    db,_=store;p=m.identities(db,1)[0];seed(db,p,[order()],[order()])
    if change=="revoke":db.get(EsiToken,1).revoked_at=__import__('datetime').datetime.now()
    if change=="transfer":db.get(EveCharacter,1).owner_user_id=2
    if change=="optout":db.get(EveCharacter,1).sync_opt_out=True
    if change=="scope":db.get(EsiToken,1).scopes="publicData"
    if change=="permission":db.add(UserSectionPermission(user_id=1,section="market_orders",can_view=False))
    if change=="newtoken":db.add(EsiToken(id=3,user_id=1,character_id=1,scopes=m.ORDER_SCOPE,encrypted_refresh_token="new"))
    db.commit()
    assert not m.eligible(db,1,p)
    assert m.snapshot(db,1)["orders"]==[]


def test_private_structure_books_are_not_shared_between_users(store):
    db,_=store;a=m.identities(db,1)[0];b=m.identities(db,2)[0]
    o={**order(),"location_id":1000000000001}
    assert m.book_key(a,o)!=m.book_key(b,o)


def test_durable_run_lease_coalesces_refreshes(store):
    db,factory=store
    assert m.claim_run(db,1)
    with factory() as second:assert m.claim_run(second,1) is None
    db.get(MarketOrderRun,1).lease_until=0;db.commit()
    assert m.claim_run(db,1)


def test_market_scopes_requested_only_for_users_with_section_access(store):
    from app.api.esi import auth_scopes_for_group
    from app.services.esi_scope_policy import requested_scopes
    db,_=store;user=db.get(User,1)
    assert {m.ORDER_SCOPE,m.STRUCTURE_SCOPE} <= set(requested_scopes(db,user,auth_scopes_for_group('core'),'core'))
    db.add(UserSectionPermission(user_id=1,section='market_orders',can_view=False));db.commit()
    assert not {m.ORDER_SCOPE,m.STRUCTURE_SCOPE} & set(requested_scopes(db,user,auth_scopes_for_group('core'),'core'))


class Transport:
    def __init__(self,responses):self.responses=iter(responses);self.calls=[]
    async def request(self,*args,**kw):
        self.calls.append((args,kw));return next(self.responses)


def response(rows, **headers):
    return httpx.Response(200,json=rows,headers=headers)


def test_paginated_conditional_cache_and_optional_sell_direction(monkeypatch):
    t=Transport([response([order()],**{"X-Pages":"2","Last-Modified":"same","ETag":"a"}),
                 response([order(2)],**{"X-Pages":"2","Last-Modified":"same","ETag":"b"})])
    monkeypatch.setattr(m,"get_esi_transport",lambda:t)
    payload,expires=asyncio.run(m.fetch_pages(m.EsiClient(),"/markets/1/orders/",{},None,300))
    assert len(payload["orders"])==2 and expires>time.time()
    t.responses=iter([httpx.Response(304),httpx.Response(304)])
    again,_=asyncio.run(m.fetch_pages(m.EsiClient(),"/markets/1/orders/",{},payload,300))
    assert again==payload and t.calls[-1][1]["headers"]["If-None-Match"]=="b"
    sell=order();del sell["is_buy_order"]
    t.responses=iter([response([sell])])
    normalized,_=asyncio.run(m.fetch_pages(m.EsiClient(),"/characters/1/orders/",{},None,1200,character=True))
    assert normalized["orders"][0]["is_buy_order"] is False


@pytest.mark.parametrize("second",[response([order(2)],**{"X-Pages":"2","Last-Modified":"changed"}),
    response([order()],**{"X-Pages":"2","Last-Modified":"same"}),httpx.Response(503)])
def test_partial_changed_or_duplicate_pages_never_replace_snapshot(store,monkeypatch,second):
    db,_=store;old={"orders":[order(9)],"pages":{}}
    db.add(MarketOrderCache(key="test",payload=old));db.commit()
    t=Transport([response([order()],**{"X-Pages":"2","Last-Modified":"same"}),second])
    monkeypatch.setattr(m,"get_esi_transport",lambda:t)
    asyncio.run(m.collect("test",m.EsiClient(),"/markets/1/orders/",{},300))
    db.expire_all();row=db.get(MarketOrderCache,"test")
    assert row.payload==old and row.error and row.retry_at>time.time()


def test_cache_expiry_coalesces_network_requests_and_empty_feed_is_authoritative(store,monkeypatch):
    db,_=store;t=Transport([response([])])
    monkeypatch.setattr(m,"get_esi_transport",lambda:t)
    for _ in range(3):asyncio.run(m.collect("test",m.EsiClient(),"/markets/1/orders/",{},300))
    assert len(t.calls)==1
    assert db.get(MarketOrderCache,"test").payload["orders"]==[]


def test_structure_access_denied_erases_old_private_book(store,monkeypatch):
    db,_=store;p=m.identities(db,1)[0];key=p["prefix"]+":structure:1000000000001"
    db.add(MarketOrderCache(key=key,payload={"orders":[order()]}));db.commit()
    monkeypatch.setattr(m,"get_esi_transport",lambda:Transport([httpx.Response(403)]))
    asyncio.run(m.collect(key,m.EsiClient(),"/markets/structures/1000000000001/",{},300,identity=p,user_id=1))
    db.expire_all();assert db.get(MarketOrderCache,key).payload is None


def test_authorization_change_during_request_discards_private_result(store,monkeypatch):
    db,factory=store;p=m.identities(db,1)[0];key=p["prefix"]+":orders"
    class Transfer:
        async def request(self,*a,**kw):
            with factory() as other:
                other.get(EveCharacter,1).owner_user_id=2;other.commit()
            return response([order()])
    monkeypatch.setattr(m,"get_esi_transport",lambda:Transfer())
    asyncio.run(m.collect(key,m.EsiClient(),"/characters/90001/orders/",{},1200,identity=p,user_id=1,character=True))
    db.expire_all();assert db.get(MarketOrderCache,key).payload is None


def test_api_snapshot_is_read_only_private_and_permission_checked(store,monkeypatch):
    db,_=store;app=FastAPI();app.include_router(api.router)
    app.dependency_overrides[get_db]=lambda:db
    app.dependency_overrides[get_current_user]=lambda:db.get(User,1)
    def no_esi():raise AssertionError("GET must never call ESI")
    monkeypatch.setattr(m,"get_esi_transport",no_esi)
    with TestClient(app) as client:
        result=client.get('/market-orders');assert result.status_code==200
        assert result.headers['cache-control']=='private, no-store'
        db.add(UserSectionPermission(user_id=1,section='market_orders',can_view=False));db.commit()
        assert client.get('/market-orders').status_code==403
        assert client.post('/market-orders/refresh').status_code==403


def test_full_refresh_shares_regional_book_across_alts_and_reuses_expiry(store,monkeypatch):
    db,_=store
    db.add(EveCharacter(id=3,character_id=90003,name='Pilot Alt',owner_user_id=1))
    db.add(EsiToken(id=3,user_id=1,character_id=3,scopes=m.ORDER_SCOPE,encrypted_refresh_token='test'))
    db.commit();calls=[];exchanges=[]
    async def access(token):exchanges.append(token.id);return 'synthetic'
    class Fake:
        async def request(self,method,path,**kw):
            calls.append(path)
            return response([order(3 if '90003' in path else 1)] if path.startswith('/characters') else [order(),order(3),order(8,50)])
    monkeypatch.setattr(m,'refresh_access_token',access);monkeypatch.setattr(m,'get_esi_transport',lambda:Fake())
    for _ in range(2):
        lease=m.claim_run(db,1);assert lease;asyncio.run(m.refresh_user(1,lease))
    assert len(calls)==3 and len([p for p in calls if p.startswith('/markets')])==1
    assert len(exchanges)==2
    db.expire_all();saved=m.snapshot(db,1)
    assert len(saved['orders'])==2 and all(o['status']=='undercut' for o in saved['orders'])
    assert not saved['refreshing']


def test_failed_sso_has_cooldown_and_does_not_reuse_private_payload(store,monkeypatch):
    db,_=store;p=m.identities(db,1)[0];seed(db,p,[order()])
    row=db.get(MarketOrderCache,p['prefix']+':orders');row.expires_at=0;db.commit()
    exchanges=[]
    async def denied(token):exchanges.append(token.id);raise RuntimeError('private detail must not be returned')
    monkeypatch.setattr(m,'refresh_access_token',denied)
    for _ in range(2):asyncio.run(m.refresh_user(1,m.claim_run(db,1)))
    db.expire_all();assert exchanges==[1] and m.snapshot(db,1)['orders']==[]


def test_migration_roundtrip():
    from alembic.migration import MigrationContext
    from alembic.operations import Operations
    path=Path(__file__).parents[1]/'alembic/versions/0115_market_orders.py'
    spec=importlib.util.spec_from_file_location('market_migration',path);module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    engine=create_engine('sqlite://')
    with engine.begin() as conn:
        conn.execute(text('create table users (id integer primary key)'))
        with Operations.context(MigrationContext.configure(conn)):
            module.upgrade();assert conn.execute(text('select count(*) from market_order_cache')).scalar()==0
            module.downgrade()
