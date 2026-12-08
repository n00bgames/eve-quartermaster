from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Response
from sqlalchemy.orm import Session
from app.api.auth import get_current_user
from app.db.session import get_db
from app.models import User
from app.services.permissions import can_view_section
from app.services.market_orders import snapshot, claim_run, refresh_user

router = APIRouter(prefix="/market-orders", tags=["market-orders"])


def authorize(user, db):
    if not can_view_section(user, "market_orders", db):
        raise HTTPException(403, "Market Orders section access is required")


@router.get("")
def read_orders(response: Response, ignore_own: bool = True,
                current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    authorize(current_user, db)
    response.headers["Cache-Control"] = "private, no-store"
    return snapshot(db, current_user.id, ignore_own)


@router.post("/refresh", status_code=202)
def refresh_orders(background: BackgroundTasks, response: Response,
                   current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    authorize(current_user, db)
    response.headers["Cache-Control"] = "private, no-store"
    lease = claim_run(db, current_user.id)
    if lease:
        background.add_task(refresh_user, current_user.id, lease)
    return {"queued": bool(lease), "message": "Checking due snapshots" if lease else "A refresh is already running"}
