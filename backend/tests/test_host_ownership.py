from io import BytesIO
from unittest.mock import patch
import pytest
from pypdf import PdfReader
from app.api import auth
from app.models import Asset, OwnershipEntity, UserRoleAssignment
from app.models.enums import OwnerKind
from app.services import industry_reports as service, permissions
from app.models.local_scan import LocalScanReport
from tests.test_local_scan import env
from tests.test_industry_inventory import stock
from tests.test_ship_reports import ships, generate
from tests.test_account_roles import roles_env


def test_host_breakdown_accounts_characters_corporations_and_exports(ships):
    s=ships;e=s.env;e.current[0]=e.users['host']
    owner=OwnershipEntity(owner_kind=OwnerKind.CORPORATION,corporation_id=s.char.corporation_id,display_name='Corp 101')
    s.db.add(owner);s.db.flush();s.db.add(Asset(ownership_entity_id=owner.id,type_id=638,quantity=5,location_id=s.station.id));s.db.commit()
    assert e.client.get('/api/ship-reports/context').json()['can_view_host_ownership']
    report=generate(s,host_ownership=True)
    assert report['host_ownership'] and report['summary']['ships']==1011
    assert any(row['account']=='Member' and row['ships']==7 for row in report['ship_owners'])
    assert any(row['account']=='Other' and row['ships']==999 for row in report['ship_owners'])
    corp=next(row for row in report['ship_owners'] if row['owner_kind']=='corporation')
    assert corp['account']=='Corporation-owned' and corp['account_id'] is None and corp['ships']==5
    assert '_owner_id' not in str(report) and 'email' not in str(report)
    csv=e.client.get('/api/ship-reports/reports/'+report['token']+'/export/csv')
    assert csv.status_code==200 and 'SHIP_OWNERS' in csv.text and 'Member' in csv.text
    pdf=e.client.get('/api/ship-reports/reports/'+report['token']+'/export/pdf')
    assert pdf.status_code==200
    assert 'Host ownership overview' in ''.join(p.extract_text() for p in PdfReader(BytesIO(pdf.content)).pages)
    public=service.present(s.db.get(LocalScanReport,report['token']).payload,public=True)
    assert 'ship_owners' not in public and 'account_id' not in str(public)


@pytest.mark.parametrize('role',['admin','director','member','other','quartermaster'])
def test_nonhosts_cannot_request_ownership_mode(ships,role):
    e=ships.env;e.current[0]=e.users[role]
    assert e.client.post('/api/ship-reports',json={'host_ownership':True}).status_code==403


def test_default_report_has_no_account_identifiers_and_host_report_is_private(ships):
    e=ships.env;e.current[0]=e.users['host']
    ordinary=generate(ships)
    assert 'ship_owners' not in ordinary and 'account_id' not in str(ordinary)
    report=generate(ships,host_ownership=True)
    e.current[0]=e.users['admin']
    assert e.client.get('/api/ship-reports/reports/'+report['token']).status_code==404
    e.current[0]=e.users['host'];e.current[0].role='fleet_commander';e.db.commit()
    for suffix in ['', '/export/csv','/export/pdf']:
        assert e.client.get('/api/ship-reports/reports/'+report['token']+suffix).status_code==404


def test_host_demotion_during_build_prevents_save(ships):
    e=ships.env;e.current[0]=e.users['host'];original=service.build_ships
    def demote(*args):
        result=original(*args);e.current[0].role='fleet_commander';e.db.commit();return result
    with patch.object(service,'build_ships',side_effect=demote):
        assert e.client.post('/api/ship-reports',json={'host_ownership':True}).status_code==403
    assert e.db.query(LocalScanReport).count()==0


def test_saved_ship_snapshot_survives_current_asset_reconciliation(ships):
    from app.api import esi
    from app.models.enums import AssetSource
    e=ships.env;e.current[0]=e.users['host']
    asset=ships.assets['ship'];asset.eve_item_id=5566;asset.source=AssetSource.ESI;e.db.commit()
    before=e.client.post('/api/ship-reports',json={'host_ownership':True}).json()
    esi.upsert_asset_rows(e.db,ships.owner,[]);e.db.commit()
    saved=e.client.get('/api/ship-reports/reports/'+before['token']).json()
    assert saved['summary']==before['summary'] and saved['stock']==before['stock']
    after=e.client.post('/api/ship-reports',json={'host_ownership':True}).json()
    assert after['summary']['ships']==before['summary']['ships']-1


def test_host_can_grant_and_revoke_existing_sso_account_without_losing_other_roles(roles_env):
    e=roles_env;member=e.users['member'];assert member.password_hash is None
    response=e.client.patch(f'/api/auth/users/{member.id}',json={'roles':['member','host']})
    assert response.status_code==200,response.text
    assert response.json()['roles']==['host','member']
    assert auth.host_count(e.db)==2
    e.current[0]=member
    assert e.client.get('/api/auth/users').status_code==200
    e.current[0]=e.users['host']
    assert e.client.patch(f'/api/auth/users/{member.id}',json={'roles':['member']}).status_code==200
    e.current[0]=member
    assert e.client.get('/api/auth/users').status_code==403


def test_last_sso_or_secondary_host_is_counted_and_protected(roles_env):
    e=roles_env;host=e.users['host'];host.password_hash=None
    # A legacy additive assignment is effective even before primary normalization.
    host.role='member';e.db.add(UserRoleAssignment(user_id=host.id,role='host'));e.db.commit()
    assert auth.host_count(e.db)==1
    assert e.client.patch(f'/api/auth/users/{host.id}',json={'roles':['admin']}).status_code==400
