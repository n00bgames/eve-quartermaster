from datetime import datetime,timedelta,timezone
import pytest
from sqlalchemy import select
from app.api import events
from app.models import Event,EveCharacter,UserSectionPermission
from app.models.calendar_import import ImportedCalendarEvent
from app.models.moon_schedule import MoonDrillSchedule
from .test_local_scan import env


@pytest.fixture
def carousel(env):
    env.app.include_router(events.router,prefix='/api')
    return env


def add(e,title,minutes=60,**extra):
    row=Event(title=title,event_type='other',lifecycle_status='scheduled',start_at=datetime.now(timezone.utc)+timedelta(minutes=minutes),
        created_by_user_id=e.users['director'].id,audience_kind='all_members')
    for key,value in extra.items():setattr(row,key,value)
    e.db.add(row);e.db.flush();return row


def test_five_nearest_scheduled_events_and_effective_formup_order(carousel):
    e=carousel;at=datetime.now(timezone.utc)
    add(e,'Started already',-1);add(e,'Draft',1,lifecycle_status='draft');add(e,'Cancelled',1,lifecycle_status='cancelled')
    add(e,'Completed',1,lifecycle_status='completed');add(e,'In progress',1,lifecycle_status='in_progress')
    for i in range(7):add(e,f'Upcoming {i}',60+i)
    add(e,'Early formup',200,formup_at=at+timedelta(minutes=30));e.db.commit()
    r=e.client.get('/api/events/upcoming');assert r.status_code==200,r.text
    assert [v['title'] for v in r.json()]==['Early formup','Upcoming 0','Upcoming 1','Upcoming 2','Upcoming 3']
    assert r.headers['cache-control']=='private, no-store'
    assert isinstance(e.client.get('/api/events/next').json(),dict)


def test_visibility_is_applied_before_limit_across_candidate_pages(carousel):
    e=carousel
    for i in range(105):add(e,f'Private {i}',5,audience_kind='invite_only')
    for i in range(7):add(e,f'Visible {i}',60+i)
    e.db.commit();r=e.client.get('/api/events/upcoming');assert r.status_code==200,r.text
    assert [v['title'] for v in r.json()]==[f'Visible {i}' for i in range(5)]
    assert 'Private' not in r.text


def test_calendar_permission_and_authentication_are_required(carousel):
    e=carousel;add(e,'Upcoming');e.db.commit()
    e.db.add(UserSectionPermission(user_id=e.current[0].id,section='calendar_events',can_view=False));e.db.commit()
    assert e.client.get('/api/events/upcoming').status_code==403
    e.current[0]=None;assert e.client.get('/api/events/upcoming').status_code==401


def test_private_import_and_moon_audience_stay_scoped(carousel):
    e=carousel;owner=e.users['director'];private=add(e,'Private imported briefing')
    character=e.db.scalar(select(EveCharacter).where(EveCharacter.owner_user_id==owner.id))
    e.db.add(ImportedCalendarEvent(user_id=owner.id,character_id=character.id,eve_event_id=100,event_id=private.id,shared=False,source_metadata={},imported_at=datetime.now(timezone.utc)))
    moon=add(e,'Moon pop')
    e.db.add(MoonDrillSchedule(owner_user_id=owner.id,structure_name='Demo Athanor',moon='Demo moon',action='fracture_chunk',scheduled_at=moon.start_at,
        status='planned',roles=['member'],details='',version=1,event_id=moon.id))
    e.db.add(UserSectionPermission(user_id=e.current[0].id,section='structures',can_view=True));e.db.commit()
    assert [v['title'] for v in e.client.get('/api/events/upcoming').json()]==['Moon pop']
    e.db.scalar(select(UserSectionPermission).where(UserSectionPermission.user_id==e.current[0].id,UserSectionPermission.section=='structures')).can_view=False;e.db.commit()
    assert e.client.get('/api/events/upcoming').json()==[]
    e.current[0]=e.users['admin'];assert e.client.get('/api/events/upcoming').json()==[]


def test_empty_calendar_has_an_empty_feed(carousel):
    assert carousel.client.get('/api/events/upcoming').json()==[]
