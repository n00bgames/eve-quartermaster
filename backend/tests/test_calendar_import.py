import asyncio
from datetime import timedelta
from unittest.mock import AsyncMock
import pytest
from fastapi import HTTPException
from sqlalchemy import func, select
from app.api import calendar_import as api, events, notifications
from app.models import AuditEvent, EsiToken, EveCharacter, Event, UserSectionPermission
from app.models.calendar_import import CalendarImportPreview as Preview, ImportedCalendarEvent as Imported
from app.services import calendar_import as service, esi_refresh
from app.services.events import can_manage_event, event_is_visible
from .test_local_scan import env


@pytest.fixture
def imports(env, monkeypatch):
    e=env;e.current[0]=e.users['director'];e.owner=e.current[0]
    e.character=e.db.scalar(select(EveCharacter).where(EveCharacter.owner_user_id==e.owner.id))
    e.token=e.db.scalar(select(EsiToken).where(EsiToken.character_id==e.character.id))
    e.token.scopes='publicData '+service.SCOPE;e.db.commit();e.reads=[]
    for router in [api.router,events.router,notifications.router]:e.app.include_router(router,prefix='/api')
    monkeypatch.setattr(esi_refresh,'refresh_access_token',AsyncMock(return_value='fixture-not-real'))
    class Client:
        def __init__(self,**kwargs):pass
        async def close(self):pass
        async def get(self,path,params=None):
            e.reads.append((path,params))
            if path.endswith('/calendar/'):
                return [dict(event_id=i,title=f'Demo event {i}',event_date=(service.now()+timedelta(days=2)).isoformat(),event_response='accepted',importance=0) for i in [1001,1002]]
            event_id=int(path.rstrip('/').split('/')[-1])
            return dict(event_id=event_id,title=f'Demo event {event_id}',date=(service.now()+timedelta(days=2)).isoformat(),duration=60,
                text='<b>Moon fleet</b><br>Bring miners &amp; friends',owner_id=123,owner_name='Demo corp',owner_type='corporation',response='accepted',importance=0)
    monkeypatch.setattr(service,'EsiClient',Client)
    return e


def preview(e, detailed=True):
    r=e.client.post('/api/calendar-import/previews',json={'character_id':e.character.id});assert r.status_code==200,r.text
    p=r.json()
    if detailed:
        r=e.client.post(f"/api/calendar-import/previews/{p['preview_id']}/details",json={'event_ids':[1001,1002]});assert r.status_code==200,r.text;p=r.json()
    return p


def finish(e,p,**changes):
    return e.client.post(f"/api/calendar-import/previews/{p['preview_id']}/finalize",json={'event_ids':[1001],**changes})


def test_preview_details_selective_finalize_and_duplicate_protection(imports):
    e=imports;p=preview(e,False)
    assert e.db.scalar(select(func.count()).select_from(Event))==0
    assert not p['events'][0]['detailed'] and finish(e,p).status_code==409
    assert e.client.post(f"/api/calendar-import/previews/{p['preview_id']}/details",json={'event_ids':[999]}).status_code==422
    r=e.client.post(f"/api/calendar-import/previews/{p['preview_id']}/details",json={'event_ids':[1001]});assert r.status_code==200
    assert r.json()['events'][0]['instructions']=='Moon fleet\nBring miners & friends'
    result=finish(e,p);assert result.status_code==200,result.text
    event=result.json()['events'][0];assert result.json()['event_map']=={'1001':event['id']}
    assert event['lifecycle_status']=='draft' and event['audience_kind']=='invite_only'
    assert e.db.scalar(select(func.count()).select_from(Event))==1
    row=e.db.get(Event,event['id']);row.title='Manual edit';e.db.commit()
    again=finish(e,p);assert again.status_code==200 and again.json()['events'][0]['title']=='Manual edit'
    assert e.db.scalar(select(func.count()).select_from(Imported))==1
    assert len(e.reads)==2 and all('/calendar/' in path for path,_ in e.reads)


@pytest.mark.parametrize('role',['host','admin','other'])
def test_other_users_cannot_read_source_previews_or_private_copies(imports,role):
    e=imports;p=preview(e);r=finish(e,p);assert r.status_code==200,r.text;eid=r.json()['events'][0]['id']
    e.current[0]=e.users[role]
    assert e.client.post('/api/calendar-import/previews',json={'character_id':e.character.id}).status_code==404
    assert e.client.post(f"/api/calendar-import/previews/{p['preview_id']}/details",json={'event_ids':[1001]}).status_code==404
    assert finish(e,p).status_code in [403,404]
    assert e.client.get(f'/api/events/{eid}').status_code==404
    assert not can_manage_event(e.db.get(Event,eid),e.current[0],e.db)
    audit=e.client.get('/api/notifications/audit')
    assert audit.status_code==403 or audit.json()==[]
    assert e.client.patch(f'/api/calendar-import/imports/{eid}/sharing',json={'shared':True}).status_code==404


@pytest.mark.parametrize('change,status',[('expired',410),('revoked',409),('optout',409),('permission',403)])
def test_expired_or_revoked_authorization_blocks_finalizing(imports,change,status):
    e=imports;p=preview(e)
    if change=='expired':e.db.get(Preview,p['preview_id']).expires_at=service.now()-timedelta(seconds=1)
    if change=='revoked':e.token.revoked_at=service.now()
    if change=='optout':e.character.sync_opt_out=True
    if change=='permission':e.db.add(UserSectionPermission(user_id=e.owner.id,section='calendar_events',can_view=False))
    e.db.commit();assert finish(e,p).status_code==status
    assert e.db.scalar(select(func.count()).select_from(Event))==0


def test_enrichment_uses_normal_metadata_validation_and_private_edit_audits(imports):
    e=imports;p=preview(e)
    metadata=dict(title='Enriched moon fleet',event_type='mining',lifecycle_status='scheduled',start_at=p['events'][0]['start_at'],
        estimated_duration_minutes=90,operational_area='Demo pocket',route_notes='Scout first',doctrine_mode='freeform',doctrine_manual_name='Mining barges',
        discord_voice_label='Mining channel',discord_voice_url='https://example.com/voice',instructions='Bring crystals',
        audience_kind='all_members',locations=[dict(location_role='formup',system_id=30000142)],
        role_requirements=[dict(role_key='miner',requested_quantity=10)])
    assert finish(e,p,metadata={**metadata,'locations':[]}).status_code==422
    r=finish(e,p,metadata=metadata);assert r.status_code==200,r.text;data=r.json()['events'][0];eid=data['id']
    assert data['estimated_duration_minutes']==90 and data['role_requirements'][0]['requested_quantity']==10
    assert data['discord_voice_label']=='Mining channel' and data['locations'][0]['system_id']==30000142
    assert not event_is_visible(e.db.get(Event,eid),e.users['member'],e.db)
    from app.domain.intel import utc
    update=e.client.patch(f'/api/events/{eid}',json={'title':'Private edited title','expected_updated_at':utc(e.db.get(Event,eid).updated_at).isoformat()});assert update.status_code==200,update.text
    assert all(a.event_kind.startswith('private_calendar_') for a in e.db.scalars(select(AuditEvent)))
    e.current[0]=e.users['admin'];assert e.client.get('/api/notifications/audit').json()==[]
    e.current[0]=e.owner
    assert e.client.patch(f'/api/calendar-import/imports/{eid}/sharing',json={'shared':True}).status_code==200
    assert event_is_visible(e.db.get(Event,eid),e.users['member'],e.db)
    assert not can_manage_event(e.db.get(Event,eid),e.users['admin'],e.db)
    assert finish(e,p,metadata=metadata).status_code==409


def test_bulk_private_and_unknown_source_and_explicit_share_validation(imports):
    e=imports;p=preview(e)
    assert finish(e,p,event_ids=[999]).status_code==409
    assert finish(e,p,share_with_eqm_audience=True).status_code==422
    r=finish(e,p,event_ids=[1001,1002]);assert r.status_code==200,r.text
    assert len(r.json()['events'])==2 and not any(i.shared for i in e.db.scalars(select(Imported)))


def test_minimal_consent_is_bound_to_own_chosen_pilot(imports,monkeypatch):
    from app.api import esi
    e=imports;calls=[]
    monkeypatch.setattr(esi,'build_auth_url',lambda scopes,user,mode: calls.append((scopes,mode)) or {'ready':True,'url':'https://example.com'})
    r=e.client.get(f'/api/calendar-import/characters/{e.character.id}/auth-url');assert r.status_code==200,r.text
    assert set(calls[0][0])=={'publicData',service.SCOPE}
    api.validate_consent_character(e.db,e.owner.id,calls[0][1],e.character.character_id)
    with pytest.raises(HTTPException):api.validate_consent_character(e.db,e.owner.id,calls[0][1],90000000)
    row=Preview(id='page',user_id=e.owner.id,character_id=e.character.id,events=[{'eve_event_id':1000+i} for i in range(49)]+[{'eve_event_id':55}],fetched_at=service.now(),expires_at=service.now()+timedelta(minutes=30))
    assert service.serialize(e.db,e.owner,row)['next_from_event']==55
