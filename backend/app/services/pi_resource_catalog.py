"""Canonical public planet identity. Physical planetary density is never PI richness."""
from collections import deque
import re
from sqlalchemy import func, select
from app.models import EveConstellation, EveRegion, EveStargate, EveSystem
from app.models.system_objects import EveSystemObject
from app.services.pi_catalog import PLANET_TYPES, RESOURCE_PLANETS

RESOURCE_NAMES = {
    "aqueous_liquids":"Aqueous Liquids", "autotrophs":"Autotrophs", "base_metals":"Base Metals",
    "carbon_compounds":"Carbon Compounds", "complex_organisms":"Complex Organisms", "felsic_magma":"Felsic Magma",
    "heavy_metals":"Heavy Metals", "ionic_solutions":"Ionic Solutions", "micro_organisms":"Microorganisms",
    "noble_gas":"Noble Gas", "noble_metals":"Noble Metals", "non_cs_crystals":"Non-CS Crystals",
    "planktic_colonies":"Planktic Colonies", "reactive_gas":"Reactive Gas", "suspended_plasma":"Suspended Plasma",
}


def normalized(value):
    return re.sub(r"[^a-z0-9]", "", str(value).casefold())


def planet_number(value):
    text=str(value).strip().upper()
    if text.isdigit():return int(text) if 1<=int(text)<=100 else None
    if not re.fullmatch(r"[IVXLCDM]+",text):return None
    values={"I":1,"V":5,"X":10,"L":50,"C":100,"D":500,"M":1000};total=last=0
    for c in reversed(text):
        n=values[c];total+=-n if n<last else n;last=max(last,n)
    return total if 1<=total<=100 else None


def catalog(db):
    # Scalar rows avoid constructing tens of thousands of ORM objects on every browse.
    rows=db.execute(select(EveSystemObject.object_id, EveSystemObject.name, EveSystemObject.type_id,
        EveSystemObject.radius, EveSystem.system_id, EveSystem.name.label('system'),
        EveSystem.security_status, EveConstellation.name.label('constellation'),
        EveRegion.region_id, EveRegion.name.label('region'))
        .join(EveSystem,EveSystem.system_id==EveSystemObject.system_id)
        .outerjoin(EveConstellation,EveConstellation.constellation_id==EveSystem.constellation_id)
        .outerjoin(EveRegion,EveRegion.region_id==EveConstellation.region_id)
        .where(EveSystemObject.kind=="planet",EveSystemObject.type_id.in_(PLANET_TYPES))).all()
    result=[]
    for p in rows:
        suffix=p.name[len(p.system):].strip() if p.name.casefold().startswith(p.system.casefold()+" ") else ""
        kind=PLANET_TYPES[p.type_id]
        result.append(dict(planet_id=p.object_id,name=p.name,number=planet_number(suffix),planet_type=kind,type_id=p.type_id,
            system_id=p.system_id,system=p.system,security=p.security_status,constellation=p.constellation,
            region_id=p.region_id,region=p.region,
            diameter_km=p.radius*2/1000 if p.radius and p.radius>0 else None,
            radius_km=p.radius/1000 if p.radius and p.radius>0 else None,
            resources=[key for key,name in RESOURCE_NAMES.items() if kind in RESOURCE_PLANETS[name]]))
    return result


def identity_index(planets):
    by_id={p['planet_id']:p for p in planets};by_name={}
    for p in planets:
        if p['number'] is not None:
            key=(p['system'].casefold(),p['number'])
            by_name[key]=None if key in by_name else p
    return by_id,by_name


def nearby_systems(db, center, max_jumps):
    systems=db.scalars(select(EveSystem).where(func.lower(EveSystem.name)==center.casefold())).all()
    if len(systems)!=1:raise ValueError("Choose an exact, unambiguous nearby-system name from the SDE")
    start=systems[0].system_id;distance={start:0};graph={}
    if not max_jumps:return distance
    edges=db.execute(select(EveStargate.system_id,EveStargate.destination_system_id)).all()
    if not edges:raise ValueError("Stargate data is missing; import the SDE before using nearby search")
    for a,b in edges:
        if b is not None:graph.setdefault(a,set()).add(b)
    queue=deque([start])
    while queue:
        node=queue.popleft()
        if distance[node]>=max_jumps:continue
        for target in graph.get(node,()):
            if target not in distance:distance[target]=distance[node]+1;queue.append(target)
    return distance
