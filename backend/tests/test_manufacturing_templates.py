from pathlib import Path
import importlib.util

import pytest
from alembic.migration import MigrationContext
from alembic.operations import Operations
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select, text
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.api import manufacturing
from app.db.session import get_db
from app.models import Base, EveType, ManufacturingJob, ManufacturingJobItem, User


@pytest.fixture
def client():
    engine = create_engine('sqlite+pysqlite:///:memory:', connect_args={'check_same_thread': False}, poolclass=StaticPool)
    Base.metadata.create_all(engine, tables=[User.__table__, EveType.__table__, ManufacturingJob.__table__, ManufacturingJobItem.__table__])
    with Session(engine) as db:
        user = User(id=1, email='industry@example.test', display_name='Industrialist', role='host')
        db.add(user)
        db.commit()
        app = FastAPI()
        app.include_router(manufacturing.router)
        app.dependency_overrides[get_db] = lambda: db
        app.dependency_overrides[manufacturing.require_manufacturing] = lambda: user
        with TestClient(app) as c:
            yield c, db
    engine.dispose()


def payload():
    return {'name': 'Production plan', 'facility': '  Demo Raitaru / Example System  ', 'status': 'draft', 'output_quantity': 2,
            'items': [{'category': 'mineral', 'item_name': 'Example mineral', 'quantity': 100, 'unit_price': 5, 'price_paid': 4}]}


def test_facility_persists_and_can_be_corrected_or_cleared(client):
    c, db = client
    response = c.post('/manufacturing/jobs', json=payload())
    assert response.status_code == 200, response.text
    job = response.json()
    assert job['facility'] == 'Demo Raitaru / Example System'
    assert c.get('/manufacturing/jobs').json()['jobs'][0]['facility'] == job['facility']
    update = c.patch(f"/manufacturing/jobs/{job['id']}", json={'facility': 'New facility'})
    assert update.status_code == 200
    assert update.json()['facility'] == 'New facility'
    assert update.json()['items'] == job['items']  # Facility metadata never alters material quantities.
    assert c.patch(f"/manufacturing/jobs/{job['id']}", json={'status': 'completed'}).json()['facility'] == 'New facility'
    assert c.patch(f"/manufacturing/jobs/{job['id']}", json={'facility': '  '}).json()['facility'] is None


def test_independent_template_save_keeps_completed_source(client):
    c, db = client
    source = c.post('/manufacturing/jobs', json={**payload(), 'status': 'completed', 'output_disposition': 'sold', 'output_sale_price': 1000}).json()
    duplicate = c.post('/manufacturing/jobs', json={**payload(), 'name': 'Another production run', 'facility': source['facility']}).json()
    assert duplicate['id'] != source['id']
    assert duplicate['items'][0]['id'] != source['items'][0]['id']
    assert duplicate['status'] == 'draft' and duplicate['output_disposition'] == 'pending'
    assert duplicate['date_started'] is None and duplicate['output_sale_price'] is None
    c.delete(f"/manufacturing/jobs/{duplicate['id']}")
    original = db.scalar(select(ManufacturingJob).where(ManufacturingJob.id == source['id']))
    assert original.status == 'completed' and original.output_disposition == 'sold'
    assert len(original.items) == 1 and original.items[0].quantity == 100


def test_facility_length_is_validated_before_create_or_update(client):
    c, db = client
    assert c.post('/manufacturing/jobs', json={**payload(), 'facility': 'x' * 256}).status_code == 400
    source = c.post('/manufacturing/jobs', json=payload()).json()
    assert c.patch(f"/manufacturing/jobs/{source['id']}", json={'facility': 'x' * 256}).status_code == 400
    assert c.get('/manufacturing/jobs').json()['jobs'][0]['facility'] == 'Demo Raitaru / Example System'


def test_migration_preserves_existing_jobs_with_unknown_facility():
    file = Path(__file__).parents[1] / 'alembic/versions/0114_manufacturing_facility.py'
    spec = importlib.util.spec_from_file_location('manufacturing_facility_migration', file)
    migration = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(migration)
    assert migration.down_revision == '0113_notification_delivery'
    engine = create_engine('sqlite+pysqlite:///:memory:')
    with engine.begin() as connection:
        connection.execute(text('CREATE TABLE manufacturing_jobs (id INTEGER PRIMARY KEY, name VARCHAR(255))'))
        connection.execute(text("INSERT INTO manufacturing_jobs VALUES (1, 'Existing completed build')"))
        with Operations.context(MigrationContext.configure(connection)):
            migration.upgrade()
            assert connection.execute(text('SELECT id, name, facility FROM manufacturing_jobs')).one() == (1, 'Existing completed build', None)
            migration.downgrade()
        assert connection.execute(text('SELECT id, name FROM manufacturing_jobs')).one() == (1, 'Existing completed build')
    engine.dispose()
