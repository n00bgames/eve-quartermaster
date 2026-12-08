"""Owner-only order monitoring. HTTP reads never initiate ESI work.

Each refresh checks durable cache expiry and acquires a conditional database
lease before making requests. Regional books are shared; character and structure
books include the current owner/consent identity. No transaction is held over ESI.
"""
from __future__ import annotations

import hashlib
import math
import re
import time
import uuid
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime

from fastapi import HTTPException
from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError

from app.db.session import SessionLocal
from app.models import User, EveCharacter, EsiToken, EveType, EveStation, Location
from app.models.market_orders import MarketOrderCache, MarketOrderRun
from app.services.esi_client import EsiClient
from app.services.esi_refresh import refresh_access_token
from app.services.esi_scope_policy import effective_token_scopes
from app.services.esi_transport import get_esi_transport, seconds
from app.services.permissions import can_view_section

ORDER_SCOPE = "esi-markets.read_character_orders.v1"
STRUCTURE_SCOPE = "esi-markets.structure_markets.v1"
LEASE_SECONDS = 1800


def iso(value):
    return datetime.fromtimestamp(value, timezone.utc).isoformat() if value else None


def identities(db, user_id):
    user = db.get(User, user_id, populate_existing=True)
    if not user or user.deleted_at or not can_view_section(user, "market_orders", db):
        return []
    result = []
    characters = db.scalars(select(EveCharacter).where(EveCharacter.owner_user_id == user_id).order_by(EveCharacter.name)).all()
    for char in characters:
        tokens = db.scalars(select(EsiToken).where(EsiToken.character_id == char.id,
            EsiToken.user_id == user_id, EsiToken.revoked_at.is_(None)).order_by(EsiToken.id.desc())).all()
        # A reauthorization supersedes older consent for this character.
        token = tokens[0] if tokens else None
        scopes = effective_token_scopes(token, db) if token else set()
        reason = "Sync opted out" if char.sync_opt_out else "Reconnect ESI with character market orders access" if ORDER_SCOPE not in scopes else None
        digest = hashlib.sha256(f"{token.id}:{token.sso_owner_hash}:{' '.join(sorted(scopes))}".encode()).hexdigest()[:24] if token else "none"
        result.append(dict(character_id=char.character_id, name=char.name, token_id=token.id if token else None,
            prefix=f"private:{user_id}:{digest}", structure_access=STRUCTURE_SCOPE in scopes, reason=reason))
    return result


def eligible(db, user_id, expected):
    user = db.get(User, user_id, populate_existing=True)
    token = db.get(EsiToken, expected["token_id"], populate_existing=True)
    if not user or user.deleted_at or not token or token.revoked_at or token.user_id != user_id:
        return False
    char = db.get(EveCharacter, token.character_id, populate_existing=True)
    if not char or char.owner_user_id != user_id or char.sync_opt_out or not can_view_section(user, "market_orders", db):
        return False
    latest = db.scalar(select(EsiToken.id).where(EsiToken.character_id == char.id,
        EsiToken.user_id == user_id, EsiToken.revoked_at.is_(None)).order_by(EsiToken.id.desc()).limit(1))
    scopes = effective_token_scopes(token, db)
    digest = hashlib.sha256(f"{token.id}:{token.sso_owner_hash}:{' '.join(sorted(scopes))}".encode()).hexdigest()[:24]
    return latest == token.id and ORDER_SCOPE in scopes and expected["prefix"] == f"private:{user_id}:{digest}"


def book_key(identity, order):
    if order["location_id"] >= 1_000_000_000_000:
        return f"{identity['prefix']}:structure:{order['location_id']}"
    return f"region:{order['region_id']}:type:{order['type_id']}"


def cached(db, key):
    row = db.get(MarketOrderCache, key)
    return dict(payload=row.payload, fetched=row.fetched_at, expires=row.expires_at,
        retry=row.retry_at, error=row.error, busy=row.lease_until > time.time()) if row else dict(
        payload=None, fetched=0, expires=0, retry=0, error=None, busy=False)


def ensure(db, model, pk, **defaults):
    if db.get(model, pk) is None:
        try:
            with db.begin_nested():
                db.add(model(**defaults))
                db.flush()
        except IntegrityError:
            pass  # Another process inserted the same cache/run.


def claim_run(db, user_id):
    now, lease = time.time(), uuid.uuid4().hex
    ensure(db, MarketOrderRun, user_id, user_id=user_id)
    acquired = db.execute(update(MarketOrderRun).where(MarketOrderRun.user_id == user_id,
        MarketOrderRun.lease_until <= now).values(lease=lease, lease_until=now + LEASE_SECONDS,
        started_at=now, message="Checking due ESI snapshots")).rowcount
    db.commit()
    return lease if acquired else None


def expiry(headers, fallback):
    now = time.time()
    try:
        expires = parsedate_to_datetime(headers["Expires"]).timestamp()
    except (ValueError, KeyError, TypeError, OverflowError):
        control = re.search(r"(?:^|,)\s*max-age=(\d+)", headers.get("Cache-Control", ""))
        expires = now + (max(0, int(control[1]) - int(headers.get("Age", "0"))) if control else fallback)
    # Honor server expiry. Even an already expired response gets a short cooldown.
    return max(now + 15, expires)


def validate_orders(rows, *, character=False):
    if not isinstance(rows, list):
        raise ValueError("Incomplete market response")
    for row in rows:
        if not isinstance(row, dict):
            raise ValueError("Invalid market row")
        for name in ("order_id", "type_id", "location_id", "volume_remain") + (("region_id",) if character else ()):
            if type(row.get(name)) is not int or row[name] < (0 if name == "volume_remain" else 1):
                raise ValueError("Invalid market identifiers or quantity")
        if type(row.get("price")) not in (int, float) or not math.isfinite(row["price"]) or row["price"] <= 0:
            raise ValueError("Invalid market price")
        if type(row.get("is_buy_order")) is not bool:
            raise ValueError("Invalid market direction")
        if character and type(row.get("is_corporation")) is not bool:
            raise ValueError("Invalid order ownership")
    if len({r["order_id"] for r in rows}) != len(rows):
        raise ValueError("Market pages changed during collection; retry later")


async def fetch_pages(client, path, params, old, fallback, *, character=False):
    pages, total, modified, expires = {}, 1, None, []
    for page in range(1, 2001):
        previous = (old or {}).get("pages", {}).get(str(page), {})
        headers = client.headers()
        if previous.get("etag"):
            headers["If-None-Match"] = previous["etag"]
        response = await get_esi_transport().request("GET", path, headers=headers,
            params={"datasource": "tranquility", **params, **({"page": page} if not character else {})})
        if response.status_code not in (200, 304):
            raise HTTPException(response.status_code, "Market snapshot unavailable", headers={
                "Retry-After": response.headers.get("Retry-After", response.headers.get("X-ESI-Error-Limit-Reset", "300"))})
        if response.status_code == 304:
            if "rows" not in previous:
                raise ValueError("Market cache cannot satisfy conditional response")
            rows = previous["rows"]
        else:
            rows = response.json()
        # ESI omits is_buy_order on some character SELL orders.
        if character and isinstance(rows, list):
            rows = [{"is_buy_order": False, **r} if isinstance(r, dict) else r for r in rows]
        validate_orders(rows, character=character)
        count = 1 if character else int(response.headers.get("X-Pages", previous.get("count", 1)))
        if count < 1 or count > 2000 or (page > 1 and count != total):
            raise ValueError("Market pagination changed; retry later")
        total = count
        stamp = response.headers.get("Last-Modified", previous.get("modified") if response.status_code == 304 else None)
        if total > 1 and not stamp:
            raise ValueError("Market pagination has no consistent snapshot timestamp")
        if page > 1 and stamp != modified:
            raise ValueError("Market pages changed during collection; retry later")
        modified = stamp
        expires.append(expiry(response.headers, fallback))
        pages[str(page)] = dict(rows=rows, etag=response.headers.get("ETag", previous.get("etag") if response.status_code == 304 else None),
            modified=stamp, count=total)
        if page == total:
            break
    rows = [row for p in pages.values() for row in p["rows"]]
    validate_orders(rows, character=character)
    return dict(pages=pages, orders=rows), min(expires)


async def collect(key, client, path, params, fallback, *, identity=None, user_id=None, character=False):
    now, lease = time.time(), uuid.uuid4().hex
    with SessionLocal() as db:
        if identity and not eligible(db, user_id, identity):
            return
        ensure(db, MarketOrderCache, key, key=key)
        acquired = db.execute(update(MarketOrderCache).where(MarketOrderCache.key == key,
            MarketOrderCache.lease_until <= now, MarketOrderCache.expires_at <= now,
            MarketOrderCache.retry_at <= now).values(lease=lease, lease_until=now + LEASE_SECONDS)).rowcount
        old = cached(db, key)["payload"]
        db.commit()
    if not acquired:
        return
    try:
        payload, expires = await fetch_pages(client, path, params, old, fallback, character=character)
        values = dict(payload=payload, fetched_at=time.time(), expires_at=expires, retry_at=0, error=None)
    except Exception as exc:
        code = exc.status_code if isinstance(exc, HTTPException) else None
        delay = max(1200 if code in (401, 403, 404) else 300,
                    seconds((exc.headers or {}).get("Retry-After"), 300) if isinstance(exc, HTTPException) else 300)
        values = dict(retry_at=time.time() + delay,
            error="Access denied; reconnect ESI or check structure market access" if code in (401, 403) else
                  "Market snapshot unavailable; prior data retained until a complete refresh succeeds")
        if identity and code in (401, 403, 404):
            values.update(payload=None, expires_at=0)
    with SessionLocal() as db:
        if identity and not eligible(db, user_id, identity):
            values = dict(payload=None, expires_at=0, error="Authorization changed during refresh")
        db.execute(update(MarketOrderCache).where(MarketOrderCache.key == key, MarketOrderCache.lease == lease)
            .values(**values, lease_until=0, lease=None))
        db.commit()


async def refresh_user(user_id, lease):
    try:
        with SessionLocal() as db:
            pilots = identities(db, user_id)
        seen = set()
        for identity in pilots:
            if identity["reason"]:
                continue
            with SessionLocal() as db:
                if not eligible(db, user_id, identity):
                    continue
                own = cached(db, identity["prefix"] + ":orders")
                # No OAuth exchange unless at least one authorized feed is due.
                orders = (own["payload"] or {}).get("orders", [])
                due = not own["busy"] and max(own["expires"], own["retry"]) <= time.time()
                due_books = False
                for order in orders:
                    if order["is_buy_order"] or order["is_corporation"] or (order["location_id"] >= 1_000_000_000_000 and not identity["structure_access"]):
                        continue
                    entry = cached(db, book_key(identity, order))
                    if not entry["busy"] and max(entry["expires"], entry["retry"]) <= time.time():
                        due_books = True
                        break
                if not (due or due_books):
                    continue
                token = db.get(EsiToken, identity["token_id"])
                db.commit()  # No transaction remains open while SSO is awaited.
                try:
                    access = await refresh_access_token(token)
                except Exception:
                    # Avoid repeated failed SSO exchanges from tabs / manual clicks.
                    key = identity["prefix"] + ":orders"
                    ensure(db, MarketOrderCache, key, key=key)
                    db.execute(update(MarketOrderCache).where(MarketOrderCache.key == key).values(
                        payload=None, error="ESI authorization unavailable; check the character in ESI Sync", retry_at=time.time()+1200, expires_at=0))
                    db.commit()
                    continue
            client = EsiClient(access)
            await collect(identity["prefix"] + ":orders", client, f"/characters/{identity['character_id']}/orders/", {},
                1200, identity=identity, user_id=user_id, character=True)
            with SessionLocal() as db:
                if not eligible(db, user_id, identity):
                    continue
                orders = (cached(db, identity["prefix"] + ":orders")["payload"] or {}).get("orders", [])
            for order in orders:
                if order["is_buy_order"] or order["is_corporation"]:
                    continue
                private = order["location_id"] >= 1_000_000_000_000
                if private and not identity["structure_access"]:
                    continue
                key = book_key(identity, order)
                if key in seen:
                    continue
                seen.add(key)
                # Sequential work bounds burst/concurrency; the shared transport observes rate limits.
                await collect(key, client if private else EsiClient(),
                    f"/markets/structures/{order['location_id']}/" if private else f"/markets/{order['region_id']}/orders/",
                    {} if private else {"type_id": order["type_id"], "order_type": "sell"}, 300,
                    identity=identity if private else None, user_id=user_id)
        message = "Refresh complete. ESI-cached feeds are reused until their expiry."
    except Exception:
        message = "Refresh interrupted. Saved snapshots are retained; retry after the cooldown."
    finally:
        with SessionLocal() as db:
            db.execute(update(MarketOrderRun).where(MarketOrderRun.user_id == user_id, MarketOrderRun.lease == lease)
                .values(lease=None, lease_until=0, completed_at=time.time(), message=locals().get("message", "Refresh interrupted")))
            db.commit()


def compare(order, book, own_ids, ignore_own, *, feed_fetched=0, now=None):
    now = time.time() if now is None else now
    fresh = book["expires"] > now and not book["error"] and book["payload"] is not None
    rows = [r for r in (book["payload"] or {}).get("orders", []) if not r["is_buy_order"]
        and r["type_id"] == order["type_id"] and r["location_id"] == order["location_id"]] if fresh else []
    match = next((r for r in rows if r["order_id"] == order["order_id"]), None)
    current = match if match and book["fetched"] >= feed_fetched else order
    price = current["price"]
    competitors = [r for r in rows if r["order_id"] != order["order_id"] and (not ignore_own or r["order_id"] not in own_ids)]
    lower = sorted((r for r in competitors if r["price"] < price), key=lambda r: (-r["price"], r["order_id"]))
    upper = sorted((r for r in competitors if r["price"] > price), key=lambda r: (r["price"], r["order_id"]))
    tied = [r for r in competitors if r["price"] == price]
    lowest = min((r["price"] for r in competitors), default=None)
    # Absence from the newer book is not proof of a sale/cancellation.
    status = "unknown" if not fresh or not match else "undercut" if lower else "tied" if tied else "best"
    def compact(row):
        return dict(order_id=row["order_id"], price=row["price"], volume_remain=row["volume_remain"],
            own_character=own_ids.get(row["order_id"]))
    return dict(price=price, volume_remain=current["volume_remain"], price_source="market book" if current is match else "character feed",
        status=status, lowest_competing_price=lowest, cheaper_count=len(lower), tied_count=len(tied),
        cheaper=[compact(r) for r in lower[:5]], higher=[compact(r) for r in upper[:5]],
        tied=[compact(r) for r in sorted(tied, key=lambda r: r["order_id"])[:5]],
        book_fetched_at=iso(book["fetched"]), book_expires_at=iso(book["expires"]), book_stale=not fresh,
        book_warning=book["error"] or ("Order absent from this book; refresh the character feed when due" if fresh and not match else None))


def snapshot(db, user_id, ignore_own=True):
    pilots = identities(db, user_id)
    own_ids, feeds = {}, {}
    for pilot in pilots:
        feed = cached(db, pilot["prefix"] + ":orders") if not pilot["reason"] else cached(db, "unavailable")
        feeds[pilot["character_id"]] = feed
        for order in (feed["payload"] or {}).get("orders", []):
            if not order["is_corporation"]:
                own_ids[order["order_id"]] = pilot["name"]
    orders, characters = [], []
    # Names are read from existing SDE only; opening this page never makes ESI requests.
    names, places, books = {}, {}, {}
    for pilot in pilots:
        feed = feeds[pilot["character_id"]]
        sells = [o for o in (feed["payload"] or {}).get("orders", []) if not o["is_buy_order"] and not o["is_corporation"]]
        characters.append(dict(character_id=pilot["character_id"], name=pilot["name"], sell_count=len(sells),
            warning=pilot["reason"] or feed["error"], fetched_at=iso(feed["fetched"]), expires_at=iso(feed["expires"]),
            stale=feed["expires"] <= time.time(), structure_access=pilot["structure_access"]))
        for order in sells:
            type_id, location = order["type_id"], order["location_id"]
            if type_id not in names:
                item = db.get(EveType, type_id)
                names[type_id] = item.name if item else f"Type {type_id}"
            if location not in places:
                station = db.get(EveStation, location) if location < 1_000_000_000_000 else None
                known = db.scalar(select(Location.name).where(Location.eve_location_id == location).limit(1))
                places[location] = station.name if station and station.name else known or (f"Structure {location}" if location >= 1_000_000_000_000 else f"Station {location}")
            key = book_key(pilot, order)
            if key not in books:
                books[key] = cached(db, key)
            book = books[key]
            if location >= 1_000_000_000_000 and not pilot["structure_access"]:
                book = cached(db, "unavailable")
                book["error"] = "Reconnect ESI with structure market access"
            result = compare(order, book, own_ids, ignore_own, feed_fetched=feed["fetched"])
            if feed["error"] or feed["expires"] <= time.time():
                result["status"] = "unknown"
            orders.append(dict(order_id=order["order_id"], character_id=pilot["character_id"], character_name=pilot["name"],
                type_id=type_id, item_name=names[type_id], location_id=location, location_name=places[location],
                region_id=order["region_id"], volume_total=order.get("volume_total"), issued=order.get("issued"),
                feed_fetched_at=iso(feed["fetched"]), feed_expires_at=iso(feed["expires"]), **result))
    run = db.get(MarketOrderRun, user_id)
    return dict(characters=characters, orders=sorted(orders, key=lambda o: (o["status"] != "undercut", o["item_name"], o["character_name"], o["order_id"])),
        refreshing=bool(run and run.lease_until > time.time()), message=run.message if run else None,
        completed_at=iso(run.completed_at) if run else None, ignore_own=ignore_own)
