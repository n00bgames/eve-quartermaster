from datetime import datetime, timezone
import time
from fastapi import APIRouter, Depends, HTTPException, Query, Response
from sqlalchemy import select
from sqlalchemy.orm import Session
from app.api.auth import get_current_user
from app.api.planetary_industry import require_planetary_view
from app.db.session import get_db
from app.models import User, EveType
from app.models.pi_resources import PiResourceImport, PiResourceProvider
from app.schemas.pi_resources import ClearSurvey, SurveyPreview
from app.services.permissions import ROLE_RANK, role_rank
from app.services.pi_resource_catalog import RESOURCE_NAMES, catalog, nearby_systems
from app.services.pi_resource_provider import TTL, provider_status, refresh_provider
from app.services.pi_resource_surveys import apply_preview, clear_override, latest_cells, latest_poco_taxes, latest_sizes, make_preview, resolve_cells, resolve_poco_tax, resolve_size, revision, visible_surveys

def private_response(response: Response):
    response.headers['Cache-Control']='private, no-store'


router=APIRouter(prefix='/planetary-industry/resources',tags=['planetary-resources'],dependencies=[Depends(private_response)])
from app.api.pi_nearby import router as nearby_router
router.include_router(nearby_router)


def capabilities(user,db):
    require_planetary_view(user,db);rank=role_rank(user,db)
    return dict(personal=rank>=ROLE_RANK['member'],shared=rank>=ROLE_RANK['officer'],refresh=rank>=ROLE_RANK['admin'])


def require_edit(user,db,scope):
    if not capabilities(user,db).get(scope):raise HTTPException(403,'This survey scope is read-only for your role')


@router.get('')
def list_resources(response: Response, q:str=Query('',max_length=200),planet_type:str=Query('',max_length=30),
    region:str=Query('',max_length=255),center:str=Query('',max_length=255),jumps:int=Query(3,ge=0,le=20),
    resource:str=Query('',max_length=40),minimum:float|None=Query(None,ge=0,le=100),coverage:str=Query('all',pattern='^(all|observed|missing)$'),
    sort:str=Query('system',max_length=50),direction:str=Query('asc',pattern='^(asc|desc)$'),metric:str=Query('density',pattern='^(density|measured)$'),
    offset:int=Query(0,ge=0,le=200000),limit:int=Query(50,ge=1,le=100),
    user:User=Depends(get_current_user),db:Session=Depends(get_db)):
    caps=capabilities(user,db);response.headers['Cache-Control']='private, no-store'
    if resource and resource not in RESOURCE_NAMES:raise HTTPException(422,'Unknown P0 resource')
    if minimum is not None and not resource:raise HTTPException(422,'Choose a resource for the minimum-density filter')
    if sort not in ['system','number','planet_type','constellation','region','jumps','radius_km','diameter_km','reported_size_km','poco_tax_percent',*RESOURCE_NAMES]:raise HTTPException(422,'Unknown sort column')
    planets=catalog(db);catalog_count=len(planets);regions=sorted({p['region'] for p in planets if p['region']})
    distances=None
    if center:
        try:distances=nearby_systems(db,center.strip(),jumps)
        except ValueError as exc:raise HTTPException(422,str(exc)) from exc
    q=q.casefold().strip()
    planets=[p for p in planets if (not q or any(q in str(p[k] or '').casefold() for k in ['name','system','planet_type','constellation','region']))
        and (not planet_type or p['planet_type']==planet_type) and (not region or p['region']==region)
        and (distances is None or p['system_id'] in distances)]
    # Scope SQL before resolving any manual observations; hosts do not inherit private surveys.
    observations=visible_surveys(db,user.id);surveys=latest_cells(observations);sizes=latest_sizes(observations);poco_taxes=latest_poco_taxes(observations)
    providers={p.planet_id:p for p in db.scalars(select(PiResourceProvider)).all()};rows=[]
    needs_cells=bool(minimum is not None or coverage!='all' or sort in RESOURCE_NAMES)
    for planet in planets:
        provider=providers.get(planet['planet_id'])
        cells=resolve_cells(planet,provider,surveys) if needs_cells else {}
        observed=any(c['density'] is not None for c in cells.values())
        value=cells.get(resource,{}).get('density') if resource else None
        if minimum is not None and (value is None or value['value']<minimum):continue
        if coverage=='observed' and not observed or coverage=='missing' and observed:continue
        size=resolve_size(planet['planet_id'],sizes);poco_tax=resolve_poco_tax(planet['planet_id'],poco_taxes)
        rows.append({**planet,'cells':cells,'reported_size':size,'reported_size_km':size['value'] if size else None,'jumps':distances.get(planet['system_id']) if distances is not None else None,
            'poco_tax_percent':poco_tax['value'] if poco_tax else None,'poco_tax':poco_tax,
            'provider_fetched_at':provider.fetched_at if provider else None,'provider_stale':bool(provider and provider.fetched_at+TTL<=time.time()),
            'personal_override':bool(sizes.get((planet['planet_id'],'personal')) or (planet['planet_id'],'personal') in poco_taxes) or any((planet['planet_id'],'personal',k) in surveys and surveys[(planet['planet_id'],'personal',k)]['value'] is not None for k in planet['resources']),
            'shared_override':bool(sizes.get((planet['planet_id'],'shared')) or (planet['planet_id'],'shared') in poco_taxes) or any((planet['planet_id'],'shared',k) in surveys and surveys[(planet['planet_id'],'shared',k)]['value'] is not None for k in planet['resources'])})
    def key(row):
        if sort in RESOURCE_NAMES:
            cell=row['cells'].get(sort,{});v=cell.get('density' if metric=='density' else 'measured')
            return v.get('value' if metric=='density' else 'index') if v else None
        return row.get(sort)
    # Keep unknown observations last in both sort directions and break ties deterministically.
    rows.sort(key=lambda p:(p['system'].casefold(),p['number'] or 999,p['planet_id']))
    known=[p for p in rows if key(p) is not None];unknown=[p for p in rows if key(p) is None]
    known.sort(key=lambda p:key(p).casefold() if isinstance(key(p),str) else key(p),reverse=direction=='desc');rows=known+unknown
    page=rows[offset:offset+limit]
    if not needs_cells:
        for planet in page:planet['cells']=resolve_cells(planet,providers.get(planet['planet_id']),surveys)
    resource_types = dict(db.execute(select(EveType.name, EveType.type_id).where(EveType.name.in_(RESOURCE_NAMES.values()))).all())
    return dict(planets=page,total=len(rows),catalog_planets=catalog_count,offset=offset,limit=limit,
        resources=[{'key':k,'name':n,'type_id':resource_types.get(n)} for k,n in RESOURCE_NAMES.items()],regions=regions,provider=provider_status(db),capabilities=caps,
        revisions={s:revision(db,user.id,s) for s in ['personal','shared']},
        note='Surveyed density is not extraction yield. Community survey dates are unknown; fetched time is separate. Measured indices are third-party pooled yield annotations, not percentages.')


@router.post('/refresh')
async def refresh(user:User=Depends(get_current_user),db:Session=Depends(get_db)):
    if not capabilities(user,db)['refresh']:raise HTTPException(403,'Host or Admin access is required to refresh shared community data')
    return await refresh_provider(db)


@router.post('/surveys/preview')
def preview(body:SurveyPreview,user:User=Depends(get_current_user),db:Session=Depends(get_db)):
    require_edit(user,db,body.scope)
    try:return make_preview(db,user.id,body)
    except (ValueError,TypeError) as exc:db.rollback();raise HTTPException(422,str(exc)) from exc


@router.post('/surveys/{preview_id}/apply')
def apply(preview_id:str,user:User=Depends(get_current_user),db:Session=Depends(get_db)):
    require_planetary_view(user,db)
    row=db.scalar(select(PiResourceImport).where(PiResourceImport.id==preview_id,PiResourceImport.owner_user_id==user.id))
    if row is None:raise HTTPException(404,'Survey preview not found')
    require_edit(user,db,row.scope)
    try:return apply_preview(db,row,user.id)
    except ValueError as exc:db.rollback();raise HTTPException(409,str(exc)) from exc


@router.get('/{planet_id}/history')
def history(planet_id:int,user:User=Depends(get_current_user),db:Session=Depends(get_db)):
    require_planetary_view(user,db)
    return {'surveys':[dict(id=r.id,scope=r.scope,densities=r.densities,observed_on=r.observed_on.isoformat(),notes=r.notes,
        created_at=r.created_at.isoformat(),reported_size_km=r.reported_size_km,size_basis=r.size_basis,
        poco_tax_percent=r.poco_tax_percent,poco_tax_basis=r.poco_tax_basis) for r in visible_surveys(db,user.id,[planet_id],limit=50)]}


@router.post('/{planet_id}/clear')
def clear(planet_id:int,body:ClearSurvey,user:User=Depends(get_current_user),db:Session=Depends(get_db)):
    require_edit(user,db,body.scope);planet=next((p for p in catalog(db) if p['planet_id']==planet_id),None)
    if not planet:raise HTTPException(404,'Planet not found in the local SDE')
    try:clear_override(db,user.id,body.scope,planet,body.revision)
    except ValueError as exc:db.rollback();raise HTTPException(409,str(exc)) from exc
    return {'cleared':True,'scope':body.scope}
