from unittest.mock import patch

import pytest

from app.api import ships
from app.models import Asset, UserSectionPermission
from .test_local_scan import env
from .test_industry_inventory import stock
from .test_ship_reports import ships as ship_fixture


@pytest.fixture
def hangar(ship_fixture):
    s = ship_fixture
    s.env.app.include_router(ships.router, prefix="/api")
    s.url = f"/api/ships/pilots/{s.char.id}"
    s.body = {"facility_id":s.station.id,"ships":[dict(type_id=638, empty=True, quantity=2, unit_price="100.50")]}
    ships._quotes.clear()
    yield s
    ships._quotes.clear()


def test_owned_pilots_facilities_and_contents(hangar):
    s = hangar
    pilots = s.env.client.get("/api/ships/pilots").json()
    assert pilots["pilots"] == [{"id":s.char.id,"name":s.char.name}]
    s.db.add_all([Asset(type_id=608,quantity=4,ownership_entity_id=s.owner.id,location_id=s.upwell.id),
                  Asset(type_id=638,quantity=2,ownership_entity_id=s.owner.id,location_id=s.assets['unresolved_mineral'].location_id)])
    s.db.commit()
    res = s.env.client.get(s.url)
    assert res.status_code == 200 and "no-store" in res.headers["cache-control"]
    groups = res.json()["facilities"]
    assert len(groups) == 3 and groups[-1]["id"] is None
    jita = next(g for g in groups if g["id"] == s.station.id)
    assert [(r["name"],r["empty"],r["quantity"]) for r in jita["rows"]] == [
        ("Atron",True,3),("Raven",True,3),("Raven",False,1)]
    assert "Private Laser" not in res.text
    s.env.current[0] = s.env.users["admin"]
    assert s.env.client.get(s.url).status_code == 404
    assert s.env.client.post(s.url+"/draft",json=s.body).status_code == 404


def test_hull_draft(hangar):
    s = hangar
    def create():
        return s.env.client.post(s.url+"/draft",json=s.body)
    response = create()
    assert response.status_code == 200, response.text
    draft = response.json()
    assert draft["status"]=="draft" and draft["seller_character_id"] == s.char.character_id
    assert draft["location_text"] == s.station.name and draft["visibility"] == "users"
    assert draft["quantity_total"] == 2 and draft["items"][0]["quantity"]==1
    assert draft["unit_price"] == 100.5 and draft["asking_price"] == 201
    s.body["ships"].append(dict(type_id=608,empty=True,quantity=3,unit_price="20.99"))
    lot = create().json()
    assert lot["quantity_total"]==1 and lot["sell_as_complete_lot"] and lot["asking_price"]==263.97
    assert sorted(i["quantity"] for i in lot["items"])==[2,3]
    s.body["ships"][1]["quantity"]=4
    assert create().status_code==409
    s.body["ships"][1]=s.body["ships"][0]
    assert create().status_code==409
    s.body["ships"][0]["quantity"]=0
    assert create().status_code==422


def test_jita_quotes(hangar):
    class Client:
        async def get_public_market_orders(self,region,tid):
            assert region == 10000002
            if tid==608:
                return []
            return [dict(location_id=location,price=p,is_buy_order=b,min_volume=q)
                    for location,p,b,q in [(60003760,150,False,1),(60003760,140,False,1),
                      (60003760,110,True,1),(60003760,130,True,2),(60000001,5,False,1)]]
        async def close(self): pass
    with patch.object(ships,"EsiClient",Client):
        price=hangar.env.client.get("/api/ships/quotes/638").json()
        assert [price[k] for k in ["buy","sell","split"]]==[110,140,125]
        missing=hangar.env.client.get("/api/ships/quotes/608").json()
        assert missing["buy"] is None and missing["sell"] is None and missing["split"] is None
        assert hangar.env.client.get("/api/ships/quotes/34").status_code==404


def test_permissions_and_changes_since_preview(hangar):
    s = hangar
    client = s.env.client
    uid = s.env.current[0].id
    listing = s.url + "/draft"
    s.body["ships"][0]["quantity"] = 3
    assert client.get(s.url).status_code == 200
    s.db.query(Asset).filter(Asset.ownership_entity_id==s.owner.id, Asset.type_id==638,
                             Asset.quantity==3).update({Asset.quantity: 1})
    s.db.commit()
    assert client.post(listing,json=s.body).status_code == 409
    for section in ("exchange", "market"):
        s.db.add(UserSectionPermission(user_id=uid, section=section, can_view=False))
    s.db.commit()
    assert client.get(s.url).status_code == 200
    assert client.post(listing,json=s.body).status_code == 403
    assert client.get("/api/ships/quotes/638").status_code == 403
    s.db.add(UserSectionPermission(user_id=uid, section="assets", can_view=False))
    s.db.commit()
    assert client.get(s.url).status_code == 403
    assert client.get("/api/ships/pilots").status_code == 403
    s.env.current[0]=None
    assert client.get(s.url).status_code == 401
