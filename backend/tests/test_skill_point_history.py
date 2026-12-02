from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import patch

import pytest
from sqlalchemy import func, select

from app.api import skill_point_history as api
from app.models import CharacterSkillSnapshot as S, EveCharacter, SnapshotMetric, SnapshotRun, UserSectionPermission, EsiToken
from app.services import analytics
from app.services.skill_point_history import history, summarize
from .test_local_scan import env

NOW = datetime(2026,12,1,20,tzinfo=timezone.utc)


def point(id, at, trained, pool=0, cid=1):
    return SimpleNamespace(id=id, recorded_at=at, total_skill_points=trained, unallocated_skill_points=pool, character_id=cid)


def pilot(id=1):
    return SimpleNamespace(id=id, character_id=9000+id, name=f'Demo Pilot {id}')


def test_allocating_saved_pool_is_not_a_second_gain():
    result=summarize([point(1,NOW,1000000,500000),point(2,NOW+timedelta(days=1),1500000,0)],[pilot()],2700)
    assert result['summary']['net_sp_gain']==0
    assert result['summary']['estimated_extra_sp']==0
    assert result['summary']['trained_sp_gain']==500000 and result['summary']['unallocated_sp_gain']==-500000


def test_rate_scenario_includes_pool_and_retains_negative_extractions():
    result=summarize([point(1,NOW,1000000),point(2,NOW+timedelta(days=1),1000000,500000)],[pilot()],2700)
    assert result['summary']['net_sp_gain']==500000
    assert result['summary']['observed_pool_increases']==500000
    assert result['summary']['estimated_extra_sp']==435200
    removed=summarize([point(1,NOW,1000000),point(2,NOW+timedelta(days=1),500000)],[pilot()],2700)
    assert removed['summary']['net_sp_gain']==-500000 and removed['summary']['estimated_extra_sp']==0


def test_new_pilot_baseline_is_not_account_growth_and_months_sum_to_net():
    rows=[point(1,NOW,1000),point(2,NOW+timedelta(days=1),2000),point(3,NOW+timedelta(days=30),200000000,cid=2),point(4,NOW+timedelta(days=31),200005000,cid=2)]
    result=summarize(rows,[pilot(),pilot(2)],0)
    assert result['summary']['net_sp_gain']==6000
    assert result['series'][-1]['net_sp_gain']==6000
    assert sum(m['net_sp_gain'] for m in result['months'])==6000
    assert result['summary']['estimated_extra_sp']==6000


def test_duplicates_bad_rows_and_single_observation_do_not_invent_gains():
    result=summarize([point(1,NOW,1000),point(2,NOW,2000),point(3,NOW+timedelta(days=1),-1)],[pilot()],2700)
    assert result['summary']['observations']==1 and result['summary']['net_sp_gain'] is None
    assert result['pilots'][0]['first_trained_sp']==2000
    assert result['summary']['invalid_observations_ignored']==1
    assert summarize([],[],2700)['summary']['estimated_extra_sp'] is None


def owner_character(e, role='member'):
    return e.db.scalar(select(EveCharacter).where(EveCharacter.owner_user_id==e.users[role].id))


def observation(e, c, at, total, pool=0, source='character_skills', category=None, status='success', scope_id=None):
    run=SnapshotRun(source=source,scope_type='character',scope_id=c.id if scope_id is None else scope_id,status=status,started_at=at,completed_at=at)
    e.db.add(run);e.db.flush()
    row=S(snapshot_run_id=run.id,character_id=c.id,character_eve_id=c.character_id,character_name=c.name,total_skill_points=total,unallocated_skill_points=pool,recorded_at=at,category_name=category)
    e.db.add(row);e.db.commit();return row


def test_only_genuine_successful_skill_totals_are_counted(env):
    e=env;c=owner_character(e)
    observation(e,c,NOW-timedelta(days=5),1000000)
    observation(e,c,NOW,2000000)
    for extra in [dict(source='character_assets'),dict(category='Spaceship Command'),dict(status='failed'),dict(scope_id=c.id+999)]:
        observation(e,c,NOW-timedelta(days=1),90000000,**extra)
    observation(e,c,NOW+timedelta(days=1),99000000)
    result=history(e.db,e.users['member'],days=365,now=NOW)
    assert result['summary']['observations']==2 and result['summary']['net_sp_gain']==1000000


def test_missing_window_boundaries_are_not_interpolated(env):
    e=env;c=owner_character(e)
    observation(e,c,NOW-timedelta(days=50),1000000)
    observation(e,c,NOW,3000000)
    assert history(e.db,e.users['member'],days=30,now=NOW)['summary']['net_sp_gain'] is None
    assert history(e.db,e.users['member'],days=0,now=NOW)['summary']['net_sp_gain']==2000000


def test_owner_isolation_even_for_host_and_history_survives_token_revocation(env):
    e=env;e.app.include_router(api.router,prefix='/api');mine=owner_character(e);other=owner_character(e,'other')
    observation(e,mine,NOW-timedelta(days=1),1000000);observation(e,mine,NOW,2000000);observation(e,other,NOW,90000000)
    e.db.scalar(select(EsiToken).where(EsiToken.character_id==mine.id)).revoked_at=NOW;mine.sync_opt_out=True;e.db.commit()
    result=e.client.get('/api/esi/skill-point-history?days=0')
    assert result.status_code==200 and result.headers['cache-control']=='private, no-store'
    assert len(result.json()['characters'])==1 and result.json()['pilots'][0]['character_id']==mine.character_id
    assert e.client.get(f'/api/esi/skill-point-history?character_id={other.character_id}').status_code==404
    e.current[0]=e.users['host']
    assert e.client.get(f'/api/esi/skill-point-history?character_id={mine.character_id}').status_code==404
    e.current[0]=None;assert e.client.get('/api/esi/skill-point-history').status_code==401


@pytest.mark.parametrize('query',['days=-1','days=3651','training_sp_per_hour=-1','training_sp_per_hour=nan','training_sp_per_hour=inf','training_sp_per_hour=20001','character_id=0'])
def test_invalid_controls_are_rejected(env,query):
    e=env;e.app.include_router(api.router,prefix='/api')
    assert e.client.get('/api/esi/skill-point-history?'+query).status_code==422


def test_skills_section_denial_and_query_limit_are_enforced(env,monkeypatch):
    e=env;e.app.include_router(api.router,prefix='/api');c=owner_character(e)
    observation(e,c,NOW-timedelta(days=1),1);observation(e,c,NOW,2)
    import app.services.skill_point_history as service
    monkeypatch.setattr(service,'MAX_OBSERVATIONS',1)
    assert e.client.get('/api/esi/skill-point-history?days=0').status_code==413
    e.db.add(UserSectionPermission(user_id=e.users['member'].id,section='skills',can_view=False));e.db.commit()
    assert e.client.get('/api/esi/skill-point-history?days=0').status_code==403


@pytest.mark.parametrize('mode',[analytics.RETENTION_MODE_FULL,analytics.RETENTION_MODE_CHANGES])
def test_changed_pool_is_retained_inside_hour_but_identical_sync_reuses_checkpoint(env,mode):
    e=env;c=owner_character(e);c.total_skill_points=1000000;c.unallocated_skill_points=0;e.db.commit()
    with patch.object(analytics,'analytics_retention_mode',return_value=mode):
        first=analytics.create_snapshot(e.db,scope_type='character',scope_id=c.id,source='character_skills');e.db.commit()
        c.unallocated_skill_points=500000;e.db.commit()
        second=analytics.create_snapshot(e.db,scope_type='character',scope_id=c.id,source='character_skills');e.db.commit()
        same=analytics.create_snapshot(e.db,scope_type='character',scope_id=c.id,source='character_skills');e.db.commit()
    assert first.id!=second.id and same.id==second.id
    assert e.db.scalar(select(func.count()).select_from(S).where(S.category_name.is_(None),S.character_id==c.id))==2
    assert e.db.scalar(select(SnapshotMetric.metric_value).where(SnapshotMetric.snapshot_run_id==second.id,SnapshotMetric.metric_key=='skill_points.unallocated'))==500000
