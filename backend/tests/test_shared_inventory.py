from datetime import datetime, timezone
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
from unittest.mock import AsyncMock, patch

import pytest
from alembic.migration import MigrationContext
from alembic.operations import Operations
from sqlalchemy import create_engine, inspect, select

from app.api import shared_inventory as api
from app.models import Asset, EsiToken, EveType, InventoryShare, UserSectionPermission
from app.services import shared_inventory as stock_service
from .test_industry_inventory import stock
from .test_local_scan import env

BASE = "/api/shared-inventory"


@pytest.fixture
def share(stock):
    s = stock
    s.env.app.include_router(api.router, prefix="/api")
    s.client = s.env.client
    s.can = s.assets["can"]
    s.can.is_singleton = True
    s.can.eve_item_id = 10000000000000001
    s.db.get(EveType, 1001).volume = .25
    s.db.add(Asset(ownership_entity_id=s.owner.id, type_id=1001, quantity=2,
                   parent_asset_id=s.can.id, location_flag="Locked"))
    s.db.commit()
    s.options = f"{BASE}/pilots/{s.char.id}"
    s.body = dict(title="Fleet supplies", pilot_id=s.char.id, facility_id=s.station.id,
                  cans=[dict(key=str(s.can.eve_item_id), label="Ammo")], hulls=True, excluded=[],
                  recipient="other", recipient_id=s.env.users["other"].id)
    with patch.object(stock_service, "prices", AsyncMock(return_value={1001: 7.5})):
        yield s


def create(s):
    res = s.client.post(BASE, json=s.body)
    assert res.status_code == 201, res.text
    return BASE + "/" + str(res.json()["id"])


def test_personal_options_and_preview(share):
    s = share
    for key in ("nested", "carried_can"):
        a = s.assets[key]
        a.is_singleton = True
        a.eve_item_id = a.id + 1000
    s.db.commit()
    response = s.client.get(s.options)
    assert response.json()["facilities"] == [{"id": s.station.id, "name": s.station.name,
        "cans": [{"key": str(s.can.eve_item_id), "name": "Station Container"}], "counts": {"27": 1}}]
    preview = s.client.post(BASE+"/preview", json={**s.body, "recipient_id": None}).json()
    assert preview["recipient_id"] == s.env.users["other"].id
    assert preview["report"]["tabs"][1]["rows"][0]["name"] == "Raven"
    assert not s.client.get(BASE).json()["shares"]
    assert s.client.post(BASE, json={**s.body, "recipient_id": None}).status_code == 409


def test_only_direct_items_live_and_revocable(share):
    s = share
    path = create(s)
    s.env.current[0] = s.env.users["other"]
    incoming = s.client.get(BASE).json()["shares"]
    assert len(incoming) == 1 and not incoming[0]["mine"] and "draft" not in incoming[0]
    res = s.client.get(path)
    assert "no-store" in res.headers["cache-control"]
    assert str(s.can.eve_item_id) not in res.text and "test.invalid" not in res.text
    tabs = res.json()["tabs"]
    assert [t["label"] for t in tabs] == ["Ammo", "Ships"]
    assert {r["name"]: r["quantity"] for t in tabs for r in t["rows"]} == {
        "Private Laser": 5, "Antimatter Charge": 42, "Raven": 1}
    ammo = next(r for r in tabs[0]["rows"] if r["type_id"] == 1001)
    assert ammo["volume"] == 10.5 and ammo["isk"] == 315
    assert s.client.put(path, json=s.body).status_code == s.client.delete(path).status_code == 404
    s.assets["can_ammo"].quantity = 8
    s.assets["foreign"].parent_asset_id = s.can.id
    s.db.commit()
    assert next(r for r in s.client.get(path).json()["tabs"][0]["rows"] if r["type_id"] == 1001)["quantity"] == 10
    s.can.location_id = s.upwell.id
    s.db.commit()
    assert s.client.get(path).json()["tabs"][0] == {"label": "Ammo", "available": False, "rows": []}
    s.env.current[0] = s.env.users["member"]
    assert s.client.delete(path).status_code == 200
    s.env.current[0] = s.env.users["other"]
    assert s.client.get(path).status_code == 404
    assert not s.client.get(BASE).json()["shares"]


def test_exclusions_and_owner_edits(share):
    s = share
    path = create(s)
    s.assets["loose_drone"].parent_asset_id = s.assets["ship"].id
    s.db.add(Asset(ownership_entity_id=s.owner.id, type_id=638, quantity=4,
                   parent_asset_id=s.can.id, location_flag="Unlocked"))
    s.db.commit()
    assert s.client.put(path, json={**s.body, "excluded": [27]}).status_code == 200
    assert "Raven" not in s.client.get(path).text
    assert s.client.put(path, json={**s.body, "hulls": False}).status_code == 200
    assert len(s.client.get(path).json()["tabs"]) == 1
    assert s.client.put(path, json={**s.body, "cans": []}).status_code == 200
    tabs = s.client.get(path).json()["tabs"]
    assert len(tabs) == 1 and tabs[0]["rows"][0]["quantity"] == 1
    assert "Private" not in str(tabs)


def test_grants_fail_closed(share):
    s = share
    path = create(s)
    for role in ["admin", "host"]:
        s.env.current[0] = s.env.users[role]
        assert s.client.get(path).status_code == 404
        assert s.client.get(s.options).status_code == 404
        assert s.client.post(BASE, json=s.body).status_code == 404
        assert not s.client.get(BASE).json()["shares"]
    s.env.current[0] = None
    assert s.client.get(path).status_code == 401
    s.env.current[0] = s.env.users["other"]
    s.char.owner_user_id = s.env.users["admin"].id
    s.db.commit()
    assert s.client.get(path).status_code == 404 and not s.client.get(BASE).json()["shares"]
    s.char.owner_user_id = s.env.users["member"].id
    s.db.add(UserSectionPermission(user_id=s.char.owner_user_id, section="assets", can_view=False))
    s.db.commit()
    assert s.client.get(path).status_code == 404
    s.env.current[0] = s.env.users["member"]
    assert s.client.get(BASE).status_code == 403


def test_reject_invalid_selections(share):
    s = share
    cans = [dict(key=str(i+1), label=f"Can {i}") for i in range(11)]
    for fields in [dict(cans=cans), dict(cans=s.body["cans"] * 2), dict(hulls=False, cans=[]),
                   dict(recipient="member", recipient_id=s.env.users["member"].id),
                   dict(recipient="admin"), dict(owner_id=123)]:
        assert s.client.post(BASE, json={**s.body, **fields}).status_code == 422
    assert s.client.post(BASE, json={**s.body, "cans": cans[:1]}).status_code == 409
    assert s.client.post(BASE, json={**s.body, "facility_id": s.upwell.id}).status_code == 409
    s.can.location_flag = "Cargo"
    s.db.commit()
    assert s.client.post(BASE, json=s.body).status_code == 409


def test_owner_only_esi_labels(share):
    s = share
    url = s.options + "/names/" + str(s.station.id)
    with patch.object(api, "refresh_access_token", AsyncMock(return_value="fixture")), patch.object(
            api.EsiClient, "post", AsyncMock(return_value=[{"item_id": s.can.eve_item_id, "name": "Ammo"},
                                                           {"item_id": 88, "name": "Foreign"}])) as post:
        assert s.client.post(url).json() == {str(s.can.eve_item_id): "Ammo"}
        post.assert_awaited_once_with(f"/characters/{s.char.character_id}/assets/names/", [s.can.eve_item_id])
        s.env.current[0] = s.env.users["other"]
        assert s.client.post(url).status_code == 404


def test_unlink_and_ambiguous_name(share):
    s = share
    s.env.users["admin"].display_name = "OTHER"
    s.db.commit()
    assert s.client.post(BASE+"/preview", json={**s.body, "recipient_id": None}).status_code == 422
    path = create(s)
    token = s.db.scalar(select(EsiToken).where(EsiToken.character_id == s.char.id))
    token.revoked_at = datetime.now(timezone.utc)
    s.db.commit()
    assert s.client.get(s.options).status_code == 404
    s.env.current[0] = s.env.users["other"]
    assert s.client.get(path).status_code == 404
    assert s.client.get(BASE).json()["shares"] == []
    s.env.current[0] = s.env.users["member"]
    assert s.client.delete(path).status_code == 200


def test_migration():
    file = Path(__file__).parents[1] / "alembic/versions/0124_shared_inventory.py"
    spec = spec_from_file_location("migration", file)
    revision = module_from_spec(spec)
    spec.loader.exec_module(revision)
    with create_engine("sqlite://").begin() as conn:
        revision.op = Operations(MigrationContext.configure(conn))
        revision.upgrade()
        assert {c["name"] for c in inspect(conn).get_columns("inventory_shares")} == set(InventoryShare.__table__.columns.keys())
        revision.downgrade()
        assert not inspect(conn).has_table("inventory_shares")
