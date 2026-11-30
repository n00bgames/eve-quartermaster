import asyncio
from datetime import timedelta
import importlib.util
from pathlib import Path
from unittest.mock import AsyncMock, Mock, patch
import pytest
from sqlalchemy import create_engine, func, inspect, select
from sqlalchemy.orm import Session
from alembic.migration import MigrationContext
from alembic.operations import Operations
from app.api import notification_delivery as api, notifications
from app.models import Base, EsiToken, EveCharacter, EveGroup, EveType, Event, EventUserResponse, PrivateMessage, UserSectionPermission, AuditEvent
from app.models.notification_delivery import NotificationDelivery as Delivery, NotificationPreference as Preference, UndockRule as Rule, UndockTracker as Tracker
from app.services import notification_delivery as service, undocked
from app.domain.intel import utc
from .test_local_scan import env


@pytest.fixture
def alerts(env):
    e = env; e.app.include_router(api.router, prefix='/api'); e.app.include_router(notifications.router, prefix='/api')
    e.current[0] = e.users['member']
    e.character = e.db.scalar(select(EveCharacter).where(EveCharacter.owner_user_id == e.current[0].id))
    e.token = e.db.scalar(select(EsiToken).where(EsiToken.character_id == e.character.id))
    e.token.scopes = 'publicData '+' '.join(sorted(undocked.SCOPES))
    e.db.add(EveGroup(group_id=27, category_id=None, name='Battleship')); e.db.flush()
    # A real ship category is required for rule validation, no other SDE data is needed.
    from app.models import EveCategory
    e.db.add(EveCategory(category_id=6, name='Ship')); e.db.flush()
    e.db.get(EveGroup, 27).category_id = 6
    e.db.add_all([EveType(type_id=644, group_id=27, name='Typhoon'), EveType(type_id=645, group_id=27, name='Tempest')]); e.db.commit()
    e.factory = lambda: Session(e.db.bind, expire_on_commit=False)
    undocked._access.clear(); undocked._online.clear()
    yield e
    undocked._access.clear(); undocked._online.clear()


def create_rule(e, **overrides):
    body = dict(name='Battleship reminder', character_id=e.character.id, filter_kind='class', filter_id=27,
        duration_seconds=60, enabled=True, browser=True, email=False, **{})
    body.update(overrides)
    response = e.client.post('/api/notification-delivery/undocked/rules', json=body)
    assert response.status_code == 201, response.text
    return e.db.scalar(select(Rule).order_by(Rule.id.desc()))


def tracker(e):
    return e.db.scalar(select(Tracker).where(Tracker.character_id == e.character.id))


def observed(e, t, seconds=0, state='undocked', tid=644, at=None):
    undocked.observe(e.db, t, {'state':state, 'ship_type_id':tid}, (at or service.now())+timedelta(seconds=seconds)); e.db.commit()


def enable_source(e, source, **overrides):
    data=dict(enabled=True, browser=True, email=False, lead_minutes=15, calendar_scope='attending'); data.update(overrides)
    r=e.client.put('/api/notification-delivery/settings/'+source, json=data)
    assert r.status_code==200,r.text
    return e.db.scalar(select(Preference).where(Preference.user_id==e.current[0].id,Preference.source==source))


def test_defaults_are_private_and_no_collection_without_rules(alerts):
    e=alerts
    r=e.client.get('/api/notification-delivery/settings'); assert r.status_code==200 and r.headers['cache-control']=='private, no-store'
    assert all(not p['enabled'] and not p['browser'] and not p['email'] for p in r.json()['sources'])
    assert r.json()['push_status']=='planned'
    data=e.client.get('/api/notification-delivery/undocked').json()
    assert data['rules']==[] and len(data['characters'])==1 and data['characters'][0]['authorized']
    assert e.db.scalar(select(func.count()).select_from(Tracker))==0


@pytest.mark.parametrize('role',['host','admin','director','other'])
def test_staff_cannot_manage_or_inspect_other_pilots(alerts,role):
    e=alerts;r=create_rule(e);e.current[0]=e.users[role]
    own=e.client.get('/api/notification-delivery/undocked').json()
    assert own['rules']==[] and all(c['id']!=e.character.id for c in own['characters'])
    body=dict(name='stolen',character_id=e.character.id,filter_kind='any',enabled=True)
    assert e.client.post('/api/notification-delivery/undocked/rules',json=body).status_code==404
    assert e.client.delete(f'/api/notification-delivery/undocked/rules/{r.id}').status_code==404
    assert e.client.get(f'/api/notification-delivery/undocked/characters/{e.character.id}/auth-url').status_code==404


def test_rules_filter_duration_dedupe_and_reset(alerts):
    e=alerts;create_rule(e);t=tracker(e);at=service.now()-timedelta(seconds=61)
    observed(e,t,at=at);observed(e,t,30,at=at)
    assert e.db.scalar(select(func.count()).select_from(Delivery))==0
    observed(e,t,61,at=at);observed(e,t,62,at=at)
    assert e.db.scalar(select(func.count()).select_from(Delivery))==1
    observed(e,t,63,state='docked',at=at); assert t.episode is None
    observed(e,t,64,at=at);observed(e,t,125,at=at)
    assert e.db.scalar(select(func.count()).select_from(Delivery))==2
    observed(e,t,126,tid=645,at=at);assert utc(t.undocked_since)==at+timedelta(seconds=126)
    observed(e,t,300,tid=645,at=at);assert utc(t.undocked_since)==at+timedelta(seconds=300)
    observed(e,t,301,state='offline',at=at);assert t.episode is None


def test_hull_mismatch_and_stale_duplicate_samples_do_not_alert(alerts):
    e=alerts;create_rule(e,filter_kind='hull',filter_id=645);t=tracker(e);at=service.now()-timedelta(seconds=65)
    observed(e,t,at=at);observed(e,t,61,at=at);observed(e,t,30,tid=645,at=at)
    assert t.ship_type_id==644 and e.db.scalar(select(func.count()).select_from(Delivery))==0


def test_permission_scope_revocation_and_optout_stop_tracking_and_queued_alerts(alerts):
    e=alerts;rule=create_rule(e,duration_seconds=0);t=tracker(e);observed(e,t)
    d=e.db.scalar(select(Delivery));assert service.payload(e.db,d)
    e.token.revoked_at=service.now();e.db.commit()
    assert service.payload(e.db,d) is None
    undocked.reconcile(e.db,e.current[0].id);assert not t.enabled
    e.token.revoked_at=None;e.character.sync_opt_out=True;e.db.commit()
    assert e.client.post('/api/notification-delivery/undocked/rules',json=dict(name='blocked',character_id=e.character.id,enabled=True)).status_code==409
    assert e.client.get(f'/api/notification-delivery/undocked/characters/{e.character.id}/auth-url').status_code==404
    e.db.add(UserSectionPermission(user_id=e.current[0].id,section='undocked_reporter',can_view=False));e.db.commit()
    assert e.client.get('/api/notification-delivery/undocked').status_code==403
    assert e.client.get('/api/notification-delivery/browser?after_id=0').json()['items']==[]
    assert e.client.get('/api/notifications').json()['events']==[]
    # Revocation never prevents deleting your own rule.
    assert e.client.delete(f'/api/notification-delivery/undocked/rules/{rule.id}').status_code==200


def test_validation_and_smtp_unavailable_are_actionable(alerts):
    e=alerts
    for extra in [dict(duration_seconds=-1),dict(filter_kind='hull',filter_id=123),dict(filter_kind='any',filter_id=644)]:
        r=e.client.post('/api/notification-delivery/undocked/rules',json={'name':'bad',**extra});assert r.status_code==422
    with patch.object(service,'smtp_ready',return_value=False):
        assert e.client.put('/api/notification-delivery/settings/private_message',json={'enabled':True,'email':True}).status_code==409
        assert e.client.post('/api/notification-delivery/undocked/rules',json=dict(name='email',enabled=True,email=True)).status_code==409
    e.current[0]=None;assert e.client.get('/api/notification-delivery/settings').status_code==401


def test_consent_is_minimal_and_bound_to_same_owner_character(alerts,monkeypatch):
    e=alerts
    from app.api import esi
    monkeypatch.setattr(esi,'build_auth_url',lambda scopes,user,mode:{'scopes':scopes,'mode':mode})
    r=e.client.get(f'/api/notification-delivery/undocked/characters/{e.character.id}/auth-url').json()
    assert set(r['scopes'])==undocked.SCOPES|{'publicData'}
    api.validate_consent_character(e.db,e.current[0].id,r['mode'],e.character.character_id)
    with pytest.raises(Exception):api.validate_consent_character(e.db,e.current[0].id,r['mode'],1)


def test_browser_feed_owns_source_checks_and_no_initial_replay(alerts):
    e=alerts;create_rule(e,duration_seconds=0);observed(e,tracker(e))
    initial=e.client.get('/api/notification-delivery/browser').json();assert initial['items']==[] and initial['cursor']>0
    items=e.client.get('/api/notification-delivery/browser?after_id=0').json()['items'];assert len(items)==1
    e.current[0]=e.users['admin'];assert e.client.get('/api/notification-delivery/browser?after_id=0').json()['items']==[]
    assert not any(r['event_kind']=='undocked_reminder' for r in e.client.get('/api/notifications/audit').json())


def test_pm_requires_recipient_permission_unread_not_deleted_and_no_old_backfill(alerts):
    e=alerts;pref=enable_source(e,'private_message');pref.enabled_since=service.now()-timedelta(minutes=1)
    old=PrivateMessage(sender_user_id=e.users['other'].id,recipient_user_id=e.current[0].id,subject='old',body='secret',created_at=service.now()-timedelta(days=2))
    msg=PrivateMessage(sender_user_id=e.users['other'].id,recipient_user_id=e.current[0].id,subject='new subject',body='private content')
    e.db.add_all([old,msg]);e.db.commit();service.collect(e.db,service.now());service.collect(e.db,service.now())
    d=e.db.scalar(select(Delivery));assert d.source_id==msg.id and service.payload(e.db,d)['body']=='new subject'
    assert 'private content' not in str(e.client.get('/api/notification-delivery/browser?after_id=0').json())
    msg.is_read=True;e.db.commit();assert service.payload(e.db,d) is None
    msg.is_read=False;msg.recipient_deleted_at=service.now();e.db.commit();assert service.payload(e.db,d) is None


def test_calendar_reminders_audience_rsvp_reschedule_and_revocation(alerts):
    e=alerts;pref=enable_source(e,'calendar');at=service.now()
    event=Event(title='Private op',event_type='fleet',lifecycle_status='scheduled',start_at=at+timedelta(minutes=10),audience_kind='invite_only',created_by_user_id=e.users['other'].id)
    e.db.add(event);e.db.commit();service.collect(e.db,at);assert e.db.scalar(select(func.count()).select_from(Delivery))==0
    response=EventUserResponse(event_id=event.id,user_id=e.current[0].id,status='going');e.db.add(response);e.db.commit()
    service.collect(e.db,at);service.collect(e.db,at);d=e.db.scalar(select(Delivery));assert d and d.source=='calendar'
    event.start_at+=timedelta(minutes=1);e.db.commit();assert service.payload(e.db,d) is None
    service.collect(e.db,at);assert e.db.scalar(select(func.count()).select_from(Delivery))==2
    event.lifecycle_status='cancelled';e.db.commit();assert all(service.payload(e.db,r) is None for r in e.db.scalars(select(Delivery)))
    e.db.delete(response);e.db.commit();assert e.client.get('/api/notification-delivery/settings').json()['recent']==[]


def test_email_retry_claim_and_permission_recheck_never_send_to_old_owner(alerts):
    e=alerts;create_rule(e,duration_seconds=0);r=e.db.scalar(select(Rule));r.email=True;e.current[0].email='pilot@example.test';e.db.commit()
    observed(e,tracker(e));d=e.db.scalar(select(Delivery));assert d.email_state=='pending'
    sender=Mock(side_effect=RuntimeError('private smtp text'))
    asyncio.run(service.deliver_email(d.id,e.factory,sender));e.db.expire_all();d=e.db.get(Delivery,d.id)
    assert d.email_state=='retry' and d.attempts==1 and sender.call_count==1
    d.next_attempt_at=service.now()-timedelta(seconds=1);e.character.owner_user_id=e.users['other'].id;e.db.commit()
    asyncio.run(service.deliver_email(d.id,e.factory,sender));e.db.expire_all()
    assert e.db.get(Delivery,d.id).email_state=='skipped' and sender.call_count==1


def test_sampler_poll_rechecks_pause_after_fetch_and_keeps_rotated_credential(alerts):
    e=alerts;create_rule(e);t=tracker(e)
    async def fetch(*args):
        with e.factory() as db:
            row=db.get(Tracker,t.id);row.enabled=False;row.lease_token=None;row.lease_until=None;db.commit()
        return {'state':'undocked','ship_type_id':644,'delay':5}
    refresh=AsyncMock(return_value=('temporary','rotated',service.now()+timedelta(minutes=10)))
    asyncio.run(undocked.poll(t.id,e.factory,fetch,refresh));e.db.expire_all()
    assert e.db.get(EsiToken,e.token.id).encrypted_refresh_token=='rotated'
    assert not e.db.get(Tracker,t.id).enabled and e.db.scalar(select(func.count()).select_from(Delivery))==0


def test_sampler_distinguishes_offline_station_and_structure_docking(monkeypatch):
    class Client:
        def __init__(self,access_token):pass
        async def close(self):pass
        async def get_with_headers(self,path):
            if path.endswith('/online/'):return {'online':True},{'cache-control':'max-age=5'}
            if path.endswith('/location/'):return {'solar_system_id':30000142,'structure_id':123456},{'cache-control':'max-age=5'}
            raise AssertionError('Docked ships do not need a ship read')
    monkeypatch.setattr(undocked,'EsiClient',Client);undocked._online.clear()
    result=asyncio.run(undocked.fetch_sample('secret',9001,('fixture',1)))
    assert result['state']=='docked' and not any(k in result for k in ['structure_id','solar_system_id'])


def test_structure_deliveries_keep_selected_audience_and_recheck_role_revocation(alerts):
    from uuid import uuid4
    from app.models import ManualPos
    from app.models.structure_timer import StructureTimerConfig, StructureTimer, StructureTimerDelivery
    e=alerts;user=e.current[0];at=service.now();owner=e.users['director']
    e.db.add(UserSectionPermission(user_id=user.id,section='structures',can_view=True));e.db.commit()
    pref=enable_source(e,'structure');pref.enabled_since=at-timedelta(minutes=1)
    pos=ManualPos(id=str(uuid4()),owner_user_id=owner.id,name='Demo tower',tower_type='Caldari Control Tower',
        corporation_name='Demo Logistics',location='Demo system',state='online',fuel_blocks=80,fuel_per_hour=40,stront_per_hour=400,
        observed_at=at,notes='NEVER EXPOSE THIS',version=1,created_at=at,updated_at=at)
    e.db.add(pos);e.db.flush()
    config=StructureTimerConfig(owner_user_id=owner.id,source='manual',source_id=pos.id,token_key=0,
        enabled=True,roles=['member'],minutes=[60],version=1,status='Tracking')
    event=Event(title='Fuel deadline',event_type='other',lifecycle_status='scheduled',start_at=at+timedelta(minutes=10),created_by_user_id=owner.id)
    e.db.add_all([config,event]);e.db.flush()
    timer=StructureTimer(config_id=config.id,kind='fuel',generation=1,deadline=event.start_at,event_id=event.id)
    notice=AuditEvent(event_kind='structure_timer',title=event.title,body='Fuel estimate; verify in game',recipient_user_id=user.id)
    e.db.add_all([timer,notice]);e.db.flush()
    original=StructureTimerDelivery(timer_id=timer.id,generation=1,minutes=60,user_id=user.id,notice_id=notice.id,dismissed=False)
    e.db.add(original);e.db.commit();service.collect(e.db,at);service.collect(e.db,at)
    delivery=e.db.scalar(select(Delivery));assert delivery.source=='structure'
    assert service.payload(e.db,delivery)['body']==notice.body
    assert 'NEVER EXPOSE' not in str(e.client.get('/api/notification-delivery/browser?after_id=0').json())
    e.current[0]=e.users['admin'];assert e.client.get('/api/notification-delivery/browser?after_id=0').json()['items']==[]
    assert e.client.get('/api/notifications/audit').json()==[]
    e.current[0]=user;config.roles=['officer'];e.db.commit()
    assert service.payload(e.db,delivery) is None
    assert e.client.get('/api/notifications').json()['events']==[]


def test_email_success_is_durable_and_lease_prevents_duplicate_send(alerts):
    e=alerts;create_rule(e,duration_seconds=0);rule=e.db.scalar(select(Rule));rule.email=True;e.current[0].email='pilot@example.test';e.db.commit()
    observed(e,tracker(e));delivery=e.db.scalar(select(Delivery));sender=Mock()
    asyncio.run(service.deliver_email(delivery.id,e.factory,sender))
    asyncio.run(service.deliver_email(delivery.id,e.factory,sender));e.db.expire_all()
    assert sender.call_count==1 and e.db.get(Delivery,delivery.id).email_state=='sent'


def test_lost_calendar_or_structure_section_cannot_enable_delivery(alerts):
    e=alerts
    assert e.client.put('/api/notification-delivery/settings/structure',json={'enabled':True}).status_code==403
    e.db.add(UserSectionPermission(user_id=e.current[0].id,section='calendar_events',can_view=False));e.db.commit()
    assert e.client.put('/api/notification-delivery/settings/calendar',json={'enabled':True}).status_code==403
    assert e.client.put('/api/notification-delivery/settings/calendar',json={'enabled':False}).status_code==200


def test_migration_creates_indexes_and_refuses_destructive_downgrade():
    engine=create_engine('sqlite://')
    tables={'notification_preferences','notification_deliveries','undock_rules','undock_trackers','moon_drill_schedules','calendar_import_previews','imported_calendar_events'}
    Base.metadata.create_all(engine,tables=[t for t in Base.metadata.sorted_tables if t.name not in tables])
    path=Path(__file__).parents[1]/'alembic/versions/0113_notification_delivery.py'
    spec=importlib.util.spec_from_file_location('notif_migration',path);module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    with engine.begin() as connection:
        with Operations.context(MigrationContext.configure(connection)):
            module.upgrade();assert tables<=set(inspect(connection).get_table_names())
            connection.execute(Rule.__table__.insert().values(user_id=1,name='keep',filter_kind='any',duration_seconds=60,enabled=False,browser=False,email=False))
            with pytest.raises(RuntimeError):module.downgrade()
            connection.execute(Rule.__table__.delete());module.downgrade()
            assert not tables & set(inspect(connection).get_table_names())
    engine.dispose()
