"""One shared public average-price feed, fetched only on explicit request."""
from __future__ import annotations

import asyncio
import math
import time
import uuid
from datetime import datetime, timezone

from sqlalchemy import update

from app.models.market_orders import MarketOrderCache
from app.services.esi_client import EsiClient
from app.services.market_orders import ensure, expiry

KEY = "public:pi-overview:average-prices:v1"


def snapshot(row, now):
    return {
        "prices": (row.payload or {}).get("prices", {}),
        "fetched_at": datetime.fromtimestamp(row.fetched_at, timezone.utc).isoformat() if row.fetched_at else None,
        "expires_at": datetime.fromtimestamp(row.expires_at, timezone.utc).isoformat() if row.expires_at else None,
        "status": "fresh" if row.payload and row.expires_at > now else "stale" if row.payload else "unavailable",
        "busy": row.lease_until > now,
        "notice": row.error,
        "basis": "ESI universe-wide average prices; gross estimates, not executable orders or profit",
    }


async def overview_prices(db, client=None):
    now, lease = time.time(), uuid.uuid4().hex
    ensure(db, MarketOrderCache, KEY, key=KEY)
    acquired = db.execute(update(MarketOrderCache).where(
        MarketOrderCache.key == KEY, MarketOrderCache.expires_at <= now,
        MarketOrderCache.retry_at <= now, MarketOrderCache.lease_until <= now,
    ).values(lease=lease, lease_until=now + 20)).rowcount
    db.commit()  # Do not hold a transaction across the upstream request.
    if acquired:
        try:
            rows, headers = await asyncio.wait_for((client or EsiClient()).get_with_headers("/markets/prices/"), timeout=8)
            if not isinstance(rows, list):
                raise ValueError("Invalid price feed")
            prices = {}
            for row in rows:
                if not isinstance(row, dict) or type(row.get("type_id")) is not int or row["type_id"] <= 0:
                    continue
                price = row.get("average_price")
                if type(price) in (int, float) and math.isfinite(price) and price > 0:
                    prices[str(row["type_id"])] = price
            if not prices:
                raise ValueError("Empty price feed")
            values = dict(payload={"prices": prices}, fetched_at=time.time(),
                          expires_at=expiry(headers, 3600), retry_at=0, error=None)
        except Exception:
            values = dict(retry_at=time.time() + 60, error="Price feed unavailable; any retained estimates are stale. Retry in a minute.")
        db.execute(update(MarketOrderCache).where(MarketOrderCache.key == KEY, MarketOrderCache.lease == lease)
                   .values(**values, lease=None, lease_until=0))
        db.commit()
    row = db.get(MarketOrderCache, KEY, populate_existing=True)
    return snapshot(row, time.time())
