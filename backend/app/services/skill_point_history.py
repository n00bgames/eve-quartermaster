"""Observed SP history; scenario estimates never claim to identify injector use."""
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from math import ceil

from fastapi import HTTPException
from sqlalchemy import func, select

from app.models import CharacterSkillSnapshot as Snapshot, EveCharacter, SnapshotRun

MAX_OBSERVATIONS = 60_000


def utc(value):
    return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value.astimezone(timezone.utc)


def summarize(rows, characters, training_sp_per_hour):
    names = {c.id: c.name for c in characters}
    eve_ids = {c.id: c.character_id for c in characters}
    grouped = defaultdict(dict)
    invalid = 0
    # category rows are excluded by the query. Keep only the final observation
    # at an identical timestamp, rather than counting a duplicate as new SP.
    for row in rows:
        if row.total_skill_points < 0 or row.unallocated_skill_points < 0:
            invalid += 1
            continue
        at = utc(row.recorded_at)
        prior = grouped[row.character_id].get(at)
        if prior is None or row.id > prior.id:
            grouped[row.character_id][at] = row
    pilots, events, jumps = [], [], []
    for cid, samples in grouped.items():
        ordered = sorted(samples.items())
        first_at, first = ordered[0]
        last_at, last = ordered[-1]
        comparable = len(ordered) > 1
        trained = last.total_skill_points - first.total_skill_points
        pool = last.unallocated_skill_points - first.unallocated_skill_points
        gain = trained + pool
        hours = (last_at - first_at).total_seconds() / 3600
        allowance = ceil(hours * training_sp_per_hour)
        positive_pool = 0
        max_gap = 0.0
        # Each pilot starts at zero. Adding a new pilot never produces a fake
        # account-wide SP gain equal to that pilot's pre-existing balance.
        events.append((first_at, 0, 0, 0))
        for (previous_at, previous), (at, current) in zip(ordered, ordered[1:]):
            delta_trained = current.total_skill_points - previous.total_skill_points
            delta_pool = current.unallocated_skill_points - previous.unallocated_skill_points
            delta = delta_trained + delta_pool
            gap = (at - previous_at).total_seconds() / 3600
            max_gap = max(max_gap, gap)
            positive_pool += max(0, delta_pool)
            events.append((at, delta, delta_trained, delta_pool))
            if delta:
                jumps.append({'character_id': eve_ids[cid], 'character_name': names[cid],
                              'from_at': previous_at.isoformat(), 'to_at': at.isoformat(),
                              'net_sp_gain': delta, 'trained_sp_gain': delta_trained,
                              'unallocated_sp_gain': delta_pool, 'interval_hours': round(gap, 3)})
        pilots.append({'character_id': eve_ids[cid], 'character_name': names[cid],
                       'first_at': first_at.isoformat(), 'last_at': last_at.isoformat(),
                       'observations': len(ordered), 'comparable': comparable,
                       'first_trained_sp': first.total_skill_points, 'last_trained_sp': last.total_skill_points,
                       'first_unallocated_sp': first.unallocated_skill_points, 'last_unallocated_sp': last.unallocated_skill_points,
                       'net_sp_gain': gain if comparable else None,
                       'trained_sp_gain': trained if comparable else None,
                       'unallocated_sp_gain': pool if comparable else None,
                       'observed_pool_increases': positive_pool if comparable else None,
                       'training_allowance': allowance if comparable else None,
                       'estimated_extra_sp': max(0, gain - allowance) if comparable else None,
                       'covered_hours': round(hours, 3), 'largest_gap_hours': round(max_gap, 3)})
    daily, monthly = {}, defaultdict(lambda: {'net_sp_gain': 0, 'trained_sp_gain': 0, 'unallocated_sp_gain': 0})
    running = [0, 0, 0]
    for at, gain, trained, pool in sorted(events):
        running = [a+b for a,b in zip(running, (gain, trained, pool))]
        day = at.date().isoformat()
        daily[day] = dict(zip(['net_sp_gain', 'trained_sp_gain', 'unallocated_sp_gain'], running))
        for key, value in zip(['net_sp_gain', 'trained_sp_gain', 'unallocated_sp_gain'], (gain, trained, pool)):
            monthly[day[:7]][key] += value
    comparable = [p for p in pilots if p['comparable']]
    fields = ['net_sp_gain','trained_sp_gain','unallocated_sp_gain','observed_pool_increases','training_allowance','estimated_extra_sp']
    summary = {key: sum(p[key] for p in comparable) if comparable else None for key in fields}
    summary.update({'pilots': len(pilots), 'comparable_pilots': len(comparable),
                    'observations': sum(p['observations'] for p in pilots),
                    'coverage_from': min((p['first_at'] for p in pilots), default=None),
                    'coverage_to': max((p['last_at'] for p in pilots), default=None),
                    'largest_gap_hours': max((p['largest_gap_hours'] for p in pilots), default=0),
                    'invalid_observations_ignored': invalid})
    return {'summary': summary, 'pilots': sorted(pilots, key=lambda p: p['character_name'].casefold()),
            'series': [{'date': day, **values} for day, values in sorted(daily.items())],
            'months': [{'month': month, **values} for month, values in sorted(monthly.items())],
            'largest_changes': sorted(jumps, key=lambda j: abs(j['net_sp_gain']), reverse=True)[:12]}


def history(db, user, *, days=365, character_id=None, training_sp_per_hour=2700, now=None):
    now = utc(now or datetime.now(timezone.utc))
    characters = db.scalars(select(EveCharacter).where(EveCharacter.owner_user_id == user.id).order_by(EveCharacter.name)).all()
    selected = [c for c in characters if character_id is None or c.character_id == character_id]
    if character_id is not None and not selected:
        raise HTTPException(404, 'Pilot history is not available')
    ids = [c.id for c in selected]
    query = select(Snapshot).join(SnapshotRun, SnapshotRun.id == Snapshot.snapshot_run_id).where(
        Snapshot.character_id.in_(ids), Snapshot.category_name.is_(None),
        SnapshotRun.source == 'character_skills', SnapshotRun.scope_type == 'character',
        SnapshotRun.scope_id == Snapshot.character_id, SnapshotRun.status.in_(['success','unchanged']),
        Snapshot.recorded_at <= now)
    if days:
        query = query.where(Snapshot.recorded_at >= now - timedelta(days=days))
    rows = db.scalars(query.order_by(Snapshot.recorded_at, Snapshot.id).limit(MAX_OBSERVATIONS+1)).all() if ids else []
    if len(rows) > MAX_OBSERVATIONS:
        raise HTTPException(413, 'Too many observations. Choose one pilot or a shorter period.')
    result = summarize(rows, selected, training_sp_per_hour)
    result.update({'days': days, 'character_id': character_id, 'training_sp_per_hour': training_sp_per_hour,
                   'generated_at': now.isoformat(),
                   'characters': [{'character_id': c.character_id, 'character_name': c.name} for c in characters],
                   'notes': [
                       'Only recorded character skill syncs are used. Unrelated snapshots and category duplicates are excluded.',
                       'Changes are measured between the first and last observations in this period. Missing history and boundary gaps are not interpolated.',
                       'Combined SP is trained plus unallocated SP. Applying saved unallocated SP does not count as another gain.',
                       'Estimated extra SP is max(0, net gain minus continuous training at the chosen rate), calculated per pilot. It can include injectors, rewards or grants; it is not an injector count.',
                       'Accelerators or different historical attributes require a different training assumption. Extractions can conceal additions; zero extra SP does not prove no injections.',
                       'Observed pool increases are only increases visible between syncs. Additions spent before the next sync can be missed. Older snapshots stored unavailable unallocated SP as zero.',
                   ]})
    return result
