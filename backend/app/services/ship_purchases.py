"""Reconcile recorded purchases against the currently shared estimate."""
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
    index: int | None = Field(default=None, strict=True, ge=0, lt=2000)
    name: str | None = Field(default=None, max_length=255)
    quantity: int = Field(strict=True, ge=1, le=2**53-1)
    paid: Amount


def records(db, job):
    return list(db.scalars(select(ShipPurchase).where(ShipPurchase.job_id == job.id)
                           .order_by(ShipPurchase.recorded_at, ShipPurchase.id)))


def needed(estimate):
    return {index: line["quantity"] - line["on_hand"] for index, line in enumerate(estimate["lines"])
            if line["quantity"] > line["on_hand"]}


def normalized(name):
    return " ".join(name.split()).casefold()


def revise(db, job, estimate):
    """Reconcile receipt indexes before replacing the shared snapshot in this transaction."""
    previous = job.customer_invoice
    if previous.get("hidden"):
        estimate["hidden"] = True
    receipts = records(db, job)
    if not receipts:
        return
    # Existing snapshots identify SDE items by name. Never reuse positional
    # indexes after a recipe change or guess between ambiguous matches.
    old = previous["lines"]
    new = estimate["lines"]
    indices = {normalized(line["name"]): i for i, line in enumerate(new)}
    if len(indices) != len(new) or len({normalized(line["name"]) for line in old}) != len(old):
        raise HTTPException(409, "Duplicate material names prevent matching purchases. The estimate is unchanged.")
    bought = Counter()
    changes = []
    for receipt in receipts:
        mapped = []
        for entry in receipt.lines:
            # An unquoted purchase may now be in the recipe. Match it once,
            # or keep it as a separate actual expense outside the estimate.
            name = entry["name"] if "name" in entry else old[entry["index"]]["name"]
            index = indices.get(normalized(name))
            if index is None and "name" in entry:
                mapped.append(entry)
                continue
            bought[name if index is None else new[index]["name"]] += entry["quantity"]
            mapped.append(dict(index=index, quantity=entry["quantity"], paid=entry["paid"]))
        if mapped != receipt.lines:
            changes.append((receipt, mapped))
    for name, quantity in bought.items():
        index = indices.get(normalized(name))
        if index is None or new[index]["quantity"] < quantity:
            raise HTTPException(409, f"Keep at least {quantity:,} units of {name} in the estimate to cover recorded purchases.")
        line = new[index]
        # The latest stock sync can include these same purchased units.
        # The manufacturing plan still uses physical stock for availability.
        line["on_hand"] = min(line["on_hand"], line["quantity"] - quantity)
    for receipt, mapped in changes:
        receipt.lines = mapped


def view(db, job):
    estimate = job.customer_invoice if job else None
    if not estimate or any("on_hand" not in line for line in estimate["lines"]):
        return estimate
    counts, amounts = Counter(), Counter()
    unquoted = 0
    receipts = []
    for record in records(db, job):
        for entry in record.lines:
            if "name" in entry:
                unquoted += int(entry["paid"])
                continue
            counts[entry["index"]] += entry["quantity"]
            amounts[entry["index"]] += int(entry["paid"])
        receipt = dict(id=record.id, recorded_at=utc(record.recorded_at),
                       image=bool(record.image_hash), lines=[l for l in record.lines if "index" in l])
        other = [l for l in record.lines if "name" in l]
        if other:
            receipt["other"] = other
        receipts.append(receipt)
    stock = sum(line["on_hand"] * int(line.get("stock_cost", line["unit"])) for line in estimate["lines"])
    extras = sum(int(charge["total"]) for charge in estimate["charges"])
    purchased = sum(amounts.values()) + unquoted
    lines = [dict(index=i, required=qty, bought=counts[i], paid=str(amounts[i]))
             for i, qty in needed(estimate).items()]
    actual = dict(stock=str(stock), extras=str(extras), purchased=str(purchased),
                  total=str(stock + extras + purchased), receipts=receipts, lines=lines,
                  complete=all(line["required"] == line["bought"] for line in lines))
    if unquoted:
        actual["unquoted"] = str(unquoted)
    return {**estimate, "actual": actual}


def record(db, job, entries, image):
    estimate = job.customer_invoice
    if not estimate or estimate.get("hidden") or any("on_hand" not in l for l in estimate["lines"]):
        raise HTTPException(409, "Share an estimate with the stock breakdown before recording purchases.")
    if not entries and not image:
        raise HTTPException(422, "Add a purchase or attach a screenshot.")
    previous = records(db, job)
    digest = hashlib.sha256(image).hexdigest() if image else None
    if digest and any(p.image_hash == digest for p in previous):
        raise HTTPException(409, "This screenshot is already attached to the order.")
    if len(previous) >= 100:
        raise HTTPException(422, "This order already has 100 purchase records.")
    remaining = needed(estimate)
    for receipt in previous:
        for line in receipt.lines:
            if "index" in line:
                remaining[line["index"]] -= line["quantity"]
    lines = []
    for entry in entries:
        if not entry.paid or (entry.index is None) == (entry.name is None):
            raise HTTPException(422, "Choose one item or enter a name and include the amount paid.")
        index = entry.index
        if entry.name is not None:
            name = " ".join(entry.name.split())
            if not name:
                raise HTTPException(422, "Enter the purchased item name.")
            matches = [i for i, line in enumerate(estimate["lines"]) if normalized(line["name"]) == normalized(name)]
            if len(matches) > 1:
                raise HTTPException(409, "Select the exact estimate line for this purchase.")
            if not matches:
                lines.append(dict(name=name, quantity=entry.quantity, paid=str(cents(entry.paid))))
                continue
            index = matches[0]
        if entry.quantity > remaining.get(index, 0):
            raise HTTPException(422, "Enter the amount paid and check the remaining quantity for each item.")
        remaining[index] -= entry.quantity
        lines.append(dict(index=index, quantity=entry.quantity, paid=str(cents(entry.paid))))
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
