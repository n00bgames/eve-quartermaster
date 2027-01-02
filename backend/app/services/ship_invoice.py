"""Reconcile the builder's preview against the current chain before sharing."""
from collections import Counter
from datetime import datetime, timezone
from decimal import Decimal
from typing import Annotated

from fastapi import HTTPException
from pydantic import BaseModel, Field, StringConstraints

from app.services.market import TRADE_HUBS

QUOTE_LABELS = {f"{hub.label} · {basis}" for hub in TRADE_HUBS.values() for basis in ("sell", "buy", "split")}

Amount = Annotated[str, StringConstraints(pattern=r"^([0-9]{1,15}(\.[0-9]{1,2})?)?$")]
TypeKey = Annotated[str, StringConstraints(pattern=r"^[1-9][0-9]{0,9}$")]
Quantities = dict[TypeKey, Annotated[int, Field(strict=True, gt=0, le=2**53-1)]]


class Rate(BaseModel, extra="forbid"):
    # A blank override follows the latest successful appraisal. Pre-2.8.9
    # drafts stored the effective price alone, with source set for quotes.
    price: Amount
    market: Amount | None = None
    stock_cost: Amount = ""
    purchase_cost: Amount = ""
    source: str = Field(default="", max_length=160)


class Charge(BaseModel, extra="forbid"):
    label: str = Field(max_length=80)
    amount: Amount


class Draft(BaseModel, extra="forbid"):
    prices: dict[TypeKey, Rate] = Field(max_length=2000)
    charges: list[Charge] = Field(max_length=20)


def inputs_for(plan, product, quantity, recipe, *, hull=False):
    """Use the same run allocation and per-copy rounding as buildPlanner.ts."""
    runs = (quantity + recipe["output"] - 1) // recipe["output"]
    remaining = runs
    copies = plan.copies.get(product, [])
    lots = []
    for copy in copies:
        take = min(remaining, copy.runs)
        lots.append((take, copy.me))
        remaining -= take
        if not remaining:
            break
    if remaining:
        default = plan.rootME if hull else plan.efficiencies.get(product, plan.componentME)
        lots.append((remaining, 0 if copies else default))
    return {line["id"]: sum(max(n, (line["quantity"] * n * (100 - me) + 99) // 100)
                             for n, me in lots) for line in recipe["inputs"]}


def material_lines(root, quantity, plan, items, available):
    # Accumulate all parents' needs before rounding a shared component's runs.
    ordered = []
    seen = set()
    def visit(key):
        if key in seen:
            return
        seen.add(key)
        recipe = items[key]["recipe"]
        if recipe and (key == root or plan.modes.get(key, "build") == "build"):
            for part in recipe["inputs"]:
                visit(part["id"])
        ordered.append(key)
    visit(root)
    need = Counter({root: quantity})
    billed = {}
    builds = {}
    for key in reversed(ordered):
        hull = key == root
        recipe = items[key]["recipe"]
        mode = "build" if hull else plan.modes.get(key, "build" if recipe else "buy")
        if not need[key] or mode == "exclude":
            continue
        if mode == "buy":
            billed[key] = need[key]
            available[key] -= min(available[key], need[key])
            continue
        if not recipe:
            raise HTTPException(422, "Choose Buy or add a recipe for every built item.")
        used = 0 if hull else min(available[key], need[key])
        if used:
            billed[key] = used
            available[key] -= used
        short = need[key] - used
        if short:
            inputs = inputs_for(plan, key, short, recipe, hull=hull)
            need.update(inputs)
            if not hull:
                builds[key] = (short, inputs)
    return billed, builds, need


def cents(value):
    return int(Decimal(value) * 100)


def publish(row, plan, items, stock, draft, quantities, expected_stock, *, previous=None):
    by_id = {i["id"]: i for i in items}
    if previous is not None:
        # The published material list and stock split are authoritative for a
        # price revision. Current hangar stock can include completed assemblies.
        names = {i["name"]: i["id"] for i in items}
        lines = previous["lines"]
        if (len(names) != len(items) or len({l["name"] for l in lines}) != len(lines)
                or any(l["name"] not in names or "on_hand" not in l for l in lines)):
            raise HTTPException(409, "Cannot match the saved materials. Review the manufacturing plan.")
        billed = {names[l["name"]]: l["quantity"] for l in lines}
        used = Counter({names[l["name"]]: l["on_hand"] for l in lines if l["on_hand"]})
        batches = []
    else:
        billed, used, batches = plan_quantities(row, plan, by_id, stock)
    return price_invoice(by_id, billed, used, batches, draft, quantities, expected_stock, previous)


def plan_quantities(row, plan, by_id, stock):
    available = Counter()
    for bucket in stock:
        if set(plan.selected).intersection(bucket["keys"]):
            available.update(bucket["items"])
    initial = available.copy()
    batches = [material_lines(row.product_id, 1 if plan.other_builds else row.quantity, build, by_id, available)
               for build in [plan, *plan.other_builds]]
    billed = Counter()
    for amounts, _, _ in batches:
        billed.update(amounts)
    # The total needed for a bought item stays constant even when stock changes.
    used = initial - available
    return billed, used, batches


def price_invoice(by_id, billed, used, batches, draft, quantities, expected_stock, previous):
    if ({str(k): v for k, v in billed.items()} != quantities
            or {str(k): v for k, v in used.items()} != expected_stock):
        raise HTTPException(409, "Materials changed. Refresh stock and check the invoice before sharing.")
    lines, extras, breakdown = [], [], []
    units = {}
    for key in sorted(billed, key=lambda k: by_id[k]["name"].casefold()):
        rate = draft.prices.get(str(key))
        if not rate or not (rate.price or rate.market):
            raise HTTPException(422, "Price every material before sharing.")
        unit = cents(rate.price or rate.market)
        units[key] = unit
        line = dict(name=by_id[key]["name"], quantity=billed[key], on_hand=used[key],
                    unit=str(unit), total=str(unit*billed[key]))
        market = rate.market if rate.market is not None else (rate.price if rate.source else "")
        if market:
            line["market"] = str(cents(market))
            if rate.source in QUOTE_LABELS:
                line["benchmark"] = rate.source
        if used[key] and rate.stock_cost:
            line["stock_cost"] = str(cents(rate.stock_cost))
        if billed[key] > used[key] and rate.purchase_cost:
            line["purchase_cost"] = str(cents(rate.purchase_cost))
        lines.append(line)
    hull_totals = []
    # Allocate a shared batch across its consumers. Informational only.
    for index, (amounts, builds, need) in enumerate(batches, 1):
        costs = Counter({key: units[key] * qty for key, qty in amounts.items()})
        hull_totals.append(sum(costs.values()))
        for key, (quantity, inputs) in reversed(builds.items()):
            cost = sum((costs[k] * qty + need[k] // 2) // need[k] for k, qty in inputs.items())
            costs[key] += cost
            prefix = f"#{index} · " if len(batches) > 1 else ""
            breakdown.append(dict(name=prefix + by_id[key]["name"], quantity=quantity, total=str(cost)))
    materials = sum(int(line["total"]) for line in lines)
    total = materials
    for charge in draft.charges:
        if not charge.amount:
            continue
        if not charge.label.strip():
            raise HTTPException(422, "Name each extra charge before sharing.")
        amount = cents(charge.amount)
        extras.append(dict(name=charge.label.strip(), total=str(amount)))
        total += amount
    if not lines and not extras:
        raise HTTPException(422, "Add a line before sharing an invoice.")
    result = dict(lines=lines, charges=extras, builds=breakdown, materials=str(materials),
                  hull_totals=list(map(str, hull_totals)) if len(batches) > 1 else [],
                  total=str(total), shared_at=datetime.now(timezone.utc).isoformat())
    if previous is not None:
        # Old quotes contain rolled-up costs, not the original per-hull allocation.
        # Keep those figures explicitly dated instead of inventing a new split.
        result["builds"] = previous["builds"]
        result["hull_totals"] = previous["hull_totals"]
        prior_rates = {l["name"]: l["unit"] for l in previous["lines"]}
        if previous.get("breakdown_at") or any(prior_rates[l["name"]] != l["unit"] for l in lines):
            result["breakdown_at"] = previous.get("breakdown_at") or previous["shared_at"]
    return result
