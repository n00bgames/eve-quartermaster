from datetime import datetime, timezone
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path

import pytest
from alembic.migration import MigrationContext
from alembic.operations import Operations
from sqlalchemy import create_engine, inspect, select

from app.api import manufacturing, ship_orders
from app.models import EsiToken, IndustryActivity, IndustryActivityInput, ResearchProject, UserSectionPermission, ShipOrder
from app.models.enums import ActivityKind
from tests.test_industry_inventory import env, stock

BASE = "/api/ship-orders"


@pytest.fixture
def desk(stock):
    s = stock
    s.env.app.include_router(ship_orders.router, prefix="/api")
    s.env.app.include_router(manufacturing.router, prefix="/api")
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


def test_private_job_and_link_lifecycle(desk):
    s = desk
    order = submit(s)
    other = submit(s)
    path = BASE+f"/{order}"
    ledger = "/api/manufacturing/jobs"
    def share(action, revision):
        return s.c.post(path+"/tracking/"+action, json={"revision":revision})
    def track(token):
        return s.c.post(BASE+"/public/tracking", json={"token":token})
    assert share("create", 1).status_code == 409
    assert track(s.token).status_code == 404
    plan = dict(rootME=10, rootTE=10, componentME=0, componentTE=0, modes={}, efficiencies={},
                times={}, copies={}, selected=[], destination="", manual=[])
    def save(revision):
        return s.c.put(path+"/plan", json={"revision":revision, "plan":plan})
    assert save(1).status_code == 422
    plan["manual"] = [dict(product=638,output=1,inputs=[dict(id=34,quantity=15)])]
    result = save(1).json()
    job = result["job"]
    assert job["token"] is None and result["revision"] == 2
    assert s.c.get(ledger).json()["jobs"][0]["items"][0]["quantity"] == 27
    assert share("create",1).status_code == 409
    token = share("create",2).json()["job"]["token"]
    assert token != s.token and len(token) == 43
    assert s.c.post(BASE+"/public/catalog",json={"token":token}).status_code == 404
    assert s.c.post(BASE+f"/{other}/tracking/create",json={"revision":1}).status_code == 409
    plan["copies"] = {"638":[dict(runs=1,me=10,te=2),dict(runs=1,me=10,te=2)]}
    assert save(3).json()["job"] == {"id":job["id"],"token":token,"project_count":0}
    jobs = s.c.get(ledger).json()["jobs"]
    assert len(jobs) == 1 and jobs[0]["items"][0]["quantity"] == 28
    assert jobs[0]["ship_order_id"] == order and token not in str(jobs)
    entry = ledger+f"/{job['id']}"
    assert s.c.delete(entry).status_code == 409
    assert s.c.post(entry+"/start",json={"date_started":"2026-12-31","time_started":"18:20"}).status_code == 200
    reference = s.c.get(BASE+"/jobs").json()[0]["reference"]
    s.env.current[0] = None
    public = track(token)
    assert public.json() == dict(reference=reference,requester="Sample Pilot",hull="Raven",quantity=2,status="building")
    assert "no-store" in public.headers["cache-control"]
    assert s.c.get(BASE+"/jobs").status_code == share("revoke",5).status_code == 401
    s.env.current[0] = s.env.users["admin"]
    assert s.c.get(BASE+"/jobs").json() == []
    assert s.c.get(ledger).json()["jobs"] == []
    assert s.c.get(ledger+f"/pdf?job_id={job['id']}").status_code == 404
    assert s.c.delete(entry).status_code == s.c.patch(entry,json={"status":"completed"}).status_code == 404
    assert s.c.post(entry+"/start",json={}).status_code == 404
    assert share("rotate",5).status_code == 404
    s.env.current[0] = s.env.users["member"]
    assert s.c.patch(entry,json={"status":"completed"}).status_code == 200
    assert track(token).json()["status"] == "ready"
    assert s.c.put(path+"/status",json={"revision":6,"status":"delivered"}).status_code == 200
    assert s.c.patch(entry,json={"status":"running"}).status_code == 409
    assert s.c.post(BASE+"/link/pause").status_code == 200
    new = share("rotate",7).json()["job"]["token"]
    assert track(token).status_code == 404 and track(new).json()["status"] == "delivered"
    assert share("revoke",8).status_code == 200
    assert track(new).status_code == 404 and s.c.get(BASE+"/jobs").json() == []
    assert s.c.put(path+"/status",json={"revision":9,"status":"queued"}).status_code == 200
    assert s.c.get(ledger).json()["jobs"][0]["status"] == "draft"
    token = share("create",10).json()["job"]["token"]
    s.db.add(UserSectionPermission(user_id=s.env.users["member"].id,section="industry",can_view=False))
    s.db.commit()
    assert track(token).status_code == 404
    assert s.c.get(ledger).json()["jobs"] == []


def test_resave_legacy_order(desk):
    s = desk
    order = submit(s)
    row = s.db.get(ShipOrder, order)
    original = dict(rootME=3,rootTE=8,componentME=4,componentTE=10,modes={},efficiencies={},times={},
        copies={},selected=["stock"],destination="stock",
        manual=[dict(product=638,blueprint_id=None,output=1,seconds=300,inputs=[dict(id=34,quantity=12)])])
    row.plan, row.revision = original, 2
    s.db.commit()
    path = BASE+f"/{order}/plan"
    current = s.c.get(path).json()
    assert current["order"]["job"] is None
    linked = s.c.put(path, json={"revision":2,"plan":current["plan"]}).json()
    assert linked["job"]["id"] and linked["job"]["token"] is None
    assert s.c.get(path).json()["plan"] == original
    assert row.status == "queued" and row.position == 1


def test_explicit_project_access(desk):
    s = desk
    order = submit(s)
    path = BASE+f"/{order}"
    plan = dict(rootME=10,rootTE=0,componentME=0,componentTE=0,modes={},efficiencies={},times={},
                copies={},selected=[],destination="",manual=[dict(product=638,output=1,inputs=[dict(id=34,quantity=12)])])
    assert s.c.put(path+"/plan",json={"revision":1,"plan":plan}).status_code == 200
    token = s.c.post(path+"/tracking/create",json={"revision":2}).json()["job"]["token"]
    def public():
        return s.c.post(BASE+"/public/tracking",json={"token":token}).json()
    def choose(rev,*ids):
        return s.c.put(path+"/projects",json={"ids":ids,"revision":rev})
    def choices():
        return s.c.get(path+"/projects")
    assert "projects" not in public()
    grant = s.db.scalar(select(EsiToken).where(EsiToken.character_id==s.char.id))
    grant.scopes += " esi-industry.read_character_jobs.v1"
    project = s.db.scalar(select(ResearchProject).where(ResearchProject.job_id==73001))
    for number,owner in [(73002,s.char.id),(73003,s.other.character_id)]:
        s.db.add(ResearchProject(job_id=number,character_id=owner,activity_id=1,
            status="active",runs=4,product_type_id=1000,last_synced_at=project.last_synced_at))
    s.db.commit()
    assert {p["id"] for p in choices().json()["jobs"]} == {"73001","73002"}
    assert choose(3,"73003").status_code == choose(3,"73001","73001").status_code == 422
    assert choose(3,"73001").json()["job"]["project_count"] == 1
    assert choose(3,"73002").status_code == 409
    item, = public()["projects"]
    assert set(item) == {"product","activity","runs","status","end","synced"}
    assert item["product"]=="Raven" and item["runs"]==2
    s.env.current[0] = None
    assert choices().status_code == choose(4,"73001").status_code == 401
    assert public()["projects"] == [item]
    s.env.current[0] = s.env.users["admin"]
    assert choices().status_code == choose(4,"73001").status_code == 404
    s.env.current[0] = s.env.users["member"]
    project.status="delivered"
    s.db.commit()
    assert public()["projects"][0]["status"] == "delivered"
    grant.revoked_at = project.last_synced_at
    s.db.commit()
    assert "projects" not in public() and choices().json()["unavailable"] == 1
    assert choose(4).status_code == 200
    grant.revoked_at = None
    s.db.commit()
    assert "projects" not in public()


def test_component_checklist_on_existing_link(desk):
    s = desk
    path = BASE+f"/{submit(s)}"
    other = BASE+f"/{submit(s)}"
    url = path+"/components"
    plan = dict(rootME=0,rootTE=0,componentME=0,componentTE=0,modes={},efficiencies={},times={},
                copies={},selected=[],destination="",manual=[dict(product=638,output=1,
                inputs=[dict(id=34,quantity=20),dict(id=1001,quantity=2)])])
    def save(rev):
        assert s.c.put(path+"/plan",json={"revision":rev,"plan":plan}).status_code == 200
    def check(rev, **payload):
        return s.c.put(url,json={"revision":rev,**payload})
    assert s.c.get(url).status_code == 409
    save(1)
    token = s.c.post(path+"/tracking/create",json={"revision":2}).json()["job"]["token"]
    def public():
        return s.c.post(BASE+"/public/tracking",json={"token":token})
    assert "components" not in public().json()
    assert s.c.get(url).json()["visible"] is None
    assert check(3,type_id=34,complete=True,completed_at="2026-01-01").status_code == 422
    assert check(3,type_id=638,complete=True).status_code == 404
    assert check(3,type_id=34,complete="false").status_code == 422
    before = datetime.now(timezone.utc)
    first = check(3,type_id=34,complete=True).json()
    stamp = first["components"][1]["completed_at"]
    assert before <= datetime.fromisoformat(stamp) <= datetime.now(timezone.utc)
    assert first["visible"] and first["revision"]==4
    assert check(3,type_id=1001,complete=True).status_code == 409
    s.env.current[0] = None
    assert public().json()["components"] == [
        dict(name="Antimatter Charge",quantity=4,completed_at=None),
        dict(name="Tritanium",quantity=40,completed_at=stamp)]
    assert public().json()["status"] == "queued" and "projects" not in public().json()
    assert s.c.get(url).status_code == check(4,visible=False).status_code == 401
    s.env.current[0] = s.env.users["admin"]
    assert s.c.get(url).status_code == check(4,type_id=34,complete=False).status_code == 404
    s.env.current[0] = s.env.users["member"]
    assert check(4,type_id=34,complete=True).json()["components"][1]["completed_at"] == stamp
    assert check(5,type_id=1001,complete=True).status_code == 200
    assert all(i["completed_at"] for i in public().json()["components"])
    plan["manual"][0]["inputs"][1]["quantity"] = 4
    save(6)
    updated = public().json()["components"]
    assert updated[0]["quantity"]==8 and updated[0]["completed_at"] is None
    assert updated[1]["completed_at"] == stamp
    assert check(7,type_id=34,complete=False).status_code == 200
    assert all(i["completed_at"] is None for i in public().json()["components"])
    assert check(8,visible=False).status_code == 200
    assert check(9,type_id=34,complete=True).status_code == 200
    assert "components" not in public().json()
    assert check(10,visible=True).status_code == 200
    assert public().json()["components"][1]["completed_at"]
    assert s.c.put(other+"/plan",json={"revision":1,"plan":plan}).status_code==200
    assert all(not i["completed_at"] for i in s.c.get(other+"/components").json()["components"])
    assert s.c.post(path+"/tracking/revoke",json={"revision":11}).status_code==200
    assert public().status_code == 404


def test_job_migration():
    spec=spec_from_file_location("jobs",Path(__file__).parents[1]/"alembic/versions/0128_ship_jobs.py")
    revision=module_from_spec(spec)
    spec.loader.exec_module(revision)
    with create_engine("sqlite://").begin() as conn:
        conn.exec_driver_sql("CREATE TABLE ship_orders (id INTEGER PRIMARY KEY)")
        conn.exec_driver_sql("CREATE TABLE manufacturing_jobs (id INTEGER PRIMARY KEY)")
        conn.exec_driver_sql("INSERT INTO manufacturing_jobs VALUES (7)")
        revision.op=Operations(MigrationContext.configure(conn))
        revision.upgrade()
        assert conn.exec_driver_sql("SELECT * FROM manufacturing_jobs").one() == (7,None,None)
        assert len(inspect(conn).get_unique_constraints("manufacturing_jobs")) == 2
        revision.downgrade()
        assert conn.exec_driver_sql("SELECT * FROM manufacturing_jobs").one() == (7,)


def test_split_builds_and_customer_invoice(desk):
    s = desk
    path = BASE+f"/{submit(s)}"
    base = dict(rootME=0,rootTE=0,componentME=0,componentTE=0,modes={},efficiencies={},times={},copies={})
    second = dict(base, copies={"638":[dict(runs=1,me=10,te=20,source=44)]}, modes={"1001":"buy"})
    plan = dict(base,selected=[],destination="",other_builds=[second],manual=[
        dict(product=638,output=1,inputs=[dict(id=34,quantity=20),dict(id=1001,quantity=2)]),
        dict(product=1001,output=1,inputs=[dict(id=34,quantity=4)])])
    draft = dict(prices={"34":dict(price="4.15",source="Private source"),"1001":dict(price="100")},
                 charges=[dict(label="Labor",amount="9.99"), dict(label="Private note",amount="")])
    def save(rev, **extra):
        return s.c.put(path+"/plan",json=dict(revision=rev,plan=plan,invoice=draft,**extra))
    def change(rev, **extra):
        return s.c.put(path+"/components",json=dict(revision=rev,**extra))
    plan["other_builds"].append(second)
    assert save(1).status_code == 422
    plan["other_builds"].pop()
    plan["copies"] = second["copies"]
    assert save(1).status_code == 422
    plan["copies"] = {}
    assert save(1).status_code == 200
    token = s.c.post(path+"/tracking/create",json={"revision":2}).json()["job"]["token"]
    def public():
        return s.c.post(BASE+"/public/tracking",json={"token":token}).json()
    assert "invoice" not in public() and len(public()["hulls"]) == 2
    assert change(3,type_id=34,complete=True).status_code == 404
    assert change(3,hull_number=3,stage="ready").status_code == 404
    assert change(3,hull_number=1,stage="ready").status_code == 200
    assert change(4,hull_number=1,type_id=34,complete=True).status_code == 200
    assert save(5,publish_quantities={"34":46}).status_code == 409
    q = {"34":46,"1001":2}
    for amount in ("","-1","1e3","12.345"):
        draft["prices"]["34"]["price"] = amount
        assert save(5,publish_quantities=q).status_code == 422
    draft["prices"]["34"]["price"] = "4.15"
    assert save(5,publish_quantities=q).status_code == 200
    first = public()
    assert [h["stage"] for h in first["hulls"]] == ["ready","queued"]
    assert first["hulls"][0]["updated"] and not first["hulls"][1]["updated"]
    done = [c for c in first["components"] if c["completed_at"]]
    assert len(done) == 1 and done[0]["hull_number"] == 1 and done[0]["quantity"] == 20
    invoice = first["invoice"]
    assert invoice["hull_totals"] == ["11620","27470"]
    assert invoice["materials"] == "39090" and invoice["total"] == "40089"
    assert invoice["builds"][0]["total"] == "3320"
    assert "Private" not in str(first) and "copies" not in str(first)
    draft["charges"][0]["amount"] = "99999"
    assert save(6).status_code == 200
    assert public()["invoice"] == invoice
    assert s.c.get(path+"/plan").json()["invoice"]["charges"][0]["amount"] == "99999"
    hide = path+"/invoice/hide"
    s.env.current[0] = None
    assert public()["invoice"] == invoice
    assert s.c.put(hide,json={"revision":7}).status_code == 401
    s.env.current[0] = s.env.users["admin"]
    assert s.c.put(hide,json={"revision":7}).status_code == 404
    s.env.current[0] = s.env.users["member"]
    assert s.c.put(hide,json={"revision":6}).status_code == 409
    assert s.c.put(hide,json={"revision":7}).status_code == 200
    assert "invoice" not in public()
    assert change(8,visible=False).status_code == 200
    assert "components" not in public() and public()["hulls"] == first["hulls"]


def test_invoice_on_hand_reconciles_stock_and_freezes_the_split(desk):
    s = desk
    path = BASE+f"/{submit(s)}"
    station = f"s:{s.station.id}"
    plan = dict(rootME=0,rootTE=0,componentME=0,componentTE=0,modes={},efficiencies={},times={},copies={},
                selected=[station],destination=station,manual=[
                    dict(product=638,output=1,inputs=[dict(id=34,quantity=60),dict(id=1001,quantity=30)]),
                    dict(product=1001,output=1,inputs=[dict(id=34,quantity=4)])])
    draft = dict(prices={"34":dict(price="4.15"),"1001":dict(price="100")},charges=[])
    def share(rev, trit):
        return s.c.put(path+"/plan",json=dict(revision=rev,plan=plan,invoice=draft,
            publish_quantities={"34":160,"1001":50}, publish_stock={"34":trit,"1001":50}))
    assert share(1,99).status_code == 409
    res = share(1,100)
    assert res.status_code == 200, res.text
    token = s.c.post(path+"/tracking/create",json={"revision":2}).json()["job"]["token"]
    def public():
        return s.c.post(BASE+"/public/tracking",json={"token":token}).json()["invoice"]
    original = public()
    assert original["total"] == "566400"
    assert original["lines"] == [
        dict(name="Antimatter Charge",quantity=50,on_hand=50,unit="10000",total="500000"),
        dict(name="Tritanium",quantity=160,on_hand=100,unit="415",total="66400")]
    assert original["builds"][0]["quantity"] == 10
    assert station not in str(original) and s.station.name not in str(original)
    s.assets["mineral"].quantity = 500
    s.db.commit()
    assert share(3,100).status_code == 409
    assert public() == original
    assert share(3,160).status_code == 200
    assert public()["lines"][1]["on_hand"] == 160
    assert public()["total"] == original["total"]


def test_invoice_market_override_and_independent_acquisition_costs(desk):
    s = desk
    path = BASE+f"/{submit(s)}"
    plan = dict(rootME=0,rootTE=0,componentME=0,componentTE=0,modes={},efficiencies={},times={},copies={},
                selected=[f"s:{s.station.id}"],destination="",manual=[
                    dict(product=638,output=1,inputs=[dict(id=34,quantity=70)])])
    rate = dict(price="",market="4.15",source="Jita 4-4 · sell",stock_cost="2",purchase_cost="3.75")
    def share(rev):
        return s.c.put(path+"/plan",json=dict(revision=rev,plan=plan,invoice=dict(prices={"34":rate},charges=[]),
            publish_quantities={"34":140},publish_stock={"34":100}))
    for field in ("price","market","stock_cost","purchase_cost"):
        previous = rate[field]
        rate[field] = "-1"
        assert share(1).status_code == 422
        rate[field] = previous
    first = share(1).json()["shared"]
    assert first["total"] == "58100"
    assert first["lines"][0]["benchmark"] == "Jita 4-4 · sell"
    rate.update(price="0",source="Private source")
    assert share(2).json()["shared"]["total"] == "0"
    rate.update(price="4")
    shared = share(3).json()["shared"]
    assert shared["total"] == "56000"
    assert shared["lines"][0] == dict(name="Tritanium",quantity=140,on_hand=100,unit="400",
        total="56000",market="415",stock_cost="200",purchase_cost="375")
    assert shared["actual"]["stock"] == "20000"
    assert s.c.get(path+"/plan").json()["invoice"]["prices"]["34"] == rate
    token = s.c.post(path+"/tracking/create",json={"revision":4}).json()["job"]["token"]
    receipt = s.c.post(path+"/purchases",json=dict(revision=5,entries=[dict(index=0,quantity=40,paid="150.01")]))
    assert receipt.status_code == 200
    invoice = s.c.post(BASE+"/public/tracking",json={"token":token}).json()["invoice"]
    assert invoice["actual"]["total"] == "35001" and invoice["total"] == "56000"
    assert invoice["lines"] == shared["lines"] and "Private source" not in str(invoice)


def test_purchase_proof_totals_and_access(desk):
    import base64
    from io import BytesIO
    from PIL import Image
    s = desk
    path = BASE+f"/{submit(s)}"
    other = BASE+f"/{submit(s)}"
    plan = dict(rootME=0,rootTE=0,componentME=0,componentTE=0,modes={},efficiencies={},times={},copies={},
                selected=[f"s:{s.station.id}"],destination="",manual=[
                    dict(product=638,output=1,inputs=[dict(id=34,quantity=70)])])
    draft = dict(prices={"34":dict(price="4.15")},charges=[dict(label="Labor",amount="30.05")])
    def share(url,rev):
        return s.c.put(url+"/plan",json=dict(revision=rev,plan=plan,invoice=draft,
            publish_quantities={"34":140},publish_stock={"34":100}))
    def link(url):
        assert share(url,1).status_code == 200
        return s.c.post(url+"/tracking/create",json={"revision":2}).json()["job"]["token"]
    token, wrong = link(path), link(other)
    def public():
        return s.c.post(BASE+"/public/tracking",json={"token":token}).json()
    def add(rev,qty,paid,image=None):
        return s.c.post(path+"/purchases",json=dict(revision=rev,image=image,
            entries=[dict(index=0,quantity=qty,paid=paid)]))
    image = BytesIO()
    Image.new("RGB",(64,24),"green").save(image,"PNG")
    png = base64.b64encode(image.getvalue()).decode()
    assert add(3,10,"40","not_an_image").status_code == 422
    assert add(3,41,"40").status_code == 422
    assert add(3,1,"-10").status_code == 422
    first = add(3,10,"40.01",png).json()["shared"]
    assert first["total"] == "61105" and first == public()["invoice"]
    actual = first["actual"]
    assert actual["stock"] == "41500" and actual["extras"] == "3005"
    assert actual["total"] == "48506" and not actual["complete"]
    assert "data_url" not in str(first) and "image_hash" not in str(first)
    key = actual["receipts"][0]["id"]
    def proof(value):
        return s.c.post(BASE+f"/public/purchases/{key}/image",json={"token":value})
    assert proof(wrong).status_code == 404
    assert proof(token).headers["cache-control"] == "private, no-store"
    assert proof(token).json()["data_url"].startswith("data:image/webp;base64,")
    assert add(3,1,"1").status_code == 409
    assert add(4,1,"1",png).status_code == 409
    assert add(4,31,"10").status_code == 422
    assert share(path,3).status_code == 409
    assert add(4,30,"140.55").status_code == 200
    final = public()["invoice"]
    assert final["actual"]["complete"] and final["actual"]["total"] == "62561"
    assert final["total"] == first["total"]
    assert s.c.put(path+"/invoice/hide",json={"revision":5}).status_code == 200
    assert "invoice" not in public() and proof(token).status_code == 404
    assert s.c.get(path+f"/purchases/{key}/image").status_code == 200
    assert s.c.put(path+"/invoice/show",json={"revision":6}).status_code == 200
    assert public()["invoice"]["actual"] == final["actual"]
    assert s.c.post(path+"/tracking/rotate",json={"revision":7}).status_code == 200
    assert proof(token).status_code == 404
    s.env.current[0] = s.env.users["admin"]
    assert s.c.get(path+f"/purchases/{key}/image").status_code == 404
    assert add(8,1,"2").status_code == 404
    s.env.current[0] = s.env.users["member"]
    removed = s.c.request("DELETE",path+f"/purchases/{key}",json={"revision":8}).json()["shared"]
    assert not removed["actual"]["complete"] and removed["actual"]["total"] == "58560"
    assert s.c.get(path+f"/purchases/{key}/image").status_code == 404


def test_revise_estimate_with_new_stock_and_reordered_receipts(desk):
    s = desk
    path = BASE+f"/{submit(s)}"
    inputs = [dict(id=34,quantity=70)]
    plan = dict(rootME=0,rootTE=0,componentME=0,componentTE=0,modes={},efficiencies={},times={},copies={},
                selected=[f"s:{s.station.id}"],destination="",manual=[dict(product=638,output=1,inputs=inputs)])
    draft = dict(prices={"34":dict(price="4.15",stock_cost="3")},charges=[])
    def share(rev, quantities, stock):
        return s.c.put(path+"/plan",json=dict(revision=rev,plan=plan,invoice=draft,
            publish_quantities=quantities,publish_stock=stock))
    assert share(1,{"34":140},{"34":100}).status_code == 200
    token = s.c.post(path+"/tracking/create",json={"revision":2}).json()["job"]["token"]
    def public():
        return s.c.post(BASE+"/public/tracking",json={"token":token}).json()
    for rev,qty in [(3,10),(4,30)]:
        assert s.c.post(path+"/purchases",json=dict(revision=rev,entries=[
            dict(index=0,quantity=qty,paid=str(4*qty))])).status_code == 200
    before = public()["invoice"]
    assert before["actual"]["complete"]
    # A smaller recipe would lose recorded purchases. Refuse it atomically.
    inputs[0]["quantity"] = 19
    bad = share(5,{"34":38},{"34":38})
    assert bad.status_code == 409 and "40 units of Tritanium" in bad.json()["detail"]
    assert public()["invoice"] == before
    assert s.c.get(path+"/plan").json()["plan"]["manual"][0]["inputs"][0]["quantity"] == 70
    # Receipts must follow Tritanium after a new material sorts ahead of it.
    inputs[0]["quantity"] = 75
    inputs.append(dict(id=1001,quantity=30))
    plan["modes"]["1001"] = "buy"
    draft["prices"]["34"]["price"] = "4"
    draft["prices"]["1001"] = dict(price="2")
    draft["charges"] = [dict(label="Labor",amount="10")]
    s.assets["mineral"].quantity = 130
    s.db.commit()
    quantities = {"34":150,"1001":60}
    assert share(5,quantities,{"34":100,"1001":50}).status_code == 409
    assert s.c.put(path+"/invoice/hide",json={"revision":5}).status_code == 200
    changed = share(6,quantities,{"34":130,"1001":50})
    assert changed.status_code == 200, changed.text
    shared = changed.json()["shared"]
    assert shared["hidden"] and "invoice" not in public()
    assert shared["total"] == "73000" and shared["lines"][1]["on_hand"] == 110
    actual = shared["actual"]
    assert actual["purchased"] == "16000" and actual["stock"] == "43000" and actual["total"] == "60000"
    assert actual["lines"][1] == dict(index=1,required=40,bought=40,paid="16000")
    for receipt,prior in zip(actual["receipts"],before["actual"]["receipts"],strict=True):
        assert receipt == {**prior,"lines":[{**prior["lines"][0],"index":1}]}
    assert s.c.put(path+"/invoice/show",json={"revision":7}).status_code == 200
    assert public()["invoice"]["actual"] == actual
    assert s.c.post(path+"/purchases",json=dict(revision=8,entries=[
        dict(index=0,quantity=10,paid="20")])).json()["shared"]["actual"]["complete"]


def test_price_revision_keeps_quoted_inputs_and_extra_receipt_proof(desk):
    import base64
    from io import BytesIO
    from PIL import Image
    s = desk
    path = BASE+f"/{submit(s)}"
    plan = dict(rootME=0,rootTE=0,componentME=0,componentTE=0,modes={},efficiencies={},times={},copies={},
                selected=[],destination="",manual=[dict(product=638,output=1,inputs=[dict(id=34,quantity=135)])])
    draft = dict(prices={"34":dict(price="4")},charges=[])
    def share(rev, quantity, keep):
        return s.c.put(path+"/plan",json=dict(revision=rev,plan=plan,invoice=draft,
            publish_quantities={"34":quantity},publish_stock={},keep_quoted_materials=keep))
    assert share(1,270,True).status_code == 409
    assert share(1,270,False).status_code == 200
    token = s.c.post(path+"/tracking/create",json={"revision":2}).json()["job"]["token"]
    def public():
        return s.c.post(BASE+"/public/tracking",json={"token":token}).json()["invoice"]
    def purchase(rev, entries, image=None):
        return s.c.post(path+"/purchases",json=dict(revision=rev,entries=entries,image=image))
    assert purchase(3,[]).status_code == 422
    assert purchase(3,[dict(name="  ",quantity=1,paid="1")]).status_code == 422
    assert purchase(3,[dict(name="fee",index=0,quantity=1,paid="1")]).status_code == 422
    assert purchase(3,[dict(name=" tritanium ",quantity=270,paid="1000"),
        dict(name="Test item",quantity=1,paid="2.75")]).status_code == 200
    assert purchase(4,[dict(name="TRITANIUM",quantity=1,paid="1")]).status_code == 422
    proof = BytesIO()
    Image.new("RGB",(64,24),"green").save(proof,"PNG")
    png = base64.b64encode(proof.getvalue()).decode()
    assert purchase(4,[],png).status_code == 200
    before = public()
    actual = before["actual"]
    assert actual["total"] == "100275" and actual["complete"] and actual["unquoted"] == "275"
    assert actual["receipts"][0]["other"][0]["name"] == "Test item"
    assert actual["receipts"][1]["image"] and not actual["receipts"][1]["lines"]
    assert purchase(5,[],png).status_code == 409
    # A revised plan can no longer account for all purchased inputs.
    plan["manual"][0]["inputs"][0]["quantity"] = 10
    draft["prices"]["34"]["price"] = "4.10"
    assert share(5,20,False).status_code == 409
    assert share(5,20,True).status_code == 409
    assert public() == before
    assert share(5,270,True).status_code == 200
    after = public()
    assert after["total"] == "110700" and after["actual"] == actual
    assert after["lines"][0]["quantity"] == 270 and after["lines"][0]["on_hand"] == 0
    assert share(5,270,True).status_code == 409


def test_unquoted_receipt_is_reconciled_when_material_is_added(monkeypatch):
    from types import SimpleNamespace
    from app.services import ship_purchases
    proof = SimpleNamespace(id="proof", lines=[])
    extra = SimpleNamespace(id="extra", lines=[dict(name="Demo   Part", quantity=4, paid="12345")])
    monkeypatch.setattr(ship_purchases, "records", lambda *_: [proof,extra])
    job = SimpleNamespace(customer_invoice=dict(lines=[]))
    estimate = dict(lines=[dict(name="Demo Part",quantity=5,on_hand=5)])
    ship_purchases.revise(None,job,estimate)
    assert estimate["lines"][0]["on_hand"] == 1
    assert extra.lines == [dict(index=0,quantity=4,paid="12345")]
    assert proof.lines == []


def test_split_keeps_matching_batch_checks(desk):
    s = desk
    path = BASE+f"/{submit(s)}"
    build = dict(rootME=0,rootTE=0,componentME=0,componentTE=0,modes={},efficiencies={},times={},copies={})
    plan = dict(build,selected=[],destination="",manual=[dict(product=638,output=1,
        inputs=[dict(id=34,quantity=20),dict(id=1001,quantity=2)])])
    def save(rev):
        return s.c.put(path+"/plan",json=dict(revision=rev,plan=plan))
    assert save(1).status_code == 200
    stamp = s.c.put(path+"/components",json=dict(revision=2,type_id=34,complete=True)).json()["components"][1]["completed_at"]
    plan["other_builds"] = [build]
    assert save(3).status_code == 200
    parts = s.c.get(path+"/components").json()["components"]
    assert stamp and [p["completed_at"] for p in parts if p["type_id"] == 34] == [stamp,stamp]
    del plan["other_builds"]
    assert save(4).status_code == 409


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
