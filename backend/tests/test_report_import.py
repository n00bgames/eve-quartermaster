from unittest.mock import patch

from sqlalchemy import select

from app.api import commander
from app.models.intel import LocalScanSighting
from app.services import report_import
from .test_local_scan import env

URL = "/api/commander/imports"
ROW = dict(pilot="Alpha One", system="Jita", observed_at="2026-01-01T03:00:00+03:00")


def test_import(env):
    env.app.include_router(commander.router, prefix="/api")
    def post(rows, action="import"):
        return env.client.post(URL, json=dict(format="eqm.observations.v1", rows=rows, action=action))
    rows = [ROW, dict(ROW, observed_at="2026-01-01T00:00:00Z"), dict(ROW, pilot="Missing One"),
            dict(ROW, system="No such system"), dict(ROW, observed_at="2099-01-01T00:00:00Z")]
    with patch.object(report_import, "ScanSource", return_value=env.source):
        preview = post(rows, "verify")
        assert preview.status_code == 200, preview.text
        assert "no-store" in preview.headers["cache-control"]
        assert [r["status"] for r in preview.json()["rows"]] == [
            "ready", "duplicate", "unresolved", "unknown system", "future time"]
        assert not env.db.scalar(select(LocalScanSighting))
        assert post([dict(ROW,expected_id=9002)]).json()["rows"][0]["status"] == "verify again"
        verified = dict(ROW, expected_id=9001)
        assert post([verified]).json()["rows"][0] == dict(character_id=9001, status="saved")
        assert post([verified]).json()["rows"][0]["status"] == "duplicate"
        row = env.db.scalars(select(LocalScanSighting)).one()
        assert row.is_private and row.created_by_user_id == env.current[0].id and row.system_id == 30000142
        assert row.observed_at.isoformat().startswith("2026-01-01T00:00:00")
        env.current[0] = env.users["other"]
        assert post([verified]).json()["rows"][0]["status"] == "saved"
        assert post([dict(ROW, character_id=999)]).status_code == 422
        assert post([dict(ROW, observed_at="2026-01-01T03:00:00")]).status_code == 422
        assert post([ROW]*501).status_code == 422
        with patch.object(env.source, "resolve", side_effect=TimeoutError):
            assert post([ROW]).status_code == 503
        env.current[0] = env.users["applicant"]
        assert post([ROW]).status_code == 403
        env.current[0] = None
        assert post([ROW]).status_code == 401
