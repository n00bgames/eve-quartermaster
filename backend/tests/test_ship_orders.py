from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path

import pytest
from alembic.migration import MigrationContext
from alembic.operations import Operations
from sqlalchemy import create_engine, inspect

from app.api import ship_orders
from app.models import IndustryActivity, IndustryActivityInput, UserSectionPermission, ShipOrder
from app.models.enums import ActivityKind
from tests.test_industry_inventory import env, stock

BASE = "/api/ship-orders"


@pytest.fixture
def desk(stock):
    s = stock
    s.env.app.include_router(ship_orders.router, prefix="/api")
    s.c = s.env.client
    assert s.c.get(BASE).json()["token"] is None
    link = s.c.post(BASE+"/link/create")
    assert link.status_code == 200, link.text
    s.token = link.json()["token"]
    s.req = dict(token=s.token, product_id=638, quantity=2, requester="Sample Pilot", contact="Contact", notes="Request")
    return s


def submit(s):
    s.env.current[0] = None
    assert s.c.get(BASE).status_code == 401
    res = s.c.post(BASE+"/public/request", json=s.req)
    assert res.status_code == 201, res.text
    assert set(res.json()) == {"reference"}
    s.env.current[0] = s.env.users["member"]
    row = s.c.get(BASE).json()["orders"][-1]
    assert row["reference"] == res.json()["reference"]
    return row["id"]


def test_public_lifecycle_and_validation(desk):
    s = desk
    url = BASE+"/public/catalog"
    def catalog():
        return s.c.post(url,json={"token":s.token})
    s.env.current[0] = None
    response = catalog()
    assert response.json() == {"ships":[{"id":638,"name":"Raven","group":"Battleship"}]}
    assert "no-store" in response.headers["cache-control"]
    for fields in ({"product_id":34},{"quantity":0},{"quantity":True},{"quantity":101},{"requester":" "},{"owner_id":3}):
        assert s.c.post(BASE+"/public/request", json={**s.req,**fields}).status_code == 422
    submit(s)
    s.c.post(BASE+"/link/pause")
    assert s.c.post(BASE+"/public/request",json=s.req).status_code == 404
    s.c.post(BASE+"/link/resume")
    assert catalog().status_code == 200
    data = s.c.post(BASE+"/link/rotate").json()
    assert data["token"] != s.token and len(data["orders"]) == 1
    assert catalog().status_code == 404


def test_account_boundaries_and_priorities(desk):
    s = desk
    a,b = submit(s),submit(s)
    path = BASE+f"/{a}"
    s.env.current[0] = s.env.users["admin"]
    assert s.c.get(BASE).json()["orders"] == []
    assert s.c.get(path+"/plan").status_code == 404
    assert s.c.put(path+"/status", json={"status":"ready","revision":1}).status_code == 404
    s.env.current[0] = s.env.users["member"]
    def move(ids):
        return s.c.put(BASE+"/priority", json={"previous":[a,b],"ids":ids})
    assert move([a,a]).status_code == 409
    assert [o["id"] for o in move([b,a]).json()["orders"]] == [b,a]
    assert move([b,a]).status_code == 409
    def status(state,rev):
        return s.c.put(path+"/status",json={"status":state,"revision":rev})
    assert status("delivered",1).status_code == 200
    assert status("queued",1).status_code == 409
    assert status("queued",2).json()["orders"][-1]["id"] == a
    s.db.add(UserSectionPermission(user_id=s.env.users["member"].id,section="industry",can_view=False))
    s.db.commit()
    assert s.c.get(BASE).status_code == 403
    assert s.c.post(BASE+"/public/request", json=s.req).status_code == 404


def test_missing_hull_manual_parts_and_persistence(desk):
    s = desk
    order = submit(s)
    path = BASE+f"/{order}"
    s.db.add(IndustryActivity(blueprint_type_id=1004, product_type_id=1001, activity_kind=ActivityKind.MANUFACTURING,
        product_quantity=5, time_seconds=45, inputs=[IndustryActivityInput(input_type_id=34,quantity=31)]))
    s.db.commit()
    start = s.c.get(path+"/plan").json()
    assert start["data"]["items"][0]["recipe"] is None
    assert s.c.get(BASE+"/types?q=tri").json() == [{"id":34,"name":"Tritanium"}]
    assert s.c.get(BASE+"/types?q=raven&blueprint=true").json() == [{"id":1004,"name":"Raven Blueprint"}]
    resolved = s.c.post(BASE+"/resolve",json={"names":["Tritanium","ANTIMATTER CHARGE","tritanium"]})
    assert [row["id"] for row in resolved.json()] == [34,1001,34]
    assert s.c.post(BASE+"/resolve",json={"names":["Tritanium","Unknown item"]}).status_code == 422
    root = dict(product=638,blueprint_id=1004,output=1,seconds=300,inputs=[dict(id=1001,quantity=7)])
    def preview(*items):
        return s.c.post(path+"/chain",json={"manual":list(items)})
    res = preview(root)
    assert res.status_code == 200,res.text
    recipes = {i["id"]:i["recipe"] for i in res.json()["items"]}
    assert recipes[638]["manual"] and recipes[1001]["seconds"] == 45 and recipes[34] is None
    child = dict(product=1001,output=2,inputs=[dict(id=34,quantity=11)])
    assert preview(root,child).status_code == 200
    for bad in (638,99999991,1004,1001):
        assert preview(root,dict(child,inputs=[dict(id=bad,quantity=2)])).status_code == 422
    assert preview(root,root).status_code == 422
    plan = dict(rootME=8,rootTE=12,componentME=9,componentTE=18,modes={},efficiencies={},times={},
                copies={"1001":[dict(runs=5,me=6,te=12)]},selected=[],destination="",manual=[root,child])
    def save(data):
        return s.c.put(path+"/plan",json={"revision":1,"plan":data})
    assert save(dict(plan,rootTE=21)).status_code == 422
    assert save(plan).status_code == 200
    assert save(plan).status_code == 409
    again=s.c.get(path+"/plan").json()
    assert again["plan"]["copies"]["1001"][0]["runs"] == 5
    assert again["plan"]["manual"][1]["product"] == 1001
    s.db.add(UserSectionPermission(user_id=s.env.users["member"].id,section="manufacturing",can_view=False))
    s.db.commit()
    assert s.c.get(path+"/plan").status_code == 403


def test_limit(desk):
    for _ in range(10):
        assert desk.c.post(BASE+"/public/request",json=desk.req).status_code == 201
    assert desk.c.post(BASE+"/public/request",json=desk.req).status_code == 429


def test_migration():
    spec=spec_from_file_location("orders",Path(__file__).parents[1]/"alembic/versions/0126_ship_orders.py")
    revision=module_from_spec(spec)
    spec.loader.exec_module(revision)
    with create_engine("sqlite://").begin() as conn:
        revision.op=Operations(MigrationContext.configure(conn))
        revision.upgrade()
        assert set(ShipOrder.__table__.columns.keys()) == {c["name"] for c in inspect(conn).get_columns("ship_orders")}
        revision.downgrade()
        assert not inspect(conn).has_table("ship_desks")
