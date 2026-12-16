"""Survey parsing, reviewed imports, append-only override history and precedence."""
import csv
import io
import math
import time
import uuid
from datetime import date, datetime, timezone
from sqlalchemy import and_, delete, func, or_, select
from app.models import User
from app.models.pi_resources import PiResourceImport, PiResourceSurvey, PiResourceState
from app.services.pi_resource_catalog import RESOURCE_NAMES, catalog, identity_index, normalized, planet_number
from app.services.pi_resource_provider import state_row


def scope_filter(user_id,scope):
    return and_(PiResourceSurvey.scope==scope,PiResourceSurvey.owner_user_id==user_id) if scope=='personal' else PiResourceSurvey.scope=='shared'


def revision(db,user_id,scope):
    return db.scalar(select(func.max(PiResourceSurvey.id)).where(scope_filter(user_id,scope))) or 0


def visible_surveys(db,user_id,planet_ids=None,limit=None):
    q=select(PiResourceSurvey).where(or_(PiResourceSurvey.scope=='shared',and_(PiResourceSurvey.scope=='personal',PiResourceSurvey.owner_user_id==user_id)))
    if planet_ids is not None:
        if not planet_ids:return []
        q=q.where(PiResourceSurvey.planet_id.in_(planet_ids))
    q=q.order_by(PiResourceSurvey.id.desc())
    if limit is not None:q=q.limit(limit)
    return db.scalars(q).all()


def latest_cells(rows):
    cells={}
    for row in rows:
        for resource,value in row.densities.items():
            cells.setdefault((row.planet_id,row.scope,resource),dict(value=value,observed_on=row.observed_on.isoformat(),source=row.scope,notes=row.notes))
    return cells


def latest_sizes(rows):
    cells = {}
    for row in rows:
        if row.reported_size_km is not None or row.size_basis == 'inherit':
            cells.setdefault((row.planet_id, row.scope), None if row.size_basis == 'inherit' else dict(
                value=row.reported_size_km, basis=row.size_basis or 'unspecified', source=row.scope,
                observed_on=row.observed_on.isoformat(), notes=row.notes))
    return cells


def latest_poco_taxes(rows):
    cells = {}
    for row in rows:
        if row.poco_tax_percent is not None or row.poco_tax_basis == 'inherit':
            cells.setdefault((row.planet_id, row.scope), None if row.poco_tax_basis == 'inherit' else dict(
                value=row.poco_tax_percent, source=row.scope, observed_on=row.observed_on.isoformat(), notes=row.notes))
    return cells


def resolve_size(planet_id, sizes):
    return sizes.get((planet_id, 'personal')) or sizes.get((planet_id, 'shared'))


def resolve_poco_tax(planet_id, taxes):
    return taxes.get((planet_id, 'personal')) or taxes.get((planet_id, 'shared'))


def resolve_cells(planet,provider,surveys):
    result={}
    for key in planet['resources']:
        chosen=None
        for scope in ['personal','shared']:
            cell=surveys.get((planet['planet_id'],scope,key))
            if cell and cell['value'] is not None:chosen=cell;break
        density=chosen or (dict(value=provider.densities[key],observed_on=None,source='community',notes='') if provider and key in provider.densities else None)
        result[key]=dict(density=density,measured=provider.measured.get(key) if provider else None)
    return result


def parse_surveys(text,planets,observed_on,notes):
    if observed_on>datetime.now(timezone.utc).date():raise ValueError("The survey date cannot be in the future")
    by_id,by_name=identity_index(planets);lines=text.lstrip('\ufeff').splitlines()
    if not lines:raise ValueError("Paste a header row and at least one survey")
    delimiter='\t' if '\t' in lines[0] else ','
    reader=csv.reader(io.StringIO(text.lstrip('\ufeff')),delimiter=delimiter)
    headers=[normalized(v) for v in next(reader)]
    if len(set(headers))!=len(headers) or not all(headers):raise ValueError("Column headings must be nonempty and unique")
    aliases={normalized(v):k for k,v in RESOURCE_NAMES.items()}|{normalized(k):k for k in RESOURCE_NAMES}
    aliases.update(aqueousliq='aqueous_liquids',carboncomp='carbon_compounds',complexorg='complex_organisms',ionicsol='ionic_solutions')
    long_mode='resource' in headers
    if long_mode and not ({'density','value'} & set(headers)):raise ValueError("Long-form surveys need a Density column")
    size_headers = ['reportedsizekm', 'sizekm', 'radiuskm', 'diameterkm']
    size_columns = [h for h in headers if h in size_headers]
    tax_headers = ['pocotaxpercent', 'pocotax', 'customsofficetaxpercent', 'customsofficetax']
    tax_columns = [h for h in headers if h in tax_headers]
    if len(tax_columns)>1:raise ValueError("Use only one POCO tax column")
    if len(size_columns)>1:raise ValueError("Use only one size column: Reported Size km, Radius km or Diameter km")
    if not long_mode and not any(h in aliases for h in headers) and not size_columns and not tax_columns:raise ValueError("Add P0 resource columns, or Resource and Density columns")
    if 'planetid' not in headers and not ('system' in headers and ('planet' in headers or 'planetnum' in headers)):
        raise ValueError("Identify planets with Planet ID, or System and Planet columns")
    result=[];seen=set()
    for line,values in enumerate(reader,start=2):
        if not any(v.strip() for v in values):continue
        if len(result)>=1000:raise ValueError("Import at most 1,000 survey rows at a time")
        if len(values)!=len(headers):raise ValueError(f"Row {line}: column count does not match the header")
        row=dict(zip(headers,[v.strip() for v in values]));p=None
        if row.get('planetid'):
            try:p=by_id.get(int(row['planetid']))
            except ValueError:pass
        else:p=by_name.get((row.get('system','').casefold(),planet_number(row.get('planet',row.get('planetnum','')))))
        if not p:raise ValueError(f"Row {line}: planet is missing or ambiguous in the local SDE")
        if row.get('system') and row['system'].casefold()!=p['system'].casefold():raise ValueError(f"Row {line}: planet ID and system disagree")
        supplied_number=row.get('planet',row.get('planetnum',''))
        if supplied_number and planet_number(supplied_number)!=p['number']:raise ValueError(f"Row {line}: planet ID and number disagree")
        if row.get('planettype') and row['planettype'].casefold()!=p['planet_type'].casefold():raise ValueError(f"Row {line}: planet type disagrees with the SDE")
        pairs=[(aliases.get(normalized(row.get('resource',''))),row.get('density',row.get('value','')))] if long_mode else [(aliases[h],row[h]) for h in headers if h in aliases]
        densities={}
        for key,raw in pairs:
            if key is None:raise ValueError(f"Row {line}: unrecognized P0 resource")
            if raw in ['', '-', '—']:continue
            try:value=float(raw.rstrip('%').strip())
            except ValueError:raise ValueError(f"Row {line}: resource density must be numeric") from None
            if not math.isfinite(value) or not 0<=value<=100:raise ValueError(f"Row {line}: density must be between 0 and 100")
            if key not in p['resources']:
                if not long_mode and value==0:continue
                raise ValueError(f"Row {line}: resource is unavailable on this planet type")
            pair=(p['planet_id'],key)
            if pair in seen:raise ValueError(f"Row {line}: duplicate planet/resource; supply one current observation")
            seen.add(pair);densities[key]=value
        size = None; basis = None
        if size_columns and row[size_columns[0]] not in ['', '-', '—']:
            raw_size = row[size_columns[0]].replace(',', '')
            try:size = float(raw_size)
            except ValueError:raise ValueError(f"Row {line}: size must be numeric kilometres") from None
            if not math.isfinite(size) or not 0<size<=10_000_000:raise ValueError(f"Row {line}: size must be above 0 and at most 10,000,000 km")
            basis = {'radiuskm':'radius','diameterkm':'diameter'}.get(size_columns[0], 'unspecified')
            supplied_basis = row.get('sizebasis', '').casefold()
            if supplied_basis:
                if supplied_basis not in ['unspecified','radius','diameter']:raise ValueError(f"Row {line}: Size Basis must be unspecified, radius or diameter")
                if basis!='unspecified' and basis!=supplied_basis:raise ValueError(f"Row {line}: size column and Size Basis disagree")
                basis=supplied_basis
            pair=(p['planet_id'],'size')
            if pair in seen:raise ValueError(f"Row {line}: duplicate planet size")
            seen.add(pair)
        poco_tax = None; poco_tax_basis = None
        if tax_columns and row[tax_columns[0]] not in ['', '-', '—']:
            raw_tax = row[tax_columns[0]].replace('%', '').strip()
            if raw_tax.casefold() in ['inherit', 'clear']:
                poco_tax_basis = 'inherit'
            else:
                try:poco_tax = float(raw_tax)
                except ValueError:raise ValueError(f"Row {line}: POCO tax must be numeric") from None
                if not math.isfinite(poco_tax) or not 0<=poco_tax<=100:raise ValueError(f"Row {line}: POCO tax must be between 0 and 100")
            pair=(p['planet_id'],'poco_tax')
            if pair in seen:raise ValueError(f"Row {line}: duplicate POCO tax value")
            seen.add(pair)
        if not densities and size is None and poco_tax is None and poco_tax_basis is None:raise ValueError(f"Row {line}: no supported resource observations, size or POCO tax were entered")
        try:observed=date.fromisoformat(row.get('observedon',row.get('date','')) or observed_on.isoformat())
        except ValueError:raise ValueError(f"Row {line}: use an ISO survey date (YYYY-MM-DD)") from None
        if observed>datetime.now(timezone.utc).date():raise ValueError(f"Row {line}: survey date cannot be in the future")
        note=row.get('notes') or notes
        if len(note)>500:raise ValueError(f"Row {line}: notes exceed 500 characters")
        result.append(dict(planet_id=p['planet_id'],name=p['name'],planet_type=p['planet_type'],densities=densities,observed_on=observed.isoformat(),notes=note,
            reported_size_km=size,size_basis=basis,poco_tax_percent=poco_tax,poco_tax_basis=poco_tax_basis))
    if not result:raise ValueError("No survey rows were found")
    return result


def make_preview(db,user_id,body):
    planets=catalog(db);rows=parse_surveys(body.text,planets,body.observed_on,body.notes)
    db.execute(delete(PiResourceImport).where(PiResourceImport.owner_user_id==user_id,PiResourceImport.expires_at<time.time()))
    if db.scalar(select(func.count()).select_from(PiResourceImport).where(PiResourceImport.owner_user_id==user_id,PiResourceImport.applied_at.is_(None)))>=20:
        raise ValueError("Too many pending previews; wait for an old preview to expire")
    row=PiResourceImport(id=str(uuid.uuid4()),owner_user_id=user_id,scope=body.scope,rows=rows,revision=revision(db,user_id,body.scope),expires_at=time.time()+900)
    db.add(row);db.commit()
    return dict(id=row.id,scope=row.scope,revision=row.revision,expires_at=row.expires_at,rows=rows,
        observations=sum(len(r['densities']) for r in rows),sizes=sum(r.get('reported_size_km') is not None for r in rows),poco_taxes=sum(r.get('poco_tax_percent') is not None or r.get('poco_tax_basis')=='inherit' for r in rows))


def lock_scope(db,user_id,scope):
    if scope=='shared':
        state_row(db,'shared-surveys')
        db.execute(select(PiResourceState.key).where(PiResourceState.key=='shared-surveys').with_for_update()).first()
    else:db.execute(select(User.id).where(User.id==user_id).with_for_update()).first()


def apply_preview(db,preview,user_id):
    lock_scope(db,user_id,preview.scope)
    # A single user/scope lock serializes competing applications of one preview too.
    db.refresh(preview)
    if preview.applied_at is not None:raise ValueError("This preview was already applied")
    if preview.expires_at<time.time():raise ValueError("This preview expired; validate it again")
    if revision(db,user_id,preview.scope)!=preview.revision:raise ValueError("Surveys changed since this preview; validate again before applying")
    by_id,_=identity_index(catalog(db))
    for row in preview.rows:
        planet=by_id.get(row['planet_id'])
        if not planet or planet['planet_type']!=row['planet_type'] or set(row['densities'])-set(planet['resources']):
            raise ValueError("The SDE changed since preview; validate again")
        db.add(PiResourceSurvey(owner_user_id=user_id,scope=preview.scope,planet_id=row['planet_id'],densities=row['densities'],
            observed_on=date.fromisoformat(row['observed_on']),notes=row['notes'],reported_size_km=row.get('reported_size_km'),size_basis=row.get('size_basis'),
            poco_tax_percent=row.get('poco_tax_percent'),poco_tax_basis=row.get('poco_tax_basis')))
    preview.applied_at=time.time();db.commit()
    return dict(applied=len(preview.rows),observations=sum(len(r['densities']) for r in preview.rows),sizes=sum(r.get('reported_size_km') is not None for r in preview.rows),poco_taxes=sum(r.get('poco_tax_percent') is not None or r.get('poco_tax_basis')=='inherit' for r in preview.rows),scope=preview.scope)


def clear_override(db,user_id,scope,planet,expected_revision):
    lock_scope(db,user_id,scope)
    if revision(db,user_id,scope)!=expected_revision:raise ValueError("Surveys changed; reload before clearing an override")
    db.add(PiResourceSurvey(owner_user_id=user_id,scope=scope,planet_id=planet['planet_id'],densities={k:None for k in planet['resources']},
        observed_on=datetime.now(timezone.utc).date(),notes='Override cleared; inherited observations restored.',size_basis='inherit',poco_tax_basis='inherit'))
    db.commit()
