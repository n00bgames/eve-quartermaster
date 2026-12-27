from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.router import api_router
from app.core.config import get_settings

settings = get_settings()


@asynccontextmanager
async def lifespan(_: FastAPI):
    from app.api.esi import resume_pending_contact_sync_jobs

    from app.services.intel_collection import start_worker, stop_worker

    from app.db.watchdog import start_watchdog, stop_watchdog
    start_watchdog()
    resume_pending_contact_sync_jobs()
    start_worker()
    from app.services.local_scan import start_cleanup, stop_cleanup
    start_cleanup()
    from app.services.journey_worker import start_journey_worker, stop_journey_worker
    start_journey_worker()
    from app.services.intel_membership import start_membership_worker, stop_membership_worker
    start_membership_worker()
    from app.services.structure_timers import start_worker as start_timers, stop_worker as stop_timers
    start_timers()
    from app.services.undocked import start_worker as start_undocked, stop_worker as stop_undocked
    from app.services.notification_delivery import start_worker as start_delivery, stop_worker as stop_delivery
    start_undocked(); start_delivery()
    from app.services.eqmbot_worker import start_worker as start_eqmbot, stop_worker as stop_eqmbot
    start_eqmbot()
    from app.services.route_activity import start_worker as start_activity, stop_worker as stop_activity
    start_activity()
    try:
        yield
    finally:
        await stop_activity()
        await stop_eqmbot()
        await stop_delivery()
        await stop_undocked()
        await stop_timers()
        await stop_membership_worker()
        await stop_journey_worker()
        await stop_watchdog()
        await stop_worker()
        await stop_cleanup()
        from app.services.esi_transport import close_esi_transport
        await close_esi_transport()


app = FastAPI(title="eve-quartermaster", version="2.7.10", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(api_router, prefix=settings.api_prefix)
