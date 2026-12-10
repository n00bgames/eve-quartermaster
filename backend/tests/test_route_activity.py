import asyncio
from datetime import timedelta
from types import SimpleNamespace
import time
import pytest
from sqlalchemy import select
from tests.test_integration_keys import env, create, bearer
from tests.test_eqmbot import bot, signed, payload, public_key, FakeDiscord
from app.api import integration_tools as api
from app.models import EveSystem, EveType, Killmail, ZkillEnrichment
from app.models.intel import IntelSourceCache
from app.models.intel_activity import IntelActivitySample
from app.models.integration_key import IntegrationKey
from app.models.navigation import SystemPvpKillObservation
from app.services import route_activity as activity, eqmbot_worker as worker, integration_keys as keys
from app.services.eqmbot_operations import execute, render, gate_route_text, jump_route_text
from app.services.intel_sources import IntelSourceError

SID=30000001


def system(sid=SID):return {'system_id':sid,'name':f'Synthetic {sid}'}


def sample(count=2):
    systems=[system(SID+i) for i in range(count)]
    return dict(origin=systems[0],destination=systems[-1],systems=systems,jump_count=count-1,
        jumps=[dict(from_system=a,to_system=b,distance_ly=5,fuel_units=100) for a,b in zip(systems,systems[1:])])


def snapshot(at, jumps=7, kills=2):
    return {'jumps':dict(observed_at=at.isoformat(),stale=False,data={str(SID):{'ship_jumps':jumps}}),
        'kills':dict(observed_at=at.isoformat(),stale=False,data={str(SID):{'ship_kills':kills,'pod_kills':1}})}


def history(db, end=None):
    end=end or activity.hour(activity.now())
    for i in (2,1,0):
        # Save one at a time with a matching wall clock (collector rejects old upstream snapshots).
        data=snapshot(end-timedelta(hours=i))
        for feed, part in data.items():
            activity.put(db,f"route-activity-hour:{feed}:{part['observed_at']}",
                {'feed':feed,'observed_at':part['observed_at'],'data':part['data']},end+timedelta(hours=20))
    db.commit()
    return end


def test_three_reported_hours_counts_gaps_and_independent_feeds(env):
    db,_,_=env;end=history(db)
    row=activity.build(db,[system()])['systems'][0]
    assert row['jumps']['total']==21 and row['ship_kills']['total']==6 and row['pod_kills']['total']==3
    assert row['jumps']['window_end']==end.isoformat()
    db.delete(db.get(IntelSourceCache,f"route-activity-hour:jumps:{(end-timedelta(hours=1)).isoformat()}"));db.commit()
    row=activity.build(db,[system()])['systems'][0]
    assert row['jumps']['status']=='partial' and row['jumps']['total'] is None and row['jumps']['observed_total']==14
    assert row['jumps']['hours_observed']==2 and row['ship_kills']['status']=='complete'
    unknown=activity.build(db,[system(31000001)])['systems'][0]
    assert unknown['jumps']['total'] is None and unknown['ship_kills']['status']=='unavailable'


def test_repeated_snapshot_not_tripled_missing_success_is_zero_failures_not_zero(env):
    db,_,_=env;at=activity.hour(activity.now())
    for _ in range(3):activity.save_snapshot(db,snapshot(at))
    assert len(db.scalars(select(IntelSourceCache).where(IntelSourceCache.key.like('route-activity-hour:%'))).all())==2
    assert activity.build(db,[system()])['systems'][0]['jumps']['hours_observed']==1
    successful_zero=activity.build(db,[system(SID+1)])['systems'][0]['jumps']
    assert successful_zero['observed_total']==0 and successful_zero['total'] is None
    bad=snapshot(at+timedelta(hours=1));bad['jumps']['stale']=True;bad['kills']['data']=None
    activity.save_snapshot(db,bad)
    assert activity.build(db,[system()])['systems'][0]['jumps']['hours_observed']==1
    db.add(IntelActivitySample(system_id=SID,feed='jumps',observed_at=at-timedelta(days=30),fetched_at=at,jumps=99));db.commit()
    activity.save_snapshot(db,snapshot(at));assert db.scalar(select(IntelActivitySample.jumps))==99


def test_hour_bucket_revisions_stale_and_invalid_values():
    at=activity.now();end=at-timedelta(minutes=15)
    rows=[SimpleNamespace(observed_at=end-timedelta(hours=i),jumps=4) for i in (2,1,0)]
    rows.append(SimpleNamespace(observed_at=end+timedelta(seconds=2),jumps=5))
    value=activity.totals(rows,'jumps',at)
    assert value['total']==13 and value['hours_observed']==3
    assert activity.totals(rows,'jumps',at+timedelta(hours=3))['status']=='stale'
    assert activity.totals([],'jumps',at)['total'] is None


def test_global_collector_lease_one_pair_for_many_routes(env,monkeypatch):
    db,_,factory=env;calls=[]
    async def feeds():calls.append(1);return snapshot(activity.hour(activity.now()))
    monkeypatch.setattr(activity,'activity_snapshot',feeds)
    asyncio.run(activity.collect_once(factory));asyncio.run(activity.collect_once(factory))
    assert len(calls)==1
    assert activity.build(db,[system(),system(SID+1)])['systems'][1]['ship_kills']['observed_total']==0


class Source:
    pages=[];kills=[];fail=False;slow=False;revoke=None
    async def close(self):pass
    async def zget(self,path):
        self.pages.append(path)
        if self.fail:raise IntelSourceError('Rate limited',120)
        if self.slow:await asyncio.sleep(10)
        return [{'killmail_id':kid,'zkb':{'hash':'synthetic-hash','totalValue':1000000}} for kid in (1,2,3,4)]
    async def killmail(self,kid,hash):
        self.kills.append(kid)
        if self.revoke:Source.revoke()
        return dict(killmail_time=(activity.now()-timedelta(days=5,minutes=5-kid)).isoformat(),
            solar_system_id=SID,victim={'ship_type_id':100,'character_id':90000001},private_location='MUST NOT EXPORT')


@pytest.fixture
def prepared(env,monkeypatch):
    db,_,_=env;Source.pages=[];Source.kills=[];Source.fail=False;Source.slow=False;Source.revoke=None
    db.add(EveType(type_id=100,name='Synthetic Cruiser'));db.commit()
    monkeypatch.setattr(activity,'PublicSource',Source)
    monkeypatch.setattr(api.navigation,'plan_gate_route',lambda *a,**k:sample(1))
    monkeypatch.setattr(api.jump,'plan_jump_freighter_route',lambda *a,**k:sample(1))
    return env


@pytest.mark.parametrize('command,path,scope',[('route','route','navigation:route'),('jump','jump/route','navigation:jump')])
def test_both_commands_api_opt_in_refresh_cooldown_and_full_attachments(prepared,command,path,scope):
    db,c,_=prepared;history(db);k=create(prepared,[scope,'navigation:intel'])
    body={'origin':'A','destination':'B'};url='/integrations/v1/navigation/'+path
    assert 'activity' not in c.post(url,headers=bearer(k),json=body).json()['result'] and not Source.pages
    first=c.post(url,headers=bearer(k),json={**body,'include_activity':True});assert first.status_code==200,first.text
    result=first.json();row=result['result']['activity']['systems'][0]
    assert row['jumps']['total']==21 and [r['killmail_id'] for r in row['recent_kills']]==[4,3,2]
    assert 'MUST NOT EXPORT' not in first.text and len(Source.kills)==3
    assert db.get(IntegrationKey,k['key']['id']).refresh_count==1
    again=c.post(url,headers=bearer(k),json={**body,'include_activity':True}).json()
    assert len(Source.pages)==1 and not again['result']['activity']['refresh']['attempted']
    text=(jump_route_text if command=='jump' else gate_route_text)(result)
    assert '/kill/4/' in text and 'may predate' in text and 'Gate jumps: 21' in text and 'Synthetic Cruiser' in text
    inline,_=render(command,result);assert 'J 21 / K 6 / P 3' in inline and len(inline)<=1850
    calls=[]
    class Client:
        async def request(self,*args,**kw):calls.append(args);return {}
    asyncio.run(execute(Client(),command,body));assert calls[0][2]['include_activity'] is True


def test_unscoped_heavy_limit_capacity_backoff_preserve_cached_route(prepared,monkeypatch):
    db,c,_=prepared;url='/integrations/v1/navigation/route';body={'origin':'A','destination':'B','include_activity':True}
    key=create(prepared,['navigation:route'])
    row=c.post(url,headers=bearer(key),json=body).json()['result']['activity']
    assert 'Cached killmails only' in row['refresh']['notice'] and not Source.pages
    rich=create(prepared,['navigation:route','navigation:intel'],heavy_per_hour=1)
    k=db.get(IntegrationKey,rich['key']['id']);k.refresh_window=int(time.time()//3600);k.refresh_count=1;db.commit()
    row=c.post(url,headers=bearer(rich),json=body).json()['result']['activity'];assert row['refresh']['blocked_status']==429 and not Source.pages
    k.refresh_count=0;db.commit();Source.fail=True
    row=c.post(url,headers=bearer(rich),json=body).json()['result']['activity']
    assert row['systems'][0]['recent_kills_status']=='partial' and row['systems'][0]['recent_kills_stale']
    assert len(Source.pages)==1
    # A different key/system also respects the public upstream cooldown.
    monkeypatch.setattr(api.navigation,'plan_gate_route',lambda *a,**kw:sample(2))
    other=create(prepared,['navigation:route','navigation:intel'])
    row=c.post(url,headers=bearer(other),json=body).json()['result']['activity']
    assert row['refresh']['blocked_status']==429 and len(Source.pages)==1


def test_key_revocation_after_external_await_prevents_response(prepared):
    db,c,_=prepared;k=create(prepared,['navigation:route','navigation:intel'])
    def revoke():db.get(IntegrationKey,k['key']['id']).revoked_at=keys.now();db.commit()
    Source.revoke=staticmethod(revoke)
    response=c.post('/integrations/v1/navigation/route',headers=bearer(k),json={'origin':'A','destination':'B','include_activity':True})
    assert response.status_code==401 and 'Synthetic Cruiser' not in response.text


def test_partial_timeout_retains_previous_kills_and_caps_source_work(prepared,monkeypatch):
    db,_,_=prepared;old=activity.kill_row(1,activity.now()-timedelta(days=2),'Public hull','Pilot',None)
    activity.put(db,activity.cache_key(SID),{'rows':[old],'status':'sampled'},activity.now()-timedelta(seconds=1));db.commit()
    Source.slow=True;monkeypatch.setattr(activity,'REFRESH_SECONDS',.02)
    asyncio.run(activity.refresh_recent(db,list(range(SID,SID+100)),lambda:None))
    assert len(Source.pages)<=3
    caches=db.scalars(select(IntelSourceCache).where(IntelSourceCache.key.like('route-recent-kills:v1:%'))).all()
    assert len(caches)==activity.MAX_REFRESH_SYSTEMS
    row=activity.build(db,[system()])['systems'][0]
    assert row['recent_kills'][0]['killmail_id']==1 and row['recent_kills_status']=='partial'


def test_latest_three_deduplicate_and_never_export_private_location(env):
    db,_,_=env
    for kid in range(1,6):
        db.add(SystemPvpKillObservation(killmail_id=kid,system_id=SID,killmail_time=activity.now()-timedelta(minutes=10-kid),
            victim_hull='Public hull',victim_character_name='Public pilot',location_name='PRIVATE STRUCTURE',raw_json={'secret':'MUST NOT EXPORT'}))
    db.commit()
    row=activity.build(db,[system()])['systems'][0]
    assert [r['killmail_id'] for r in row['recent_kills']]==[5,4,3]
    assert 'PRIVATE' not in str(row) and 'MUST NOT EXPORT' not in str(row)
    assert activity.latest_three([row['recent_kills'][0],*row['recent_kills']])==row['recent_kills']


def test_refresh_capacity_does_not_spend_budget_or_hide_route(prepared):
    db,c,_=prepared
    from app.api.integrations import claim_slot
    for _ in range(4):claim_slot(db)
    k=create(prepared,['navigation:route','navigation:intel'])
    response=c.post('/integrations/v1/navigation/route',headers=bearer(k),json={'origin':'A','destination':'B','include_activity':True})
    assert response.status_code==200 and response.json()['result']['activity']['refresh']['blocked_status']==429
    assert db.get(IntegrationKey,k['key']['id']).refresh_count==0 and not Source.pages


def test_private_keepstar_scope_rechecked_after_activity_await(prepared):
    db,c,_=prepared;k=create(prepared,['navigation:jump','navigation:keepstar','navigation:intel'])
    def remove():db.get(IntegrationKey,k['key']['id']).scopes=['navigation:jump','navigation:intel'];db.commit()
    Source.revoke=staticmethod(remove)
    response=c.post('/integrations/v1/navigation/jump/route',headers=bearer(k),json={'origin':'A','destination':'B','routing':'keepstar','include_activity':True})
    assert response.status_code==403 and 'Synthetic Cruiser' not in response.text


def test_invalid_negative_feed_is_unknown_and_missing_feed_independent(env):
    db,_,_=env;at=activity.hour(activity.now());snap=snapshot(at,jumps=-1)
    snap['kills']['observed_at']=None;activity.save_snapshot(db,snap)
    row=activity.build(db,[system()])['systems'][0]
    assert row['jumps']['observed_total'] is None and row['ship_kills']['observed_total'] is None


def test_invalid_and_empty_public_kill_pages_do_not_invent_activity(prepared):
    class Empty(Source):
        async def zget(self,path):return []
    class Invalid(Source):
        async def zget(self,path):return {'error':'upstream failure'}
    rows,failed=asyncio.run(activity.fetch_recent(Empty(),SID));assert rows==[] and not failed
    with pytest.raises(ValueError):asyncio.run(activity.fetch_recent(Invalid(),SID))
    class WrongSystem(Source):
        async def killmail(self,*a):return {'solar_system_id':SID+1,'killmail_time':activity.now().isoformat(),'victim':{}}
    rows,failed=asyncio.run(activity.fetch_recent(WrongSystem(),SID));assert rows==[] and failed


def test_long_routes_keep_every_system_kill_in_text_and_bound_inline(env):
    db,_,_=env;data=sample(100)
    data['activity']=activity.build(db,data['systems'])
    for i,row in enumerate(data['activity']['systems']):
        row['recent_kills']=[activity.kill_row(10*i+k,activity.now()-timedelta(minutes=k),'Synthetic Hull','Pilot',1e6) for k in (3,2,1)]
    for command,formatter in [('route',gate_route_text),('jump',jump_route_text)]:
        content,_=render(command,{'result':data});text=formatter({'result':data})
        assert len(content)<=1850 and 'more systems' in content and 'TXT/JSON' in content
        assert 'Synthetic 30000100' in text and '/kill/991/' in text and '/kill/993/' in text
    same=activity.route_systems(data,True);assert len(same)==100 and same[0]['system_id']==SID


@pytest.mark.parametrize('command',['jump','route'])
def test_worker_attaches_full_route_text_plus_json(bot,monkeypatch,command):
    (db,_,_),_=bot;public_key(bot);FakeDiscord.outputs=[]
    monkeypatch.setattr(worker,'Discord',FakeDiscord)
    class Client:
        def __init__(self,*a):pass
        async def close(self):pass
    async def operation(*a):return {'result':sample(3)}
    monkeypatch.setattr(worker,'EQMClient',Client);monkeypatch.setattr(worker,'execute',operation)
    signed(bot,payload(command,{'origin':'A','destination':'B'}))
    worker.run_command('777777777777777777')
    attachments=FakeDiscord.outputs[-1][1]
    assert attachments[0][0]==('eqm-jump-route.txt' if command=='jump' else 'eqm-gate-route.txt')
    assert 'Synthetic 30000003' in attachments[0][1].decode() and attachments[1][0]=='eqm-result.json'
