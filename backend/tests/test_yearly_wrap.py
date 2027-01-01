"""Synthetic, isolated annual ledgers, also used for the browser captures."""
from contextlib import contextmanager
from datetime import datetime, timezone, timedelta

from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.api import analytics
from app.models import (
    CharacterWalletJournalEntry, EveCharacter, EveGroup, EveType, Killmail, KillmailAttacker,
    MiningLedgerEntry, ResearchProject, SnapshotMetric, User, ZkillEnrichment,
)
from app.models.base import Base

YEAR = datetime.now(timezone.utc).year - 1
START = datetime(YEAR, 1, 1, tzinfo=timezone.utc)
END = START.replace(year=YEAR + 1)
URL = f"/api/analytics/yearly-wrap?year={YEAR}"


def mail(db, number, when, victim, attackers, price, hull=100):
    db.add(Killmail(killmail_id=number, killmail_hash=str(number), killmail_time=when,
                    victim_character_id=victim, victim_ship_type_id=hull,
                    solar_system_id=99, canonical_esi_payload={}))
    for index, pid in enumerate(attackers):
        db.add(KillmailAttacker(killmail_id=number, attacker_index=index, character_id=pid,
                                final_blow=index == 0))
    if price is not None:
        db.add(ZkillEnrichment(killmail_id=number, estimated_total_value=price, zkill_url="",
                               raw_enrichment_payload={"destroyedValue": price * 3 // 4,
                                                       "droppedValue": price // 4}))


@contextmanager
def sample():
    engine = create_engine("sqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False})
    Base.metadata.create_all(engine)
    with Session(engine, expire_on_commit=False) as db:
        user = User(id=7, email="demo@example.invalid", display_name="Orion Foundry", role="host")
        db.add_all([user, User(id=8, email="other@example.invalid", display_name="Outside", role="member")])
        for idx, name in enumerate(["Aster Vale", "Cobalt Finch", "Nova Arden", "Outside"], 1):
            db.add(EveCharacter(id=idx, character_id=1000+idx, owner_user_id=8 if idx == 4 else 7,
                                name=name, wallet_history_opt_out=idx == 3))
        for group, name, category in [(25, "Cruiser", 6), (29, "Capsule", 6), (99, "Depot", 22)]:
            db.add(EveGroup(group_id=group, name=name, category_id=category))
        for idx, (group, name) in enumerate([(25, "Vagabond"), (29, "Capsule"), (99, "Depot"), (25, "Muninn")]):
            db.add(EveType(type_id=100+idx, group_id=group, name=name))
        db.flush()
        app = FastAPI()
        app.include_router(analytics.router, prefix="/api")
        app.dependency_overrides[analytics.get_current_user] = lambda: user
        app.dependency_overrides[analytics.get_db] = lambda: db
        with TestClient(app) as client:
            yield db, client
    engine.dispose()


def activity(db):
    for pid in range(1, 5):
        for i, amount in enumerate([2100000000 * pid, -180000000]):
            db.add(CharacterWalletJournalEntry(character_id=pid, reference_id=100*pid+i,
                   occurred_at=START, amount=amount, reference_type="market_transaction"))
        for i, amount in enumerate([10000000, 13500000, 10000000 + pid*2340000]):
            db.add(SnapshotMetric(owner_type="character", owner_id=pid, snapshot_run_id=10*pid+i,
                   recorded_at=START+timedelta(days=150*i), metric_key="skill_points.total", metric_value=amount))
        db.add(MiningLedgerEntry(character_id=pid, mined_date=START.date(), solar_system_id=99,
               solar_system_name="Demo", ore_type_id=90, ore_type_name="Veldspar", quantity=12300,
               volume=125000*pid, last_synced_at=START))
        db.add(ResearchProject(job_id=pid, character_id=pid, activity_id=1, status="delivered",
               start_date=START, completed_date=START + timedelta(days=1), runs=10, last_synced_at=START))
    db.commit()


def test_wrap():
    with sample() as (db, client):
        mail(db, 1, START, 1004, [1001, 1002], 1200)
        mail(db, 2, END-timedelta(seconds=1), 1001, [1004], 400)
        mail(db, 3, END, 1001, [1004], 40000)
        mail(db, 4, START-timedelta(seconds=1), 1001, [], 40000)
        mail(db, 5, START, 1001, [], 200, 101)
        mail(db, 6, START, 1002, [], 200, 102)
        mail(db, 7, START, 1002, [1001], None)
        mail(db, 8, START, 1004, [], 900)
        activity(db)
        response = client.get(URL+"&scope=all&user_id=8")
        assert response.status_code == 200
        assert "no-store" in response.headers["cache-control"]
        result = response.json()
        assert [p["id"] for p in result["pilots"]] == [1001, 1002, 1003]
        account = result["account"]
        stats = account["sections"]
        assert stats["Ship kills"]["Ships"]["value"] == 2
        assert stats["Ship kills"]["Shared by your pilots"]["value"] == 1
        assert stats["Ship kills"]["Own pilots as victims"]["value"] == 1
        assert stats["Ship kills"]["Total value"]["value"] == 1200
        assert account["months"][0]["kills_destroyed"] == 900
        assert account["months"][11]["losses_isk"] == 400
        assert account["highlights"]["losses"]["id"] == 2
        assert stats["Ship losses"]["Unpriced mails"]["value"] == 1
        assert stats["Other killmails"]["Capsule losses"]["value"] == 1
        assert stats["Other killmails"]["Other losses"]["value"] == 1
        assert stats["Wallet"]["Net flow"]["value"] == 5940000000
        assert stats["Observed change"]["Skill points"]["value"] == 14040000
        assert stats["Mining"]["Recovered"]["value"] == 750000
        assert stats["Mining"]["Mining days"]["value"] == 1
        assert stats["Industry"]["Jobs started"]["value"] == 3
        assert stats["Industry"]["Jobs completed"]["value"] == 3
        first, second, third = [p["sections"] for p in result["pilots"]]
        assert first["Ship kills"]["Total value"] == second["Ship kills"]["Total value"]
        assert "Wallet" not in third
        assert client.get(URL.replace(str(YEAR), str(YEAR+2))).status_code == 422
        assert client.get(URL.replace(str(YEAR), "2002")).status_code == 422


def test_permissions(monkeypatch):
    with sample() as (db, client):
        activity(db)
        mail(db, 1, START, 1001, [], 1200)
        db.commit()
        monkeypatch.setattr("app.services.yearly_wrap.effective_permissions", lambda *_: {})
        report = client.get(URL).json()
        assert set(report["account"]["sections"]) == {"Wallet", "Journal by type"}
        monkeypatch.setattr(analytics, "can_view_section", lambda *args, **kwargs: False)
        assert client.get(URL).status_code == 403


def demo(db):
    activity(db)
    number = 100
    for month, count in enumerate([4, 13, 8, 20, 6, 15, 12, 5, 17, 24, 11, 16], 1):
        for i in range(count):
            number += 1
            loss = i % 6 == 0
            pid = 1001 + (month + i) % 3
            mail(db, number, START.replace(month=month, day=i+1), pid if loss else 1004,
                 [1004] if loss else [1001, 1002] if i == 1 else [pid],
                 (65 + i*9 + month*3 + (720 if loss and month == 7 else 0))*1000000, 103 if loss else 100)
    db.commit()


if __name__ == "__main__":
    import json
    with sample() as (db, client):
        demo(db)
        print(json.dumps(client.get(URL).json()))
