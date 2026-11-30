from datetime import timedelta
import pytest
from sqlalchemy import func, select
from app.api import moon_schedules as api, events as events_api, notification_delivery as delivery_api
from app.models import Event, UserSectionPermission
from app.models.moon_schedule import MoonDrillSchedule
from app.models.notification_delivery import NotificationDelivery, NotificationPreference
from app.services import notification_delivery
from app.services.events import event_is_visible, can_manage_event
from .test_local_scan import env


@pytest.fixture
def moons(env):
    e=env;e.current[0]=e.users['director'];e.owner=e.current[0]
    for router in [api.router,events_api.router,delivery_api.router]:e.app.include_router(router,prefix='/api')
    return e


def payload(**changes):
    data=dict(structure_name='Demo Athanor',moon='Demo System V Moon 3',action='fracture_chunk',
        scheduled_at=(api.now()+timedelta(days=2)).isoformat(),chunk_ready_at=(api.now()+timedelta(days=1)).isoformat(),
        roles=['officer'],details='Bring mining ships',version=0,status='planned')
    data.update(changes);return data


def create(e,**changes):
    r=e.client.post('/api/structures/moon-schedules',json=payload(**changes));assert r.status_code==201,r.text
    return r.json()


def test_manual_plan_before_online_structure_creates_one_scoped_calendar_event(moons):
    e=moons;r=create(e)
    assert r['structure_id'] is None and r['event_id']>0
    event=e.db.get(Event,r['event_id']);assert event.event_type=='mining' and event.lifecycle_status=='scheduled'
    assert event_is_visible(event,e.owner,e.db) and not can_manage_event(event,e.owner,e.db)
    assert 'does not fire' in event.instructions
    response=e.client.get('/api/events/next');assert response.status_code==200 and response.json()['id']==event.id
    assert e.client.get('/api/structures/moon-schedules').headers['cache-control']=='private, no-store'


@pytest.mark.parametrize('role',['host','admin','member','other'])
def test_no_staff_audience_or_other_owner_management_bypass(moons,role):
    e=moons;r=create(e);e.current[0]=e.users[role]
    assert not event_is_visible(e.db.get(Event,r['event_id']),e.current[0],e.db)
    if role in ['member','other']:
        assert e.client.get('/api/structures/moon-schedules').status_code==403
    else:
        assert e.client.get('/api/structures/moon-schedules').json()['rows']==[]
    assert e.client.put(f"/api/structures/moon-schedules/{r['id']}",json=payload(version=r['version'])).status_code in [403,404]
    assert e.client.get('/api/events/next').json() is None


def test_selected_role_and_section_revocation_restrict_source_and_calendar(moons):
    e=moons;r=create(e,roles=['member']);member=e.users['member']
    e.db.add(UserSectionPermission(user_id=member.id,section='structures',can_view=True));e.db.commit();e.current[0]=member
    assert len(e.client.get('/api/structures/moon-schedules').json()['rows'])==1
    assert e.client.get('/api/events/next').json()['id']==r['event_id']
    e.db.add(UserSectionPermission(user_id=member.id,section='calendar_events',can_view=False));e.db.commit()
    assert e.client.get('/api/structures/moon-schedules').json()['rows']==[]
    assert not event_is_visible(e.db.get(Event,r['event_id']),member,e.db)


def test_reschedule_updates_same_event_and_stale_edits_are_rejected(moons):
    e=moons;r=create(e);changed=payload(scheduled_at=(api.now()+timedelta(days=3)).isoformat(),version=r['version'])
    res=e.client.put(f"/api/structures/moon-schedules/{r['id']}",json=changed);assert res.status_code==200,res.text
    assert res.json()['event_id']==r['event_id'] and res.json()['version']==2
    assert e.db.scalar(select(func.count()).select_from(Event))==1
    assert e.client.put(f"/api/structures/moon-schedules/{r['id']}",json=changed).status_code==409
    changed.update(version=2,status='cancelled');assert e.client.put(f"/api/structures/moon-schedules/{r['id']}",json=changed).status_code==200
    assert e.db.get(Event,r['event_id']).lifecycle_status=='cancelled'
    assert e.client.get('/api/events/next').json() is None


def test_firing_validation_and_extraction_start_choice(moons):
    e=moons
    for changes in [dict(scheduled_at='2026-01-01T00:00:00Z'),dict(scheduled_at='2027-01-01T12:00:00'),
                    dict(chunk_ready_at=(api.now()+timedelta(days=3)).isoformat()),dict(roles=['made_up_role'])]:
        assert e.client.post('/api/structures/moon-schedules',json=payload(**changes)).status_code==422
    r=create(e,action='start_extraction',chunk_ready_at=None)
    assert 'Start moon extraction' in e.db.get(Event,r['event_id']).title


def test_moon_calendar_reminder_uses_delivery_settings_and_live_audience(moons):
    e=moons;r=create(e,scheduled_at=(api.now()+timedelta(minutes=10)).isoformat(),chunk_ready_at=None)
    pref=NotificationPreference(user_id=e.owner.id,source='calendar',enabled=True,browser=True,email=False,
        lead_minutes=15,calendar_scope='attending',enabled_since=api.now());e.db.add(pref);e.db.commit()
    notification_delivery.collect(e.db,api.now());delivery=e.db.scalar(select(NotificationDelivery));assert delivery and delivery.source_id==r['event_id']
    assert notification_delivery.payload(e.db,delivery)
    e.db.add(UserSectionPermission(user_id=e.owner.id,section='structures',can_view=False));e.db.commit()
    assert notification_delivery.payload(e.db,delivery) is None
