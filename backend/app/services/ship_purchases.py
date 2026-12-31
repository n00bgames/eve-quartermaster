"""Reconcile purchased quantities against the frozen customer estimate, never live stock."""
import base64
from collections import Counter
from datetime import datetime, timezone
import hashlib
import secrets

from fastapi import HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select

from app.models.manufacturing import ShipPurchase
from app.services.ship_invoice import Amount, cents
from app.services.ship_job_projects import utc


class PurchaseLine(BaseModel, extra="forbid"):
    index: int = Field(strict=True, ge=0, lt=2000)
    quantity: int = Field(strict=True, ge=1, le=2**53-1)
    paid: Amount


def records(db, job):
    return list(db.scalars(select(ShipPurchase).where(ShipPurchase.job_id == job.id)
                           .order_by(ShipPurchase.recorded_at, ShipPurchase.id)))


def needed(estimate):
    return {index: line["quantity"] - line["on_hand"] for index, line in enumerate(estimate["lines"])
            if line["quantity"] > line["on_hand"]}


def view(db, job):
    estimate = job.customer_invoice if job else None
    if not estimate or any("on_hand" not in line for line in estimate["lines"]):
        return estimate
    counts, amounts = Counter(), Counter()
    receipts = []
    for record in records(db, job):
        for entry in record.lines:
            counts[entry["index"]] += entry["quantity"]
            amounts[entry["index"]] += int(entry["paid"])
        receipts.append(dict(id=record.id, recorded_at=utc(record.recorded_at),
                             image=bool(record.image_hash), lines=record.lines))
    stock = sum(line["on_hand"] * int(line.get("stock_cost", line["unit"])) for line in estimate["lines"])
    extras = sum(int(charge["total"]) for charge in estimate["charges"])
    purchased = sum(amounts.values())
    lines = [dict(index=i, required=qty, bought=counts[i], paid=str(amounts[i]))
             for i, qty in needed(estimate).items()]
    actual = dict(stock=str(stock), extras=str(extras), purchased=str(purchased),
                  total=str(stock + extras + purchased), receipts=receipts, lines=lines,
                  complete=all(line["required"] == line["bought"] for line in lines))
    return {**estimate, "actual": actual}


def record(db, job, entries, image):
    estimate = job.customer_invoice
    if not estimate or estimate.get("hidden") or any("on_hand" not in l for l in estimate["lines"]):
        raise HTTPException(409, "Share an estimate with the stock breakdown before recording purchases.")
    previous = records(db, job)
    digest = hashlib.sha256(image).hexdigest() if image else None
    if digest and any(p.image_hash == digest for p in previous):
        raise HTTPException(409, "This screenshot is already attached to the order.")
    if len(previous) >= 100:
        raise HTTPException(422, "This order already has 100 purchase records.")
    remaining = needed(estimate)
    for receipt in previous:
        for line in receipt.lines:
            remaining[line["index"]] -= line["quantity"]
    lines = []
    for entry in entries:
        if not entry.paid or entry.quantity > remaining.get(entry.index, 0):
            raise HTTPException(422, "Enter the amount paid and check the remaining quantity for each item.")
        remaining[entry.index] -= entry.quantity
        lines.append(dict(index=entry.index, quantity=entry.quantity, paid=str(cents(entry.paid))))
    db.add(ShipPurchase(id=secrets.token_hex(16), job_id=job.id, lines=lines,
                        recorded_at=datetime.now(timezone.utc), screenshot=image, image_hash=digest))


def purchase(db, job, key):
    receipt = db.scalar(select(ShipPurchase).where(ShipPurchase.id == key, ShipPurchase.job_id == job.id))
    if not receipt:
        raise HTTPException(404, "Purchase unavailable.")
    return receipt


def screenshot(db, job, key):
    image = purchase(db, job, key).screenshot
    if not image:
        raise HTTPException(404, "Screenshot unavailable.")
    return {"data_url": "data:image/webp;base64," + base64.b64encode(image).decode("ascii")}
