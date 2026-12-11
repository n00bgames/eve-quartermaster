"""Shareable community-only PI information, separate from personal survey access."""
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from app.api.integration_keys import private
from app.api.integrations import scoped
from app.db.session import get_db
from app.services import integration_keys as keys
from app.services.pi_resource_search import search
from app.schemas.integration_pi_resources import PiResources

router = APIRouter(prefix='/integrations/v1', tags=['public PI resources'], dependencies=[Depends(private)])


@router.get('/pi/resources', response_model=PiResources)
def resources(q: str = Query('', max_length=200), center: str = Query('', max_length=255),
    jumps: int = Query(3, ge=0, le=20), resource: str = Query('', max_length=40),
    metric: Literal['density', 'measured'] = 'density', limit: int = Query(5, ge=1, le=50),
    exact: bool = False, security: Literal['high', 'low', 'null', 'no_null'] | None = None,
    principal=Depends(scoped('pi:resources:public')), db: Session = Depends(get_db)):
    """Rank eligible planets or return an exact planet's full resource list.

    Public SDE/community-cache projection only. Personal/shared survey rows,
    survey notes, reported sizes and character locations are never queried.
    Unknown readings sort after known values; ties prefer fewer gate jumps.
    """
    keys.checked(db, principal, 'pi:resources:public')
    try:
        result = search(db, q=q, center=center, jumps=jumps, resource=resource, metric=metric, limit=limit, exact=exact, security=security)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    keys.checked(db, principal, 'pi:resources:public')
    return result
