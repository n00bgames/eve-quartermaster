from io import BytesIO

from pypdf import PdfReader
from tests.test_manufacturing_templates import client, payload


def pages(response):
    assert response.status_code == 200, response.text[:100]
    assert "no-store" in response.headers["cache-control"]
    assert response.headers["content-type"] == "application/pdf"
    return [page.extract_text() for page in PdfReader(BytesIO(response.content)).pages]


def test_weighted_purchases(client):
    c, _ = client
    rows = [{"item": "Test & Ore", "quantity": 1, "price": "3.00"},
            {"item": "test & ore", "quantity": 2, "price": "4.00"}]
    result = pages(c.post("/manufacturing/purchases/pdf", json={"rows": rows}))[0]
    assert "11.00 ISK paid" in result and "3.666667" in result and "Test & Ore" in result
    for bad in ([], [dict(rows[0], quantity=0)], [dict(rows[0], price="1.123")]):
        assert c.post("/manufacturing/purchases/pdf", json={"rows": bad}).status_code == 422


def test_saved_job_and_ledger(client):
    c, _ = client
    path = "/manufacturing/jobs"
    first = c.post(path, json={**payload(), "cost_to_run": 75, "notes": "Build <one> & test"}).json()
    second = c.post(path, json={**payload(), "name": "Second build", "items": payload()["items"] * 90})
    assert second.status_code == 200
    single = pages(c.get(path + "/pdf", params={"job_id": first["id"]}))
    assert len(single) == 1 and "475.00" in single[0] and "Build <one> & test" in single[0]
    assert "Second build" not in single[0]
    ledger = pages(c.get(path + "/pdf"))
    assert len(ledger) >= 4 and "Second build" in ledger[0] and "Production plan" in ledger[-1]
    assert "Paid / unit" in ledger[1]
    assert c.get(path + "/pdf?job_id=999").status_code == 404


def test_reviewed_purchase_preserves_name_and_prices(client):
    from app.models import EveType
    c, db = client
    db.add(EveType(type_id=441, name="Demo Ore II"))
    db.commit()
    batch = [{"item_name": "Demo Ore", "quantity": n, "price_paid": price, "exact_name": True}
             for n, price in [(1, 2), (2, 4)]]
    saved = c.post("/manufacturing/jobs", json={**payload(), "items": batch}).json()
    assert saved["paid_total"] == 10
    assert all(i["item_name"] == "Demo Ore" for i in saved["items"])
