"""Bounded PI rankings with explicit public-community and owner-survey projections."""
import time
from sqlalchemy import select
from app.models import EveType, EveSystem
from app.models.pi_resources import PiResourceProvider
from app.services.pi_resource_catalog import RESOURCE_NAMES, catalog, nearby_systems, normalized
from app.services.pi_resource_provider import TTL, provider_status
from app.services.pi_resource_surveys import visible_surveys, latest_cells, latest_sizes, resolve_cells, resolve_size
from app.services.navigation import security_band


def resource_key(value):
    aliases = {normalized(k): k for k in RESOURCE_NAMES} | {normalized(v): k for k, v in RESOURCE_NAMES.items()}
    key = aliases.get(normalized(value))
    if key is None:
        raise ValueError('Choose a P0 resource: ' + ', '.join(RESOURCE_NAMES.values()))
    return key


def search(db, *, owner_id=None, q='', center='', jumps=3, resource='', metric='density', limit=5, exact=False, security=None):
    """No owner means public SDE/community data only; never read manual surveys."""
    resource = resource_key(resource) if resource else ''
    center, q = center.strip(), q.strip()
    if exact and not q:
        raise ValueError('An exact planet lookup requires a planet name')
    distances = nearby_systems(db, center, jumps) if center else None
    origin = None
    if distances is not None:
        system = db.get(EveSystem, next(k for k, v in distances.items() if v == 0))
        origin = dict(system_id=system.system_id, name=system.name)
    identities = catalog(db)
    security_bands = {'high': {'highsec'}, 'low': {'lowsec'}, 'null': {'nullsec'}, 'no_null': {'highsec', 'lowsec'}}
    if security not in set(security_bands) | {None}:
        raise ValueError("Choose a security filter: high, low, null or no_null")
    planets = [p for p in identities
        if (distances is None or p['system_id'] in distances)
        and (security is None or security_band(p.get('security')) in security_bands[security])
        and (not resource or resource in p['resources'])
        and (not q or (p['name'].casefold() == q.casefold() if exact else
            any(q.casefold() in str(p[k] or '').casefold() for k in ['name', 'system', 'planet_type', 'constellation', 'region'])))]
    ids = [p['planet_id'] for p in planets]
    # Chunk IDs to stay below database bind-parameter limits on large searches.
    providers, observations = {}, []
    for start in range(0, len(ids), 900):
        batch = ids[start:start+900]
        providers.update((p.planet_id, p) for p in db.scalars(select(PiResourceProvider).where(PiResourceProvider.planet_id.in_(batch))))
        if owner_id is not None:
            observations.extend(visible_surveys(db, owner_id, batch))
    surveys, sizes = latest_cells(observations), latest_sizes(observations)
    now = time.time()
    rows = []
    for planet in planets:
        provider = providers.get(planet['planet_id'])
        cells = resolve_cells(planet, provider, surveys)
        size = resolve_size(planet['planet_id'], sizes)
        cell = cells.get(resource, {}) if resource else {}
        observation = cell.get(metric) if metric == 'density' else cell.get('measured')
        value = observation.get('value' if metric == 'density' else 'index') if observation else None
        selected = None if not resource else dict(metric=metric, value=value,
            unit='percent' if metric == 'density' else 'yield_index',
            source=observation.get('source', 'community') if observation else None,
            observed_on=observation.get('observed_on') if observation else None,
            samples=observation.get('samples') if metric == 'measured' and observation else None)
        rows.append({**planet, 'cells': cells, 'reported_size': size,
            'reported_size_km': size['value'] if size else None,
            'jumps': distances[planet['system_id']] if distances is not None else None,
            'provider_fetched_at': provider.fetched_at if provider else None,
            'provider_stale': bool(provider and provider.fetched_at + TTL <= now),
            'personal_override': bool(sizes.get((planet['planet_id'], 'personal'))) or any(
                surveys.get((planet['planet_id'], 'personal', k), {}).get('value') is not None for k in planet['resources']),
            'shared_override': bool(sizes.get((planet['planet_id'], 'shared'))) or any(
                surveys.get((planet['planet_id'], 'shared', k), {}).get('value') is not None for k in planet['resources']),
            'selected': selected})
    def tie(row):
        return (row['jumps'] if row['jumps'] is not None else 0, row['system'].casefold(), row['number'] or 999, row['planet_id'])
    if resource:
        rows.sort(key=lambda row: (row['selected']['value'] is None,
            -row['selected']['value'] if row['selected']['value'] is not None else 0, *tie(row)))
    else:
        rows.sort(key=tie)
    known = sum(r['selected'] is not None and r['selected']['value'] is not None for r in rows)
    for i, row in enumerate(rows):
        row['rank'] = i + 1 if resource and row['selected']['value'] is not None else None
    type_ids = dict(db.execute(select(EveType.name, EveType.type_id).where(EveType.name.in_(RESOURCE_NAMES.values()))).all())
    status = provider_status(db)
    if owner_id is None:
        status = {k: status[k] for k in ['url', 'fetched_at', 'next_refresh_at', 'refreshing', 'stale', 'observation_dates_available']}
    return dict(schema_version='eqm.integration-pi-resources.v1', private=owner_id is not None,
        data_scope='owner_surveys' if owner_id is not None else 'public_community', origin=origin,
        filters=dict(q=q, center=origin['name'] if origin else center, jumps=jumps, resource=resource, metric=metric, exact=exact, security=security),
        resource=dict(key=resource, name=RESOURCE_NAMES[resource], type_id=type_ids.get(RESOURCE_NAMES[resource])) if resource else None,
        resources=[dict(key=k, name=n, type_id=type_ids.get(n)) for k, n in RESOURCE_NAMES.items()],
        planets=rows[:limit], total=len(rows), count=min(len(rows), limit), limit=limit, offset=0,
        catalog_planets=len(identities), regions=sorted({p['region'] for p in identities if p['region']}),
        known_count=known if resource else None, unknown_count=len(rows)-known if resource else None,
        provider=status,
        note='Shortest SDE stargate distance including the origin; not a safe-route assessment. '
            'Ranked by the selected resource, then nearest system. Unknown readings stay unknown; zero is a known reading. '
            'Density percentages are not extraction yield. Measured yield indices are separate pooled observations. '
            'Community survey dates are unknown; fetched time is separate. No live refresh is initiated.')
