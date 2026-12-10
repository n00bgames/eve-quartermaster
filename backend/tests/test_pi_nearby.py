from datetime import date, datetime, timezone
import httpx
import pytest
from fastapi import HTTPException
from app.api import pi_nearby as api
from app.models import EsiToken, EveCharacter, EveType, User, UserSectionPermission
from app.models.pi_resources import PiResourceProvider, PiResourceSurvey
from tests.test_pi_resources import store, client, P1, P2, P3

ROOT='/planetary-industry/resources'


@pytest.fixture
def linked(store, monkeypatch):
    db,_=store
    db.add_all([EveCharacter(id=i,character_id=900000+i,name=f'Pilot {i}',owner_user_id=1 if i<3 else 3) for i in [1,2,3]])
    db.add_all([EveType(type_id=2267,name='Base Metals'),EveType(type_id=2398,name='Reactive Metals'),EveType(type_id=2305,name='Autotrophs')]);db.flush()
    for i in [1,2,3]:
        db.add(EsiToken(id=i,user_id=1 if i<3 else 3,character_id=i,scopes=f'{api.LOCATION} {api.WAYPOINT}',encrypted_refresh_token='synthetic-unused'))
    db.get(User,1).main_character_id=900001
    db.add(PiResourceProvider(planet_id=P1,densities={'base_metals':55},measured={},fetched_at=1))
    db.add(PiResourceSurvey(owner_user_id=1,scope='personal',planet_id=P1,densities={'base_metals':0},observed_on=date(2026,1,1),notes='mine'))
    db.add(PiResourceSurvey(owner_user_id=3,scope='personal',planet_id=P3,densities={'base_metals':99},observed_on=date(2026,1,1),notes='PRIVATE OTHER USER'))
    db.commit()
    state={'refresh':[], 'read':[], 'write':[]}
    async def refresh(token): state['refresh'].append(token.id);return 'synthetic-access'
    class Source:
        def __init__(self,access_token):assert access_token=='synthetic-access'
        async def get(self,path):
            state['read'].append(path);return {'solar_system_id':10 if '900001' in path else 30,'structure_id':999999}
        async def post(self,path,payload,params):state['write'].append((path,payload,params))
    monkeypatch.setattr(api,'refresh_access_token',refresh);monkeypatch.setattr(api,'EsiClient',Source)
    return db,state


def request(c,**fields):return c.post(ROOT+'/nearby',json={'resource_type_id':2267,**fields})


def test_choices_are_owner_only_even_for_host_and_omit_token_ids(linked):
    db,state=linked
    data=client(db).get(ROOT+'/nearby-characters')
    assert data.status_code==200 and data.headers['cache-control']=='private, no-store'
    assert data.json()['main_character_id']==900001
    assert [c['character_id'] for c in data.json()['characters']]==[900001,900002]
    assert all(c['can_locate'] and c['can_set_destination'] for c in data.json()['characters'])
    assert 'token_id' not in data.text and 'Pilot 3' not in data.text
    assert client(db,2).get(ROOT+'/nearby-characters').json()['characters']==[]
    assert state=={'refresh':[],'read':[],'write':[]}


def test_main_location_eligible_types_distance_zero_and_private_survey_isolation(linked):
    db,state=linked;r=request(client(db),jumps=2)
    assert r.status_code==200,r.text
    data=r.json();assert r.headers['cache-control']=='private, no-store'
    assert data['origin']['system']=='Demo Home' and data['origin']['character_id']==900001
    assert [p['planet_id'] for p in data['planets']]==[P1,P3]  # Temperate lacks Base Metals.
    assert [p['jumps'] for p in data['planets']]==[0,2]
    assert data['planets'][0]['density']['value']==0 and data['planets'][1]['density'] is None
    assert 'PRIVATE OTHER USER' not in r.text and 'structure_id' not in r.text and 'synthetic-access' not in r.text
    assert state['read']==['/characters/900001/location/'] and not state['write']


def test_selected_alt_and_manual_do_not_fall_back_to_main(linked):
    db,state=linked;c=client(db)
    data=request(c,character_id=900002,jumps=0).json()
    assert data['origin']['system']=='Demo Far' and data['origin']['character_id']==900002
    assert [p['planet_id'] for p in data['planets']]==[P3]
    state['read'].clear();state['refresh'].clear()
    data=request(c,character_id=900003,center='Demo Home',jumps=0).json()
    assert data['origin']['source']=='manual' and data['origin']['character_id'] is None
    assert not state['read'] and not state['refresh']


def test_sort_richness_versus_distance_and_shared_observations(linked):
    db,_=linked;db.add(PiResourceSurvey(owner_user_id=3,scope='shared',planet_id=P3,densities={'base_metals':72},observed_on=date(2026,1,1),notes='public survey'));db.commit()
    c=client(db)
    assert [p['planet_id'] for p in request(c,jumps=2).json()['planets']]==[P3,P1]
    assert [p['planet_id'] for p in request(c,jumps=2,sort='jumps').json()['planets']]==[P1,P3]


@pytest.mark.parametrize('body,status',[
    ({'resource_type_id':2398},422),({'resource_type_id':True},422),({'character_id':900003},404),
    ({'jumps':11},422),({'jumps':-1},422),({'sort':'anything'},422),({'center':'Unknown'},422)])
def test_validation_and_foreign_character_rejected(linked,body,status):
    db,state=linked;assert request(client(db),**body).status_code==status
    assert not state['read'] and not state['write']


def test_missing_main_and_scopes_and_navigation_permission_offer_manual_fallback(linked):
    db,state=linked;db.get(User,1).main_character_id=None;db.get(EsiToken,2).scopes='';db.commit()
    c=client(db);assert request(c).status_code==409
    assert request(c,character_id=900002).status_code==409
    assert request(c,center='Demo Home').status_code==200
    db.add(UserSectionPermission(user_id=1,section='navigation',can_view=False));db.commit()
    assert request(c,character_id=900001).status_code==403
    assert request(c,center='Demo Home').status_code==200
    assert not c.get(ROOT+'/nearby-characters').json()['characters'][0]['can_set_destination']
    assert not state['write']


@pytest.mark.parametrize('phase,change',[('refresh','revoke'),('read','revoke'),('read','pi'),('read','owner'),('read','navigation')])
def test_permission_or_ownership_changes_after_await_do_not_disclose_location(linked,monkeypatch,phase,change):
    db,state=linked
    def revoke():
        if change=='revoke':db.get(EsiToken,1).revoked_at=datetime.now(timezone.utc)
        elif change=='pi':db.add(UserSectionPermission(user_id=1,section='planetary_industry',can_view=False))
        elif change=='navigation':db.add(UserSectionPermission(user_id=1,section='navigation',can_view=False))
        else:db.get(EveCharacter,1).owner_user_id=3
        db.commit()
    if phase=='refresh':
        async def refresh(token):revoke();return 'synthetic-access'
        monkeypatch.setattr(api,'refresh_access_token',refresh)
    else:
        async def read(self,path):revoke();return {'solar_system_id':10}
        monkeypatch.setattr(api.EsiClient,'get',read)
    r=request(client(db));assert r.status_code in [403,404],r.text
    assert 'Demo Home' not in r.text and not state['write']
    if phase=='refresh':assert not state['read']


def test_upstream_location_errors_are_sanitized(linked,monkeypatch):
    db,_=linked
    async def read(self,path):raise HTTPException(502,'PRIVATE UPSTREAM BODY')
    monkeypatch.setattr(api.EsiClient,'get',read)
    r=request(client(db));assert r.status_code==503 and 'PRIVATE' not in r.text


@pytest.mark.parametrize('replace',[False,True])
def test_destination_sends_system_to_exact_selected_character_only_on_post(linked,replace):
    db,state=linked;r=client(db).post(ROOT+'/nearby-destination',json={'character_id':900002,'planet_id':P1,'clear_other_waypoints':replace})
    assert r.status_code==200,r.text
    assert r.json()['destination_id']==10 and r.json()['character_name']=='Pilot 2'
    assert state['refresh']==[2] and not state['read']
    assert state['write']==[('/ui/autopilot/waypoint/',None,{'destination_id':10,'clear_other_waypoints':str(replace).lower(),'add_to_beginning':'false'})]


@pytest.mark.parametrize('change,status',[('foreign',404),('scope',409),('revoked',404),('pi',403),('navigation',403),('planet',422)])
def test_destination_rejects_unauthorized_and_invalid_before_external_write(linked,change,status):
    db,state=linked;body={'character_id':900001,'planet_id':P1}
    if change=='foreign':body['character_id']=900003
    elif change=='scope':db.get(EsiToken,1).scopes=api.LOCATION
    elif change=='revoked':db.get(EsiToken,1).revoked_at=datetime.now(timezone.utc)
    elif change=='planet':body['planet_id']=999999
    else:db.add(UserSectionPermission(user_id=1,section='planetary_industry' if change=='pi' else 'navigation',can_view=False))
    db.commit();assert client(db).post(ROOT+'/nearby-destination',json=body).status_code==status
    assert not state['refresh'] and not state['write']


def test_destination_revocation_during_refresh_stops_external_write(linked,monkeypatch):
    db,state=linked
    async def refresh(token):token.revoked_at=datetime.now(timezone.utc);db.commit();return 'synthetic-access'
    monkeypatch.setattr(api,'refresh_access_token',refresh)
    r=client(db).post(ROOT+'/nearby-destination',json={'character_id':900001,'planet_id':P1})
    assert r.status_code in [403,404] and not state['write']


def test_uncertain_destination_delivery_does_not_claim_success_or_retry(linked,monkeypatch):
    db,state=linked
    async def post(self,*args,**kwargs):state['write'].append('attempt');raise httpx.ReadTimeout('PRIVATE BODY')
    monkeypatch.setattr(api.EsiClient,'post',post)
    r=client(db).post(ROOT+'/nearby-destination',json={'character_id':900001,'planet_id':P1})
    assert r.status_code==503 and 'PRIVATE' not in r.text and 'could not be confirmed' in r.text
    assert state['write']==['attempt']
