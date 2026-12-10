import asyncio
from copy import deepcopy
from datetime import timedelta
import json
import pytest
from fastapi import HTTPException
from sqlalchemy import select,func
from tests.test_integration_keys import env as key_env,create,bearer
from tests.test_intel_report_builder import reports,bounds
from tests.test_intel_reports import env,subject
from app.api import integrations as api
from app.models import EveCorporation,EveAlliance,EveCharacter,KillboardEntityName
from app.models.intel import IntelSubject,IntelSourceCache
from app.models.integration_key import IntegrationKey
from app.services import intel_organization_names as names, integration_profiles
from app.services.intel_reports import name_map
from app.services.integration_report_pdf import render as pdf
from pypdf import PdfReader
from io import BytesIO

CORP=98000101;ALLY=99000101;OLD=98000102;EXEC=98000103
NAMES={CORP:('corporation','Synthetic Corporation'),ALLY:('alliance','Synthetic Alliance'),OLD:('corporation','Previous Corporation'),EXEC:('corporation','Executor Corporation')}


def sample():
    return {'subject':{'kind':'character','eve_id':90000101,'public_data':{'esi':{'data':{
        'corporation_id':CORP,'alliance_id':ALLY,'executor_corporation_id':EXEC,
        'history':[{'corporation_id':OLD}],'corporation_ids':[CORP,OLD],
        'corporations':[{'id':OLD,'name':f'Corporation {OLD}'}]}}}},
        'summary':{'associates':[{'kind':'corporation','id':CORP,'name':f'Corporation {CORP}'},
                                  {'kind':'alliance','id':ALLY,'name':f'Alliance {ALLY}'}]},
        'affiliations':[{'kind':'corporation','eve_id':CORP,'name':f'Corporation {CORP}'}]}


class Source:
    calls=[];failure=None;slow=False;callback=None;db=None;extras=[]
    async def close(self):pass
    async def names(self,ids):
        self.calls.append(list(ids))
        if self.db is not None:assert not self.db.in_transaction()
        if self.callback:Source.callback()
        if self.slow:await asyncio.sleep(1)
        if self.failure:raise self.failure
        return [{'id':eid,'category':NAMES[eid][0],'name':NAMES[eid][1]} for eid in ids if eid in NAMES]+self.extras
    async def profile(self,kind,eid):
        return {'name':'Synthetic Pilot','corporation_id':CORP,'alliance_id':ALLY,'executor_corporation_id':EXEC,'private_data':'DO NOT EXPORT'}


@pytest.fixture(autouse=True)
def reset():
    Source.calls=[];Source.failure=None;Source.slow=False;Source.callback=None;Source.db=None;Source.extras=[]


def test_names_resolve_in_profile_history_associates_and_shared_cache(key_env):
    db,_,_=key_env;Source.db=db;result=sample();original=deepcopy(result)
    asyncio.run(names.hydrate(db,result,lambda:None,source_factory=Source))
    profile=result['subject']['public_data']['esi']['data']
    assert profile['corporation_name']=='Synthetic Corporation' and profile['alliance_name']=='Synthetic Alliance'
    assert profile['executor_corporation_name']=='Executor Corporation' and profile['history'][0]['corporation_name']=='Previous Corporation'
    assert profile['corporations'][0]['name']=='Previous Corporation'
    assert result['summary']['associates'][0]['name']=='Synthetic Corporation'
    assert result['affiliations'][0]['name']=='Synthetic Corporation' and result['name_resolution']['unresolved']==0
    assert len(Source.calls)==1 and set(Source.calls[0])==set(NAMES)
    assert db.scalar(select(func.count()).select_from(EveCharacter))==0
    assert db.scalar(select(func.count()).select_from(EveCorporation))==0 and db.scalar(select(func.count()).select_from(EveAlliance))==0
    second=deepcopy(original);asyncio.run(names.hydrate(db,second,lambda:None,source_factory=Source))
    assert len(Source.calls)==1 and second['name_resolution']['lookup_calls']==0


def test_verified_name_wins_over_placeholder_in_subject_and_enrolled_models(key_env):
    db,_,_=key_env
    db.add(EveCorporation(corporation_id=CORP,name=f'Corporation {CORP}'))
    db.add(IntelSubject(kind='corporation',eve_id=CORP,name=f'Corporation {CORP}',public_data={},created_by_user_id=1))
    db.add(KillboardEntityName(eve_id=CORP,category='corporation',name='Canonical Public Name',resolved_at=names.now()))
    db.commit()
    assert name_map(db,'corporation',{CORP})=={CORP:'Canonical Public Name'}
    assert db.get(IntelSubject,1).name==f'Corporation {CORP}'


def test_existing_organization_metadata_reused_without_network(key_env):
    db,_,_=key_env
    db.add(IntelSourceCache(key=f'organization:corporation:{CORP}',payload={'name':'Already Resolved','ticker':'AR'},expires_at=names.now()+timedelta(hours=12)));db.commit()
    result={'target':{'kind':'corporation','eve_id':CORP,'name':f'Corporation {CORP}'}}
    asyncio.run(names.hydrate(db,result,lambda:None,source_factory=Source))
    assert result['target']['name']=='Already Resolved' and Source.calls==[]


def test_existing_placeholder_cache_object_does_not_hide_repaired_name(key_env):
    db,_,_=key_env
    held=KillboardEntityName(eve_id=CORP,category='corporation',name=f'Corporation {CORP}',resolved_at=names.now())
    db.add(held);db.commit()
    result={'target':{'kind':'corporation','eve_id':CORP,'name':f'Corporation {CORP}'}}
    asyncio.run(names.hydrate(db,result,lambda:None,source_factory=Source))
    assert result['target']['name']=='Synthetic Corporation' and held.name=='Synthetic Corporation'


def test_fresher_verified_organization_name_wins_without_placeholder_regression(key_env):
    db,_,_=key_env;at=names.now()
    db.add(KillboardEntityName(eve_id=CORP,category='corporation',name='Old Public Name',resolved_at=at-timedelta(days=7)))
    db.add(IntelSourceCache(key=f'organization:corporation:{CORP}',payload={'name':'New Public Name'},expires_at=at+timedelta(days=1)));db.commit()
    assert name_map(db,'corporation',{CORP})[CORP]=='New Public Name'
    db.get(KillboardEntityName,CORP).name='Latest Public Name';db.get(KillboardEntityName,CORP).resolved_at=at+timedelta(seconds=1);db.commit()
    assert name_map(db,'corporation',{CORP})[CORP]=='Latest Public Name'


def test_failure_negative_cache_retry_and_unknown_not_fabricated(key_env):
    db,_,_=key_env;Source.failure=RuntimeError('PRIVATE DIAGNOSTIC')
    first=sample();asyncio.run(names.hydrate(db,first,lambda:None,source_factory=Source))
    assert first['name_resolution']['unresolved']==4 and 'PRIVATE DIAGNOSTIC' not in json.dumps(first)
    assert first['summary']['associates'][0]['name']==f'Corporation {CORP}'
    second=sample();asyncio.run(names.hydrate(db,second,lambda:None,source_factory=Source));assert len(Source.calls)==1
    for row in db.scalars(select(IntelSourceCache)):row.expires_at=names.now()-timedelta(seconds=1)
    db.commit();Source.failure=None
    third=sample();asyncio.run(names.hydrate(db,third,lambda:None,source_factory=Source))
    assert len(Source.calls)==2 and third['name_resolution']['unresolved']==0


def test_incorrect_categories_and_unrequested_rows_cannot_poison_names(key_env):
    db,_,_=key_env;Source.extras=[{'id':CORP,'category':'alliance','name':'WRONG CATEGORY'},
        {'id':999999,'category':'corporation','name':'UNREQUESTED'}, {'id':True,'category':'corporation','name':'BOOLEAN'}]
    result=sample();asyncio.run(names.hydrate(db,result,lambda:None,source_factory=Source))
    assert db.get(KillboardEntityName,CORP).category=='corporation' and db.get(KillboardEntityName,999999) is None
    assert 'WRONG CATEGORY' not in json.dumps(result)


def test_lookup_cap_and_timeout_keep_fallback_ids(key_env,monkeypatch):
    db,_,_=key_env;monkeypatch.setattr(names,'LIMIT',2);monkeypatch.setattr(names,'BUDGET',.01);Source.slow=True
    result=sample();asyncio.run(names.hydrate(db,result,lambda:None,source_factory=Source))
    assert len(Source.calls)==1 and len(Source.calls[0])==2
    assert result['name_resolution']['lookup_limited'] and result['name_resolution']['source_unavailable']
    assert result['summary']['associates'][0]['id']==CORP


def test_bad_id_batch_isolated_with_bounded_calls(key_env):
    db,_,_=key_env
    class Invalid(Source):
        async def names(self,ids):
            if OLD in ids:self.calls.append(ids);raise HTTPException(404,'Missing entity')
            return await super().names(ids)
    result=sample();asyncio.run(names.hydrate(db,result,lambda:None,source_factory=Invalid))
    assert len(Source.calls)<=names.MAX_CALLS and result['name_resolution']['unresolved']==1
    assert result['summary']['associates'][0]['name']=='Synthetic Corporation'


def test_authorization_rechecked_before_writing_resolved_names(key_env):
    db,_,_=key_env
    def denied():raise HTTPException(403,'Access changed')
    with pytest.raises(HTTPException):asyncio.run(names.hydrate(db,sample(),denied,source_factory=Source))
    assert db.scalar(select(func.count()).select_from(KillboardEntityName))==0


def test_api_pdf_and_json_show_affiliation_names_and_recheck_scope(key_env,monkeypatch):
    db,c,_=key_env;k=create(key_env,['intel:read'])
    db.add(IntelSourceCache(key='intel-report-target:character:90000101',payload={'name':'Synthetic Pilot'},expires_at=names.now()+timedelta(days=1)));db.commit()
    monkeypatch.setattr(api,'PublicSource',Source);monkeypatch.setattr(integration_profiles,'PublicSource',Source)
    url='/integrations/v1/intel/report';params={'kind':'character','eve_id':90000101,'refresh_mode':'never'}
    response=c.get(url,headers=bearer(k),params=params);assert response.status_code==200,response.text
    body=response.json();assert body['profile']['data']['corporation_name']=='Synthetic Corporation' and body['profile']['data']['alliance_name']=='Synthetic Alliance'
    assert 'DO NOT EXPORT' not in response.text
    exported=c.get(url,headers=bearer(k),params={**params,'format':'pdf'})
    assert exported.status_code==200
    text='\n'.join(page.extract_text() for page in PdfReader(BytesIO(exported.content)).pages)
    assert 'Synthetic Corporation' in text and 'Synthetic Alliance' in text and 'Executor Corporation' in text
    assert body['report']['name_resolution']['unresolved']==0


def test_key_revocation_during_name_lookup_blocks_report(key_env,monkeypatch):
    db,c,_=key_env;k=create(key_env,['intel:read'])
    db.add(IntelSourceCache(key='intel-report-target:character:90000101',payload={'name':'Synthetic Pilot'},expires_at=names.now()+timedelta(days=1)));db.commit()
    monkeypatch.setattr(api,'PublicSource',Source);monkeypatch.setattr(integration_profiles,'PublicSource',Source)
    def revoke():db.get(IntegrationKey,k['key']['id']).revoked_at=names.now();db.commit()
    Source.callback=staticmethod(revoke)
    response=c.get('/integrations/v1/intel/report',headers=bearer(k),params={'kind':'character','eve_id':90000101,'refresh_mode':'never'})
    assert response.status_code==401 and 'Synthetic Corporation' not in response.text


def test_known_placeholder_target_remains_usable_and_is_repaired(key_env,monkeypatch):
    db,c,_=key_env;k=create(key_env,['intel:read'])
    db.add(EveCorporation(corporation_id=CORP,name=f'Corporation {CORP}'));db.commit()
    monkeypatch.setattr(api,'PublicSource',Source);monkeypatch.setattr(integration_profiles,'PublicSource',Source)
    response=c.get('/integrations/v1/intel/report',headers=bearer(k),params={'kind':'corporation','eve_id':CORP,'refresh_mode':'never'})
    assert response.status_code==200,response.text
    assert response.json()['report']['target']['name']=='Synthetic Corporation'
    assert db.scalar(select(EveCorporation.name).where(EveCorporation.corporation_id==CORP))==f'Corporation {CORP}'


def test_dossier_and_snapshot_names_are_resolved_but_old_snapshots_immutable(reports,monkeypatch):
    e=reports;sid=subject(e)['id'];stored=e.db.get(IntelSubject,sid)
    stored.public_data={'esi':{'state':'available','data':{'corporation_id':CORP,'alliance_id':ALLY,'history':[{'corporation_id':OLD}]}}};e.db.commit()
    monkeypatch.setattr(e.source,'names',Source().names);monkeypatch.setattr(e.report_source,'names',Source().names)
    response=e.client.get(f'/intel/subjects/{sid}/report');assert response.status_code==200,response.text
    assert response.json()['subject']['public_data']['esi']['data']['corporation_name']=='Synthetic Corporation'
    assert 'corporation_name' not in e.db.get(IntelSubject,sid).public_data['esi']['data']
    body={'kind':'character','eve_id':9001,**bounds(),'is_private':True,'anonymous':True}
    saved=e.client.post('/intel-reports/snapshots',json=body);assert saved.status_code==201,saved.text
    payload=saved.json()['report'];token=saved.json()['token']
    # Saved snapshots remain exact snapshots even after global names subsequently change.
    row=e.db.get(KillboardEntityName,CORP);row.name='Renamed Later';e.db.commit()
    loaded=e.client.get('/intel-reports/snapshots/'+token).json()['report']
    assert loaded==payload
