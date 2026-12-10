"""Bounded, explicit station quotes for the SDE PI chain browser."""
import asyncio
from app.services.esi_client import EsiClient
from app.services.pi_market import fetch_book


async def chain_prices(type_ids, hub):
    semaphore = asyncio.Semaphore(3)
    async def item(type_id):
        async with semaphore:
            try:
                book = await asyncio.wait_for(fetch_book(EsiClient(), hub, type_id), timeout=6)
                price = min((row['price'] for row in book['asks']), default=None)
                return str(type_id), dict(price=price, fetched_at=book['fetched_at'], expires_at=book['expires_at'], status='available' if price else 'no_orders')
            except Exception:
                return str(type_id), dict(price=None, fetched_at=None, expires_at=None, status='unavailable')
    return dict(await asyncio.gather(*(item(type_id) for type_id in type_ids)))
