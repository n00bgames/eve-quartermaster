"""Use a disposable Redis only. No production database or ESI calls."""
import os
from unittest.mock import patch

import pytest
from redis import Redis
from sqlalchemy import select

from app.api import commander as api
from app.models import EveCharacter
from .test_local_scan import env


@pytest.fixture
def live(env):
    url = os.getenv("EQM_TEST_COMMANDER_REDIS")
    if not url:
        pytest.skip("Set EQM_TEST_COMMANDER_REDIS to a disposable test Redis")
    redis = Redis.from_url(url)
    env.app.include_router(api.router, prefix="/api")
    env.current[0] = env.users["intel_analyst"]
    env.pilot = env.db.scalar(select(EveCharacter).where(EveCharacter.owner_user_id == env.current[0].id))
    env.path = f"/api/commander/characters/{env.pilot.id}"
    env.clock = 1900000000
    with patch.object(api, "store", return_value=redis), patch.object(api, "stamp", side_effect=lambda: env.clock):
        yield env
    redis.close()


def pair(e):
    response = e.client.post(e.path + "/pair")
    assert response.status_code == 200, response.text
    assert "no-store" in response.headers["Cache-Control"]
    return {"Authorization": "Bearer " + response.json()["code"]}


def link(e, headers=None):
    response = e.client.post("/api/commander/exchange", headers=headers or pair(e), json={"listener": e.pilot.name})
    assert response.status_code == 200, response.text
    return {"Authorization": "Bearer " + response.json()["token"]}


def push(e, headers, **values):
    data = dict(sequence=1, dealt=2468, taken=267, hits_out=2, hits_in=1, largest_out=1234,
                largest_in=267, span=5, other=0, finished=False)
    return e.client.post("/api/commander/sample", headers=headers, json=data | values)


def test_lifecycle(live):
    e = live
    code = pair(e)
    assert push(e, code).status_code == 401
    assert e.client.post("/api/commander/exchange", headers=code, json={"listener":"Wrong"}).status_code == 403
    token = link(e, code)
    assert e.client.post("/api/commander/exchange", headers=code, json={"listener":e.pilot.name}).status_code == 401
    assert push(e, token, raw_log="excluded").status_code == 422
    assert push(e, token, hits_in=0).status_code == 422
    assert push(e, token).json() == {"ack":1}
    assert push(e, token).json() == {"ack":1}
    assert push(e, token, sequence=2).status_code == 429
    status = e.client.get(e.path).json()
    assert status["state"] == "live" and status["sample"]["dealt"] == 2468 and "upload" not in status
    e.clock += 21
    assert e.client.get(e.path).json()["state"] == "stale"
    assert push(e, token, sequence=3).status_code == 200
    assert push(e, token, sequence=2).status_code == 409
    assert push(e, token, sequence=4, finished=True).status_code == 200
    assert push(e, token, sequence=5).status_code == 401
    assert e.client.get(e.path).json()["state"] == "finished"
    e.clock += 901
    assert e.client.get(e.path).json()["state"] == "offline"


def test_access(live):
    e = live
    token = link(e)
    e.current[0] = e.users["admin"]
    for method, path in [("GET",e.path), ("DELETE",e.path), ("POST",e.path+"/pair")]:
        assert e.client.request(method, path).status_code == 404
    e.current[0] = None
    assert e.client.get(e.path, headers=token).status_code == 401
    assert push(e, {}).status_code == 401
    e.current[0] = e.users["intel_analyst"]
    assert e.client.delete(e.path).status_code == 200
    assert push(e, token).status_code == 401
    token = link(e)
    e.current[0].auth_version += 1
    e.db.commit()
    assert push(e, token).status_code == 401
    token = link(e)
    e.pilot.owner_user_id = e.users["other"].id
    e.db.commit()
    assert push(e, token).status_code == 404


def test_expiry_and_replacement(live):
    e = live
    token = link(e)
    code = pair(e)
    assert push(e,token).status_code == 401
    e.clock += 301
    assert e.client.post("/api/commander/exchange", headers=code, json={"listener":e.pilot.name}).status_code == 401
    token = link(e)
    e.clock += api.LIVE_SECONDS + 1
    assert push(e,token).status_code == 401


def remember(e, days=7):
    p=e.client.post(e.path+f"/pair?code_minutes=60&remember_days={days}&archive=true")
    assert p.json()["expires_at"]==api.iso(e.clock+3600)
    e.clock+=1800
    headers={"Authorization":"Bearer "+p.json()["code"],"X-EQM-Device":"1"}
    params=dict(headers=headers,json={"listener":e.pilot.name})
    r=e.client.post("/api/commander/exchange",**params)
    assert r.status_code==200 and r.json()["device_expires_at"]==api.iso(e.clock+days*86400)
    assert e.client.post("/api/commander/exchange",**params).status_code==401
    return {"Authorization":"Bearer "+r.json()["device_token"]},{"Authorization":"Bearer "+r.json()["token"]}


def resume(e, device, name=None):
    return e.client.post("/api/commander/resume",headers=device,json={"listener":name or e.pilot.name})


def test_device_link(live):
    e=live
    device,token=remember(e)
    end=e.clock+7*86400
    assert push(e,device).status_code==401
    assert resume(e,token).status_code==401
    assert resume(e,device,"Other pilot").status_code==403
    assert push(e,token,finished=True).status_code==200
    e.clock+=901
    status=e.client.get(e.path).json()
    assert status=={"state":"remembered","archive":True,"device_expires_at":api.iso(end)}
    result=resume(e,device).json()
    assert result["archive"] and "device_token" not in result
    fresh={"Authorization":"Bearer "+result["token"]}
    assert push(e,fresh,sequence=1).status_code==200
    assert resume(e,device).status_code==200
    assert push(e,fresh).status_code==401
    assert e.client.get(e.path).json()["sample"] is None
    e.clock=end-10
    assert resume(e,device).json()["expires_at"]==api.iso(end)
    e.clock=end
    assert resume(e,device).status_code==401
    assert e.client.get(e.path).json()=={"state":"offline"}


def test_device_revocation(live):
    e=live
    for query in ("remember_days=365","code_minutes=1440","remember_days=-1"):
        assert e.client.post(e.path+"/pair?"+query).status_code==422
    device,token=remember(e,30)
    assert e.client.delete(e.path).status_code==200
    assert resume(e,device).status_code==push(e,token).status_code==401
    device,token=remember(e,1)
    pair(e)
    assert resume(e,device).status_code==401
    device,_=remember(e)
    e.current[0].auth_version+=1
    e.db.commit()
    assert resume(e,device).status_code==401
    device,_=remember(e)
    e.pilot.owner_user_id=e.users["other"].id
    e.db.commit()
    assert resume(e,device).status_code==404


def test_one_recording_default_and_older_clients(live):
    e=live
    for query,header in (("",{"X-EQM-Device":"1"}),("?remember_days=30",{})):
        r=e.client.post(e.path+"/pair"+query)
        h={"Authorization":"Bearer "+r.json()["code"],**header}
        exchange=e.client.post("/api/commander/exchange",json={"listener":e.pilot.name},headers=h)
        assert exchange.status_code==200 and "device_token" not in exchange.json()
        assert "device_expires_at" not in e.client.get(e.path).json()
