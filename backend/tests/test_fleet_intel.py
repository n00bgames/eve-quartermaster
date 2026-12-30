"""Synthetic public evidence only. No ESI or zKill traffic."""
import asyncio
from datetime import datetime, timedelta, timezone
from io import BytesIO
import json
import os
from pathlib import Path

from pypdf import PdfReader
from sqlalchemy import select

from app.domain.fleet_intel import analyze, compact, STRUCTURES
from app.domain.intel import utc
from app.models import EveType, EveSystem, Killmail, ZkillEnrichment
from app.models.intel import IntelCollection
from app.services.fleet_history import months, key
from app.services.intel_collection import cache_put, run_collection
from app.services.killboard_sync import upsert_killmail
from .test_intel_report_builder import reports, BASE, pull, read, save
from .test_intel_reports import env, subject, AT

END = datetime.now(timezone.utc).replace(microsecond=0)
DAY = timedelta(days=1)
ORG = dict(kind="alliance",eve_id=7001)
BOUNDS = dict(from_at=(END-180*DAY).isoformat(),to_at=END.isoformat())


def queue(e):
    response=e.client.post(BASE+"/fleet-history",json={**ORG,"to_at":END.isoformat()})
    assert response.status_code==202,response.text
    return response.json()


def tick(e, jid):
    asyncio.run(run_collection(jid,source=e.report_source,factory=e.factory))
    e.db.expire_all()
    job=e.db.get(IntelCollection,jid)
    job.available_at=None
    e.db.commit()
    return job


def test_month_collection_checkpoint_reuse_and_completed_cache(reports):
    e=reports
    subject(e,"alliance",7001)
    calls=[]
    async def fetch(path):
        calls.append(path)
        if path.endswith(f"/year/{AT.year}/month/{AT.month}/page/1"):
            return [{"killmail_id":101,"zkb":{"hash":"hash-101","totalValue":101}}]
        return []
    e.report_source.zget=fetch
    jid=queue(e)["id"]
    assert queue(e)["id"]==jid
    for _ in range(10):
        job=tick(e,jid)
        if job.status!="queued":
            break
    assert job.status=="completed" and job.imported_count==1
    assert len(calls)==len(list(months(END)))+1
    assert queue(e)["status"]=="cached"
    data=read(e,"alliance",7001)["public_report"]["fleet"]
    assert all(m["status"]=="checked" for m in data["coverage"])
    assert data["windows"][0]["destroyed"]==101
    assert e.client.post(BASE+"/fleet-history",json={"kind":"system","eve_id":30000001,"to_at":END.isoformat()}).status_code==422


def test_invalid_month_and_retry(reports):
    e=reports
    subject(e,"alliance",7001)
    jid=queue(e)["id"]
    async def invalid(path):
        return [{"killmail_id":101,"zkb":{"hash":"../bad"}}]
    e.report_source.zget=invalid
    job=tick(e,jid)
    assert job.status=="queued" and job.retry_count==1 and job.page==1
    assert not e.report_source.killcalls
    job.max_pages=1
    e.db.commit()
    for _ in range(2):
        job=tick(e,jid)
    assert job.status=="failed"
    assert all(m["status"]=="unknown" for m in read(e,"alliance",7001)["public_report"]["fleet"]["coverage"])


def test_fleet_scoping_dedup_snapshots_and_valuation_refresh(reports):
    e=reports
    pull(e)
    subject(e,"corporation",8002)
    report=read(e,"corporation",8002)["public_report"]
    assert "fleet" not in read(e)["public_report"]
    fleet=report["fleet"]
    w=fleet["windows"][0]
    assert (w["kills"],w["losses"],w["destroyed"],w["lost"],w["efficiency"])==(2,1,200,100,66.7)
    assert fleet["battles"][0]["size"]==1
    assert fleet["partners"][0]["name"]=="Partner Corp"
    assert fleet["confidence"]=="Low"
    frozen=save(e,kind="corporation",eid=8002)
    meta=e.db.get(ZkillEnrichment,101)
    meta.estimated_total_value=None
    meta.updated_at=END+DAY
    e.db.commit()
    updated=read(e,"corporation",8002)["public_report"]["fleet"]["windows"][0]
    assert updated["missing"]==1 and updated["efficiency"] is None
    path=BASE+"/snapshots/"+frozen["token"]+"/pdf"
    assert e.client.get(path).content.startswith(b"%PDF")
    e.current[0]=e.users[1]
    assert e.client.get(path).status_code==404
    e.current[0]=None
    public=e.client.get(BASE+"/public/"+frozen["token"]).json()["report"]["fleet"]
    assert public["windows"][0]["destroyed"]==200 and "character_id" not in str(public)
    assert e.client.post(BASE+"/fleet-history",json={**ORG,"to_at":END.isoformat()}).status_code==401


def test_grouping_does_not_join_unrelated_pilots_or_outside_capitals():
    meta={1:dict(name="Drake",group_id=419),2:dict(name="Moros",group_id=485),3:dict(name="Citadel",group_id=1657)}
    def event(i,t,sid,base):
        pilots=[dict(character_id=p,ship_type_id=1,alliance_id=7001) for p in (base,base+1,base+1)]
        return dict(id=i,time=END-timedelta(minutes=t),system_id=sid,system_name=str(sid),npc_only=False,isk=1,
            victim=dict(alliance_id=base+100,ship_type_id=3),
            attackers=pilots+[dict(character_id=999,ship_type_id=2,alliance_id=8811)])
    rows=[event(1,53,1,1),event(2,52,1,5),event(3,51,2,1),event(4,1,2,1)]
    events=list(compact(rows,meta,"alliance",7001,STRUCTURES))
    r=analyze(events,meta,{(1,2)},END,True)
    assert r["windows"][0]["engagements"]==3
    assert r["windows"][0]["structures"]==4 and r["windows"][0]["capitals"]==0
    assert r["support"]==[dict(id=8811,count=3)]
    assert r["compositions"][0]["ships"][0]["typical"]==2
    assert r["compositions"][0]["trend"]=="Insufficient evidence"


def test_180_day_report_render_and_trends(reports):
    e=reports
    subject(e,"alliance",7001)
    for tid,name,group in [(11993,"Cerberus",358),(24692,"Abaddon",27),(11978,"Scimitar",832),
                           (22468,"Claymore",540),(19720,"Revelation",485),(35832,"Astrahus",1657)]:
        e.db.add(EveType(type_id=tid,name=name,group_id=group))
    for j,name in enumerate(["Aster Reach","North Passage","Vesper","Meridian"]):
        e.db.add(EveSystem(system_id=30000002+j,name=name,security_status=.3,constellation_id=20000001))
    for month,a,b in months(END):
        cache_put(e.db,key("alliance",7001,month),dict(checked_at=END.isoformat(),capped=False,
                  **{"from":a.isoformat(),"to":b.isoformat()}),3600)
    kid=50000
    for period,n in enumerate([9,12,16,22,27,36]):
        for i in range(n):
            at=END-DAY*(180-period*30)+timedelta(hours=3+i*18+(i%4))
            main=11993 if i<[1,2,4,6,9,29][period] else 24692
            for j in range(3+i%4):
                kid+=1
                ships=[main]*(4+i%9)+[11978,22468]+([19720] if j>=2 and i%5==1 else [])
                attackers=[dict(character_id=9000+k,alliance_id=7001,corporation_id=8002,ship_type_id=t,damage_done=10) for k,t in enumerate(ships)]
                enemy=dict(character_id=9900+j,alliance_id=7002,corporation_id=8003,ship_type_id=35832 if i%6==0 and j==0 else 100)
                loss=j==1 and i%4!=0
                payload=dict(killmail_id=kid,killmail_time=(at+timedelta(minutes=j*2)).isoformat(),
                    solar_system_id=30000002+(i%4 if i%3 else 0),victim=attackers[0] if loss else enemy,attackers=[enemy] if loss else attackers)
                upsert_killmail(e.db,killmail_id=kid,killmail_hash="synthetic",esi_payload=payload,
                    zkill_payload={"zkb":{"totalValue":(kid%9+1)*67500000,"npc":False}},owner_type="alliance",owner_id=7001,feed="fleet")
    e.db.commit()
    args={**ORG,**BOUNDS}
    r=e.client.get(BASE+"/report",params=args)
    assert r.status_code==200,r.text
    data=r.json()["public_report"]
    f=data["fleet"]
    assert [w["engagements"] for w in f["periods"]]==[9,12,16,22,27,36]
    assert [w["engagements"] for w in f["windows"]]==[122,85,63,36]
    assert {c["trend"] for c in f["compositions"]}=={"Increasing","Declining"}
    assert f["pairs"] and f["structures"] and f["capitals"]
    assert f["battles"][0]["stats"]["kills"]>0
    assert e.client.get(BASE+"/report",params={**args,"kind":"character"}).status_code==422
    assert e.client.get(BASE+"/report",params={**args,"from_at":(END-181*DAY).isoformat()}).status_code==422
    pdf=e.client.post(BASE+"/pdf",json=args)
    assert pdf.status_code==200,pdf.text
    text=" ".join(page.extract_text() for page in PdfReader(BytesIO(pdf.content)).pages)
    assert "Fleet intelligence" in text and "Cerberus" in text
    if out:=os.environ.get("FLEET_PREVIEW_DIR"):
        data["target"]["name"]="Aurora Fleet · Synthetic preview"
        Path(out,"preview.json").write_text(json.dumps(data),encoding="utf8")
        Path(out,"report.pdf").write_bytes(pdf.content)



def test_partial_month_recovers_next_month_and_suppresses_trends(reports):
    e=reports
    subject(e,"alliance",7001)
    jid=queue(e)["id"]
    job=e.db.get(IntelCollection,jid)
    job.max_pages=1
    e.db.commit()
    async def fetch(path):
        if path.endswith(f"/year/{AT.year}/month/{AT.month}/page/1"):
            return [{"killmail_id":101,"zkb":{"hash":"hash-101","totalValue":50}}]
        return []
    e.report_source.zget=fetch
    for _ in range(9):
        job=tick(e,jid)
        if job.status!="queued":
            break
    assert job.status=="partial" and job.coverage["capped"]==[AT.strftime("%Y-%m")]
    f=read(e,"alliance",7001)["public_report"]["fleet"]
    assert f["confidence"]=="Low" and any(m["status"]=="capped" for m in f["coverage"])
    assert f["windows"][0]["kills"]==1


def test_adaptive_monthly_analysis_preserves_old_records_and_marks_caps(reports,monkeypatch):
    from app.services import intel_reports
    e=reports
    pull(e)
    subject(e,"corporation",8002)
    for kid, days in [(101,150),(102,4),(103,4)]:
        e.db.get(Killmail,kid).killmail_time=END-DAY*days
    e.db.commit()
    monkeypatch.setattr(intel_reports,"FACT_LIMIT",1)
    report=e.client.get(BASE+"/report",params={"kind":"corporation","eve_id":8002,**BOUNDS}).json()["public_report"]
    fleet=report["fleet"]
    assert fleet["limited"] and fleet["windows"][0]["kills"]==1
    assert fleet["windows"][-1]["kills"]==0 and fleet["windows"][-1]["losses"]==1


def test_non_org_snapshot_excludes_fleet_and_archived_subject_stays_archived(reports):
    e=reports
    sid=subject(e,"alliance",7001)["id"]
    assert "fleet" not in save(e)["report"]
    from app.models.intel import IntelSubject
    e.db.get(IntelSubject,sid).archived=True
    e.db.commit()
    r=e.client.post(BASE+"/fleet-history",json={**ORG,"to_at":END.isoformat()})
    assert r.status_code==409
    assert e.db.get(IntelSubject,sid).archived
    assert not e.db.scalar(select(IntelCollection.id))
