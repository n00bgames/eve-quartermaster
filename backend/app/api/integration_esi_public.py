import asyncio
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Path
from sqlalchemy.orm import Session
from app.api.integration_keys import private
from app.api.integrations import scoped, cache_put
from app.db.session import get_db
from app.models.intel import IntelSourceCache
from app.services import integration_keys as keys
from app.services.intel_sources import PublicSource
from app.domain.intel import utc

router = APIRouter(prefix='/integrations/v1', tags=['public ESI integration'], dependencies=[Depends(private)])


@router.get('/esi/public/{kind}/{eve_id}')
async def metadata(kind:Literal['character','corporation','alliance','type','system'],eve_id:int=Path(gt=0,le=2147483647),
    principal=Depends(scoped(None)),db:Session=Depends(get_db)):
    scope = 'sde:read' if kind in ['type','system'] else 'intel:read'
    keys.checked(db,principal,scope)
    key=f'integration-public-esi:{kind}:{eve_id}';saved=db.get(IntelSourceCache,key)
    if saved and utc(saved.expires_at)>keys.now():return {'source':'public ESI','cached':True,'result':saved.payload}
    db.rollback();source=PublicSource()
    try:
        if kind in ['character','corporation','alliance']:task=source.profile(kind,eve_id)
        else:task=source.esi.get(f'/universe/{"types" if kind=="type" else "systems"}/{eve_id}/')
        result=await asyncio.wait_for(task,timeout=30)
        if not isinstance(result,dict):raise ValueError('Invalid public ESI result')
        keys.checked(db,principal,scope);cache_put(db,key,result,600);db.commit()
        return {'source':'public ESI','cached':False,'result':result}
    except asyncio.TimeoutError as exc:raise HTTPException(504,'Public ESI metadata timed out') from exc
    except HTTPException:raise
    except Exception as exc:raise HTTPException(502,'Public ESI metadata is unavailable') from exc
    finally:await source.close()
