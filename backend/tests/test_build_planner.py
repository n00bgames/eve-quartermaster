from unittest.mock import patch

from app.api import manufacturing
from app.models import IndustryActivity, IndustryActivityInput
from app.models.enums import ActivityKind
from app.services import build_planner
from app.services.industry_storage import StorageIndex
from tests.test_industry_inventory import env, stock, office_stock


def test_storage_paths(office_stock):
    o = office_stock
    index = StorageIndex(o.db, [o.owner.id, o.stock.owner.id])
    result = build_planner.inventory(index, {34, 1001, 1002})
    container = index.key(o.can, True)
    corp = index.key(o.ammo)
    personal = index.key(o.stock.assets["mineral"])
    station = f"s:{o.stock.station.id}"

    def count(key, item):
        return sum(b["items"][item] for b in result["stock"] if key in b["keys"])

    assert count(station, 34) == 223
    assert count(corp, 34) == 123
    assert count(personal, 34) == 100
    assert count(container, 1001) == 30
    assert count(corp, 1001) == 50
    assert count(station, 1001) == 100
    assert count(personal, 1002) == 24
    assert any(s["key"] == container and "CorpSAG7" in s["label"] for s in result["sources"])


def test_manufacturing_graph_and_asset_permissions(stock):
    db = stock.db

    def recipe(product, material, kind=ActivityKind.MANUFACTURING):
        row = IndustryActivity(blueprint_type_id=1004, activity_kind=kind, product_type_id=product,
                               product_quantity=2, inputs=[IndustryActivityInput(input_type_id=material, quantity=4)])
        db.add(row)
        return row

    root = recipe(638, 1001)
    recipe(1001, 34)
    reaction = recipe(34, 3689, ActivityKind.REACTION)
    db.commit()
    app = stock.env.app
    app.include_router(manufacturing.router, prefix="/api")
    client = stock.env.client
    path = "/api/manufacturing/planner/"
    with patch.object(manufacturing, "can_view_section", return_value=False):
        assert client.get(path + str(root.id)).status_code == 403
    with patch.object(manufacturing, "can_view_section", return_value=True):
        assert client.get(path + "products?q=raven").json() == [
            {"id": root.id, "name": "Raven", "blueprint": "Raven Blueprint"}]
        assert client.get(path + str(reaction.id)).status_code == 404
        with patch.object(build_planner, "can_view_section", return_value=False):
            data = client.get(path + str(root.id)).json()
            assert not data["allowed"] and not data["sources"] and not data["stock"]
            items = {i["id"]: i["recipe"] for i in data["items"]}
            assert items[638]["output"] == 2
            assert items[1001]["inputs"] == [{"id": 34, "quantity": 4}]
            assert items[34] is None
        with patch.object(build_planner, "can_view_section", return_value=True):
            data = client.get(path + str(root.id)).json()
            assert sum(b["items"].get("34", 0) for b in data["stock"]) == 300
            assert sum(b["items"].get("1001", 0) for b in data["stock"]) == 50
