from datetime import datetime, timezone, timedelta
from importlib.util import spec_from_file_location, module_from_spec
from pathlib import Path
from alembic.migration import MigrationContext
from alembic.operations import Operations
from sqlalchemy import inspect
from app.models import CombatRecording, EveCharacter, EveSystem, EveType, JourneyTracker, JourneyVisit, JourneyShipSegment
from .test_local_scan import env
from .test_commander import live, link, push
from app.api import commander as api

ROOT = "/api/commander/recordings"
START = datetime(2026,1,1,tzinfo=timezone.utc)


def fixture(name):
    return dict(Schema="eqmcom.combat.v1", State="Stopped", IncompleteLastLine=False, IncludesEarlierRows=True,
        StartedUtc=START.isoformat(), SavedUtc=(START+timedelta(minutes=2)).isoformat(),
        Pilot=dict(Listener=name, Start=START.isoformat(), Last=(START+timedelta(seconds=30)).isoformat(),
            Dealt=99999999, Other=[], Damage=[
                dict(Line=i+6,At=(START+timedelta(seconds=s)).isoformat(), Amount=100*(i+1),
                     Outgoing=i!=2,SystemName="Amarr" if i<3 else None) for i,s in enumerate((0,3,9,14))]))


def setup(env):
    env.app.include_router(api.router,prefix="/api")
    pilot=env.db.query(EveCharacter).filter_by(owner_user_id=env.current[0].id).one()
    return pilot, f"/api/commander/characters/{pilot.id}/recordings"


def test_context(env):
    e=env
    pilot,path=setup(e)
    e.db.add_all([EveSystem(system_id=30002187,name="Amarr"),EveType(type_id=15,name="Kestrel")])
    tracker=JourneyTracker(user_id=e.current[0].id,character_id=pilot.id)
    e.db.add(tracker); e.db.flush()
    visit=JourneyVisit(tracker_id=tracker.id,system_id=30000142,first_seen_at=START,last_seen_at=START+timedelta(seconds=3))
    e.db.add(visit); e.db.flush()
    e.db.add(JourneyShipSegment(visit_id=visit.id,ship_type_id=15,first_seen_at=START,last_seen_at=visit.last_seen_at))
    e.db.commit()
    data=fixture(pilot.name)
    saved=e.client.post(path,json=data)
    assert saved.status_code==200,saved.text
    detail=ROOT+"/"+str(saved.json()["id"])
    assert e.client.post(path,json=data).json()["duplicate"]
    assert e.db.query(CombatRecording).count()==1
    assert e.client.patch(detail,json={"activity":"PvE","operation":"Test"}).status_code==200
    assert len(e.client.get(ROOT+"?operation=test&activity=PvE").json()["rows"])==1
    report=e.client.get(detail).json()
    assert report["dealt"]==700 and report["taken"]==300 and report["dps"]==700/15
    assert [(s["system"],s["source"],s["ship"]) for s in report["segments"]]==[
        ("Jita","ESI","Kestrel"),("Amarr","Recorder",None),(None,"Unknown",None)]
    assert report["segments"][0]["dps"]==75 and report["segments"][1]["dps"] is None
    groups=e.client.get(ROOT+"?group=ship").json()["groups"]
    assert {g["label"]:g["dealt"] for g in groups}=={"Kestrel":300,"Unknown":400}
    assert len(e.client.get(ROOT+"?group=system").json()["groups"])==3
    assert e.client.get(ROOT+"?group=pilot").json()["groups"][0]["seconds"]==15
    assert len(e.client.get(detail+"?offset=1").json()["hits"])==3
    visit.last_seen_at=START+timedelta(seconds=10)
    e.db.commit()
    assert e.client.get(detail).json()["hits"][2]["system"]=="Jita"
    data["Pilot"]["Damage"].pop()
    assert e.client.post(path,json=data).status_code==409
    e.current[0]=e.users["admin"]
    assert e.client.get(ROOT).json()["rows"]==[]
    assert e.client.get(detail).status_code==e.client.delete(detail).status_code==404
    assert e.client.post(path,json=data).status_code==404
    e.current[0]=e.users["member"]
    assert e.client.delete(detail).status_code==200
    assert e.client.get(detail).status_code==404


def test_import_v1(env):
    pilot,path=setup(env)
    data=fixture("Other")
    assert env.client.post(path,json=data).status_code==403
    data=fixture(pilot.name)
    data["Pilot"]["Damage"][1]["Amount"]=-5
    assert env.client.post(path,json=data).status_code==422
    data=fixture(pilot.name)
    data["Pilot"]["Damage"][1]["Line"]=6
    assert env.client.post(path,json=data).status_code==422
    data=fixture(pilot.name)
    data["State"]="Interrupted"
    for item in data["Pilot"]["Damage"]:
        del item["SystemName"]
    assert env.client.post(path,json=data).status_code==200
    assert env.client.get(ROOT).json()["rows"][0]["partial"]
    data["State"]="Stopped"
    assert env.client.post(path,json=data).json()["duplicate"]
    assert not env.client.get(ROOT).json()["rows"][0]["partial"]


def test_opt_in(live):
    e=live
    data=fixture(e.pilot.name)
    url="/api/commander/recording"
    assert e.client.post(url,headers=link(e),json=data).status_code==403
    code=e.client.post(e.path+"/pair?archive=true").json()["code"]
    token=link(e,{"Authorization":"Bearer "+code})
    assert e.client.post(url,headers=token,json=data).json()["duplicate"] is False
    assert e.client.post(url,headers=token,json=data).json()["duplicate"]
    assert e.client.post(url,headers=token,json=data|{"State":"Recording"}).status_code==403
    data["Pilot"]["Damage"][1]["Amount"]=555
    assert e.client.post(url,headers=token,json=data).status_code==409
    assert push(e,token,finished=True).status_code==200
    assert e.client.post(url,headers=token,json=data).status_code==401
    e.clock+=1000
    assert len(e.client.get(ROOT).json()["rows"])==1


def test_migration(env):
    path=Path("alembic/versions/0121_combat_history.py")
    spec=spec_from_file_location("history_migration",path)
    mod=module_from_spec(spec)
    spec.loader.exec_module(mod)
    conn=env.db.connection()
    mod.op=Operations(MigrationContext.configure(conn))
    mod.downgrade()
    assert not inspect(conn).has_table("commander_recordings")
    mod.upgrade()
    assert inspect(conn).has_table("commander_recordings")
    spec = spec_from_file_location("haul_migration", Path("alembic/versions/0122_commander_hauling.py"))
    travel = module_from_spec(spec)
    spec.loader.exec_module(travel)
    travel.op = mod.op
    travel.upgrade()
    assert "hauling" in {c["name"] for c in inspect(conn).get_columns("commander_recordings")}
    travel.downgrade()
    assert "haul_summary" not in {c["name"] for c in inspect(conn).get_columns("commander_recordings")}


def haul_fixture(name, combat=False):
    data = fixture(name)
    if not combat:
        data["Pilot"]["Damage"] = []
    def point(second, kind, line=None, origin=None, to=None):
        return dict(At=(START+timedelta(seconds=second)).isoformat(), Kind=kind, Line=line,
                    From=origin, To=to, LegSeconds=50000, Gap=False)
    data["Pilot"]["Last"] = (START+timedelta(seconds=105)).isoformat()
    data["Hauling"] = dict(Jumps=300, TotalSeconds=999, Trips=[
        dict(Events=[point(15,"Undock",10,to="Jita"),point(32,"Jump",11,"Jita","Perimeter"),
                     point(55,"Jump",12,"Perimeter","Urlen"),point(70,"Dock")]),
        dict(Events=[point(80,"Undock"),point(89,"Dock")]),
        dict(Events=[point(90,"Jump",15,"Urlen","Perimeter"),point(105,"Jump",16,"Other","Urlen")])])
    return data


def test_hauling_without_damage(env):
    pilot,path = setup(env)
    data = haul_fixture(pilot.name)
    saved = env.client.post(path,json=data)
    assert saved.status_code == 200, saved.text
    endpoint = ROOT + "/" + str(saved.json()["id"])
    assert env.client.post(path,json=data).json()["duplicate"]
    report = env.client.get(endpoint).json()
    assert report["dps"] is None and report["span"] == 0 and not report["hits"]
    assert report["hauling"]["seconds"] == 64 and report["hauling"]["completed"] == 2
    assert report["hauling"]["trips"] == 3 and report["hauling"]["jumps"] == 4
    first, local, partial = report["trips"]
    assert [e["leg"] for e in first["events"]] == [None,17,23,15]
    assert local["seconds"] == 9 and not local["jumps"] and partial["seconds"] is None
    assert partial["events"][1]["gap"] and partial["events"][1]["leg"] is None
    page = env.client.get(ROOT+"?activity=Hauling").json()
    assert not page["groups"] and page["rows"][0]["hauling"] == report["hauling"]
    assert "trips" not in page["rows"][0]
    data["Hauling"]["Trips"].pop()
    assert env.client.post(path,json=data).status_code == 409
    env.current[0] = env.users["admin"]
    assert env.client.get(endpoint).status_code == 404
    assert env.client.get(ROOT).json()["rows"] == []
    env.current[0] = env.users["member"]
    assert env.client.delete(endpoint).status_code == 200
    assert env.client.get(endpoint).status_code == 404


def test_enrich_existing_damage(env):
    pilot,path = setup(env)
    saved = env.client.post(path,json=fixture(pilot.name)).json()
    data = haul_fixture(pilot.name, True)
    result = env.client.post(path,json=data).json()
    assert result["id"] == saved["id"] and result["hauling_saved"] and not result["duplicate"]
    assert env.client.post(path,json=data).json()["duplicate"]
    page = env.client.get(ROOT).json()
    assert len(page["rows"]) == 1 and page["groups"][0]["seconds"] == 15
    assert page["rows"][0]["dealt"] == 700 and page["rows"][0]["hauling"]["jumps"] == 4


def test_hauling_invalid_rows(env):
    pilot,path = setup(env)
    for change in ({"Line":10},{"At":START.isoformat()},{"From":None},{"To":"<raw>"},{"Kind":"Undock"}):
        data = haul_fixture(pilot.name)
        data["Hauling"]["Trips"][0]["Events"][1].update(change)
        assert env.client.post(path,json=data).status_code == 422
    data = fixture(pilot.name)
    data["Pilot"]["Damage"] = []
    assert env.client.post(path,json=data).status_code == 422


def test_hauling_opt_in_and_reconnect(live):
    e = live
    # Keep this scenario in its own pairing rate-limit window in the shared disposable Redis.
    e.clock += 86400
    data = haul_fixture(e.pilot.name)
    url = "/api/commander/recording"
    assert e.client.post(e.path+"/pair?hauling=true").status_code == 422
    code = e.client.post(e.path+"/pair?archive=true").json()["code"]
    token = link(e,{"Authorization":"Bearer "+code})
    assert e.client.post(url,headers=token,json=data).status_code == 403
    code = e.client.post(e.path+"/pair?archive=true&hauling=true&remember_days=7").json()["code"]
    creds = e.client.post("/api/commander/exchange",headers={"Authorization":"Bearer "+code,"X-EQM-Device":"1"},
                          json={"listener":e.pilot.name}).json()
    assert creds["hauling"] and e.client.get(e.path).json()["hauling"]
    token = e.client.post("/api/commander/resume",headers={"Authorization":"Bearer "+creds["device_token"]},
                          json={"listener":e.pilot.name}).json()
    assert token["hauling"]
    headers = {"Authorization":"Bearer "+token["token"]}
    assert e.client.post(url,headers=headers,json=data).json()["hauling_saved"]
    assert e.client.post(url,headers=headers,json=data).json()["duplicate"]
