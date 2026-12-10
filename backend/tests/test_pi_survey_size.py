from datetime import date
import importlib.util
from pathlib import Path

import pytest
from alembic.migration import MigrationContext
from alembic.operations import Operations
from sqlalchemy import create_engine, inspect

from tests.test_pi_resources import store, client, payload, P1
from app.services.pi_resource_catalog import catalog
from app.services.pi_resource_surveys import parse_surveys


def test_reported_size_is_reviewed_scoped_and_does_not_replace_sde(store):
    db, _ = store
    viewer = client(db)
    text = f'Planet ID,Reported Size km,Size Basis,Felsic Magma\n{P1},"2,620",unspecified,26'
    preview = viewer.post('/planetary-industry/resources/surveys/preview', json=payload(text)).json()
    assert preview['rows'][0]['reported_size_km'] == 2620
    assert preview['rows'][0]['size_basis'] == 'unspecified'
    assert viewer.post(f"/planetary-industry/resources/surveys/{preview['id']}/apply").status_code == 200
    row = next(r for r in viewer.get('/planetary-industry/resources').json()['planets'] if r['planet_id']==P1)
    assert row['radius_km'] == 5000 and row['diameter_km'] == 10000
    assert row['reported_size_km'] == 2620 and row['reported_size']['basis'] == 'unspecified'
    assert all(r['reported_size'] is None for r in client(db, 3).get('/planetary-industry/resources').json()['planets'])
    assert all(r['reported_size'] is None for r in client(db, 2).get('/planetary-industry/resources').json()['planets'])
    history = viewer.get(f'/planetary-industry/resources/{P1}/history').json()['surveys'][0]
    assert history['reported_size_km'] == 2620


def test_size_clear_restores_shared_and_density_only_updates_preserve_size(store):
    db, _ = store
    for user_id, scope, size in [(4, 'shared', 2000), (1, 'personal', 3000)]:
        c = client(db, user_id)
        r = c.post('/planetary-industry/resources/surveys/preview', json=payload(f'Planet ID,Reported Size km\n{P1},{size}', scope)).json()
        assert c.post(f"/planetary-industry/resources/surveys/{r['id']}/apply").status_code == 200
    c = client(db)
    r = c.post('/planetary-industry/resources/surveys/preview', json=payload()).json()
    c.post(f"/planetary-industry/resources/surveys/{r['id']}/apply")
    data = c.get('/planetary-industry/resources?sort=reported_size_km&direction=desc').json()
    assert data['planets'][0]['reported_size_km'] == 3000
    assert c.post(f'/planetary-industry/resources/{P1}/clear', json={'scope':'personal','revision':data['revisions']['personal']}).status_code == 200
    assert next(r for r in c.get('/planetary-industry/resources').json()['planets'] if r['planet_id']==P1)['reported_size_km'] == 2000
    assert c.post('/planetary-industry/resources/surveys/preview', json=payload(f'Planet ID,Reported Size km\n{P1},2222','shared')).status_code == 403


@pytest.mark.parametrize('header,value', [('Reported Size km','0'),('Reported Size km','-2'),('Reported Size km','nan'),('Reported Size km','inf'),('Reported Size km','10000001'),('Reported Size km','not a size'),('Reported Size km,Size Basis','5,parsecs'),('Radius km,Size Basis','5,diameter'),('Radius km,Diameter km','5,10')])
def test_invalid_size_is_not_silently_ignored(store, header, value):
    db, _ = store
    with pytest.raises(ValueError):
        parse_surveys(f'Planet ID,{header}\n{P1},{value}',catalog(db),date(2026,1,1),'')


def test_size_only_radius_duplicate_and_blank_semantics(store):
    db, _ = store
    row = parse_surveys(f'Planet ID,Radius km\n{P1},0.5',catalog(db),date(2026,1,1),'')[0]
    assert row['densities'] == {} and row['reported_size_km'] == .5 and row['size_basis'] == 'radius'
    row = parse_surveys(f'Planet ID,Reported Size km,Felsic Magma\n{P1},,0',catalog(db),date(2026,1,1),'')[0]
    assert row['densities']['felsic_magma'] == 0 and row['reported_size_km'] is None
    with pytest.raises(ValueError, match='duplicate planet size'):
        parse_surveys(f'Planet ID,Reported Size km\n{P1},1\n{P1},2',catalog(db),date(2026,1,1),'')


def test_size_migration_roundtrip_preserves_existing_surveys():
    engine = create_engine('sqlite:///:memory:')
    path = Path(__file__).parents[1]/'alembic/versions/0119_pi_survey_size.py'
    spec = importlib.util.spec_from_file_location('size_migration', path)
    module = importlib.util.module_from_spec(spec); spec.loader.exec_module(module)
    with engine.begin() as connection:
        connection.exec_driver_sql('CREATE TABLE pi_resource_surveys (id INTEGER PRIMARY KEY, notes TEXT)')
        connection.exec_driver_sql("INSERT INTO pi_resource_surveys VALUES (1, 'keep me')")
        with Operations.context(MigrationContext.configure(connection)):
            module.upgrade()
            assert {'reported_size_km','size_basis'} <= {c['name'] for c in inspect(connection).get_columns('pi_resource_surveys')}
            assert connection.exec_driver_sql('SELECT notes, reported_size_km FROM pi_resource_surveys').one() == ('keep me',None)
            module.downgrade()
            assert connection.exec_driver_sql('SELECT notes FROM pi_resource_surveys').scalar() == 'keep me'
    engine.dispose()
