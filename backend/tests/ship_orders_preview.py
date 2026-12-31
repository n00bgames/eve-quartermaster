"""Synthetic TestClient bridge for the ship-orders browser test. No listening port."""
import json
import sys
from datetime import datetime, timedelta, timezone
from sqlalchemy import select
from contextlib import contextmanager

from app.api import manufacturing, ship_orders
from app.services import market
from app.models import Asset, EsiToken, EveGroup, EveType, IndustryActivity, IndustryActivityInput, ResearchProject
from app.models.enums import ActivityKind
from tests.test_industry_inventory import stock
from tests.test_local_scan import env


class DemoMarket:
    async def get_public_market_orders(self, region, type_id):
        sell = {34: 4.15, 7001: 320000, 7003: 505000, 7005: 41500,
                7007: 10.25, 7008: 2670, 7009: 153.88}.get(type_id)
        if not sell:
            return []
        return [{"price": sell, "is_buy_order": False, "location_id": 60003760},
                {"price": sell * .9, "is_buy_order": True, "location_id": 60003760}]

    async def close(self):
        pass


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
    s.assets["mineral"].quantity = 12000
    db.add(Asset(ownership_entity_id=s.owner.id, type_id=7001, quantity=3,
                 location_id=s.station.id, location_flag="Hangar"))
    for product, bp, seconds, materials in [
        (638,1004,14400,[(7001,10),(7003,4),(7008,500)]),
        (7001,7002,1800,[(7005,3),(34,1550),(7007,85)]),
        (7005,7006,320,[(34,530),(7009,201)])
    ]:
        db.add(IndustryActivity(blueprint_type_id=bp,product_type_id=product,
            activity_kind=ActivityKind.MANUFACTURING,product_quantity=1,time_seconds=seconds,
            inputs=[IndustryActivityInput(input_type_id=i,quantity=q) for i,q in materials]))
    db.scalar(select(EsiToken).where(EsiToken.character_id==s.char.id)).scopes += " esi-industry.read_character_jobs.v1"
    now = datetime.now(timezone.utc).replace(second=0, microsecond=0)
    hull = db.scalar(select(ResearchProject).where(ResearchProject.job_id==73001))
    hull.installer_name = "Orion Foundry"
    hull.runs = 3
    hull.start_date, hull.end_date = now-timedelta(hours=1), now+timedelta(hours=8)
    for key,product,runs,state,hours in [(73002,7001,28,"ready",-1),(73003,7011,6,"active",3)]:
        db.add(ResearchProject(job_id=key,character_id=s.char.id,installer_name="Orion Foundry",
            installer_character_id=s.char.character_id,activity_id=1,product_type_id=product,
            status=state,runs=runs,start_date=now-timedelta(hours=4),end_date=now+timedelta(hours=hours),
            last_synced_at=now))
    db.commit()
    s.env.app.include_router(ship_orders.router,prefix="/api")
    s.env.app.include_router(manufacturing.router,prefix="/api")
    market.EsiClient = DemoMarket


if __name__ == "__main__":
    with contextmanager(env.__wrapped__)() as e, contextmanager(stock.__wrapped__)(e) as s:
        seed(s)
        for raw in sys.stdin:
            data=json.loads(raw)
            assert data["path"].startswith("/api/ship-orders") or data["path"] == "/api/manufacturing/appraise"
            e.current[0]=None if "/public/" in data["path"] else e.users["member"]
            response=e.client.request(data["method"],data["path"],json=data.get("body"))
            print(json.dumps({"status":response.status_code,"json":response.json()}),flush=True)
