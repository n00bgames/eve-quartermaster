from fastapi import APIRouter, Depends, HTTPException, Query, Response
from sqlalchemy.orm import Session

from app.api.auth import get_current_user
from app.db.session import get_db
from app.models import User
from app.services.permissions import can_view_section
from app.services.skill_point_history import history

router = APIRouter(prefix='/esi/skill-point-history', tags=['esi'])


@router.get('')
def skill_point_history(response: Response, days: int = Query(365, ge=0, le=3650),
                        character_id: int | None = Query(None, ge=1),
                        training_sp_per_hour: float = Query(2700, ge=0, le=20000, allow_inf_nan=False),
                        current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if not can_view_section(current_user, 'skills', db):
        raise HTTPException(403, 'Skills section access is required')
    response.headers['Cache-Control'] = 'private, no-store'
    return history(db, current_user, days=days, character_id=character_id, training_sp_per_hour=training_sp_per_hour)
