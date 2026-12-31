"""Synthetic TestClient bridge for the ship-orders browser test. No listening port."""
import json
import sys
from contextlib import contextmanager

from app.api import ship_orders
from app.models import EveGroup, EveType, IndustryActivity, IndustryActivityInput
from app.models.enums import ActivityKind
from tests.test_industry_inventory import stock
from tests.test_local_scan import env


def seed(s):
    db = s.db
    db.add(EveGroup(group_id=334,category_id=7,name="Ship Components"))
    db.flush()
    for key, name, group in [
        (7001, "Fleet Armor Plate", 334), (7002, "Fleet Armor Plate Blueprint", 2),
        (7003, "Reactor Housing", 334), (7004, "Reactor Housing Blueprint", 2),
        (7005, "Armor Frame", 334), (7006, "Armor Frame Blueprint", 2),
        (7007, "Pyerite", 18), (7008, "Megacyte", 18), (7009, "Isogen", 18),
        (7010, "Tempest", 27), (7011, "Apocalypse", 27)
    ]:
        db.add(EveType(type_id=key, name=name, group_id=group, volume=1, published=True))
    db.flush()
    for product, bp, seconds, materials in [
        (638,1004,14400,[(7001,10),(7003,4),(7008,500)]),
        (7001,7002,1800,[(7005,3),(34,1550),(7007,85)]),
        (7005,7006,320,[(34,530),(7009,201)])
    ]:
        db.add(IndustryActivity(blueprint_type_id=bp,product_type_id=product,
            activity_kind=ActivityKind.MANUFACTURING,product_quantity=1,time_seconds=seconds,
            inputs=[IndustryActivityInput(input_type_id=i,quantity=q) for i,q in materials]))
    db.commit()
    s.env.app.include_router(ship_orders.router,prefix="/api")


if __name__ == "__main__":
    with contextmanager(env.__wrapped__)() as e, contextmanager(stock.__wrapped__)(e) as s:
        seed(s)
        for raw in sys.stdin:
            data=json.loads(raw)
            assert data["path"].startswith("/api/ship-orders")
            e.current[0]=None if "/public/" in data["path"] else e.users["member"]
            response=e.client.request(data["method"],data["path"],json=data.get("body"))
            print(json.dumps({"status":response.status_code,"json":response.json()}),flush=True)
