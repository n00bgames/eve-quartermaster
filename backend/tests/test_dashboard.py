from sqlalchemy import select

from app.api import dashboard
from app.models.commander_dashboard import DashboardFrame
from .test_commander import env, live

ROOT = "/api/commander/dashboard"


def connect(e):
    e.app.include_router(dashboard.router,prefix="/api")
    code = e.client.post(ROOT+"/pair").json()["code"]
    auth = {"Authorization":"Bearer "+code}
    grant = e.client.post(ROOT+"/exchange",headers=auth)
    assert grant.status_code == 200, grant.text
    assert e.client.post(ROOT+"/exchange",headers=auth).status_code == 401
    return {"Authorization":"Bearer "+grant.json()["token"]}


def frame():
    recorder = dict(Slot=1,Pilot="Scout",State="Recording",Dealt=90,Taken=20,OutgoingHits=2,
                    IncomingHits=1,LargestOutgoing=50,LargestIncoming=20,Unclassified=0,CombatSeconds=12,Hauling=None)
    haul = dict(Completed=1,Trips=2,Jumps=4,TotalSeconds=84,Last="Jump",Origin="A",Destination="B",Elapsed=18,Gap=False)
    client = dict(Slot=1,State="Focused",Resident=2000,Private=3400,Cpu=2.3,Video=700,Shared=45,Faults=11,PrivateResident=1800)
    resource = dict(Schema="eqmcom.resources.v1",Utc="2026-12-29T11:00:00Z",Ram=98000,Available=45000,Commit=60000,
                    Limit=120000,Video=8000,Shared=230,PagesIn=None,PagesOut=None,Commander=102,Clients=[client])
    miner = dict(Pilot="Miner",Role="Lasers",Units=400,BonusUnits=10,Cycles=8,Recent=1,Warning=False,
                 Ores={"Ore":400},Lasers=dict(UpSeconds=80,DownSeconds=20,AllOffSeconds=2,CycleSeconds=20,Learned=True,UptimePercent=80))
    return dict(Sequence=1,Finished=False,Recorders=[recorder,recorder|dict(Slot=2,Pilot="Freighter",Hauling=haul)],
                Resource=resource,Manual=dict(ActiveSeconds=100,SharedPauseSeconds=20,UnknownSeconds=0,ExcludedSeconds=0,
                    Pilots=[dict(Pilot="Test",TrackedSeconds=100,IdleSeconds=10,UnknownSeconds=0,LaserSeconds=200,IdleLaserSeconds=21)]),
                Mining=dict(Running=True,ActiveSeconds=50,Pilots=[miner]),
                Counters=[dict(Label="Gauge A",Context="Transient",Value=67)])


def test_simultaneous(live):
    e=live
    auth=connect(e)
    body=frame()
    def post(**kwargs):
        return e.client.post(ROOT+"/sample",headers=auth,json=body|kwargs)
    rate = dict(VolumeM3=4000,ActiveSeconds=40,SessionSeconds=50,ActiveM3PerSecond=100,SessionM3PerSecond=80)
    rates = dict(Total=rate,ByOre={"Ore":rate})
    miner = body["Mining"]["Pilots"][0]
    miner["Rates"] = rates
    body["Mining"]["Rates"] = rates
    assert post().json()=={"ack":1}
    res=e.client.get(ROOT)
    assert "no-store" in res.headers["Cache-Control"]
    result=res.json()
    assert result["session"]["state"]=="live" and result["counters"]==body["Counters"]
    assert len(result["frame"]["Recorders"])==2 and result["frame"]["Mining"]["Pilots"][0]["Cycles"]==8
    assert result["frame"]["Mining"]["Pilots"][0]["Rates"] == rates
    sid=result["session"]["id"]
    path=f"{ROOT}/sessions/{sid}"
    assert post().status_code==409
    assert post(Sequence=2).status_code==429
    assert post(Sequence=2,RawLog="bad").status_code==422
    for invalid in [rates|dict(ByOre={}), rates|dict(Total=rate|dict(SessionM3PerSecond=4000))]:
        bad = body["Mining"]|dict(Pilots=[miner|dict(Rates=invalid)])
        assert post(Sequence=2,Mining=bad).status_code==422
    assert post(Sequence=2,Manual=body["Manual"]|{"Notes":"private"}).status_code==422
    assert post(Sequence=2,Counters=[{"Label":"A","Value":2,"Context":None,"Roster":[]}]).status_code==422
    assert "Transient" not in str(e.db.scalar(select(DashboardFrame)).payload)
    e.clock+=21
    assert e.client.get(ROOT).json()["session"]["state"]=="stale"
    assert not e.client.get(ROOT).json()["counters"]
    assert post(Sequence=2,Mining=None).status_code==200
    assert e.client.delete(path).status_code==409
    assert post(Sequence=3,Finished=True).status_code==200
    assert post(Sequence=4).status_code==401
    saved=e.client.get(path+"?after=1").json()
    assert saved["frames"][-1]["data"]["Mining"]["Pilots"][0]["Rates"] == rates
    assert saved["frames"][-1]["data"]["Mining"]["Rates"] == rates
    assert len(saved["frames"])==2 and "Transient" not in str(saved)
    assert saved["frames"][0]["data"]["Resource"]["Clients"][0]["Resident"]==2000
    assert e.client.delete(path).status_code==200
    assert not e.client.get(ROOT+"/sessions").json()


def test_isolation(live):
    e=live
    auth=connect(e)
    path=ROOT+"/sessions/"+str(e.client.get(ROOT).json()["session"]["id"])
    assert e.client.post(ROOT+"/sample",headers={"Authorization":"Bearer eqmu_1_1_"+"x"*43},json=frame()).status_code==401
    owner=e.current[0]
    e.current[0]=e.users["other"]
    assert e.client.get(path).status_code in (403,404)
    assert e.client.delete(path).status_code in (403,404)
    e.current[0]=owner
    assert e.client.post(path+"/disconnect").status_code==200
    assert e.client.post(ROOT+"/sample",headers=auth,json=frame()).status_code==401


def test_rotation_and_expiry(live):
    e=live
    first=connect(e)
    def code():
        return {"Authorization":"Bearer "+e.client.post(ROOT+"/pair").json()["code"]}
    old, fresh=code(),code()
    assert e.client.post(ROOT+"/exchange",headers=old).status_code==401
    rotated=e.client.post(ROOT+"/exchange",headers=fresh).json()["token"]
    assert e.client.post(ROOT+"/sample",headers=first,json=frame()).status_code==401
    new={"Authorization":"Bearer "+rotated}
    assert e.client.post(ROOT+"/sample",headers=new,json=frame()).status_code==200
    e.clock+=dashboard.DURATION
    assert e.client.post(ROOT+"/sample",headers=new,json=frame()|{"Sequence":2}).status_code==401
    assert e.client.get(ROOT).json()["session"]["state"]=="offline"


def test_auth_version_change(live):
    e=live
    auth=connect(e)
    e.current[0].auth_version+=1
    e.db.commit()
    assert e.client.post(ROOT+"/sample",headers=auth,json=frame()).status_code==401
    e.current[0]=None
    assert e.client.get(ROOT).status_code==401
    assert e.client.get(ROOT+"/sessions").status_code==401
