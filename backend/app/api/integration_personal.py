"""Explicit owner-bound cached-data adapters; no staff/corporation visibility bypass."""
from collections import defaultdict
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Query, Response
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload
from app.api.integration_keys import private
from app.api.integrations import scoped
from app.api import planetary_industry as pi, pi_resources
from app.api.esi import serialize_character_skill_record, serialize_skill_queue_entry, SKILL_SYNC_SCOPES
from app.db.session import get_db
from app.models import EveCharacter, EsiToken, CharacterSkill, CharacterSkillQueueEntry, EveType, EveGroup, EveCategory
from app.services import integration_keys as keys

router = APIRouter(prefix='/integrations/v1', tags=['owner-bound integration API v1'], dependencies=[Depends(private)])


def owned_characters(db, owner_id, dataset):
    required = set(SKILL_SYNC_SCOPES) if dataset == 'skills' else {pi.PLANET_SCOPE}
    rows = db.execute(select(EveCharacter, EsiToken).join(EsiToken, EsiToken.character_id == EveCharacter.id).where(
        EveCharacter.owner_user_id == owner_id, EsiToken.user_id == owner_id, EsiToken.revoked_at.is_(None), EveCharacter.sync_opt_out.is_(False)))
    result = {}
    for character, token in rows:
        if required <= set(token.scopes.split()):result[character.id] = character
    return list(sorted(result.values(), key=lambda c: (c.name.casefold(), c.id)))


def own_character(db, owner_id, dataset, character_id):
    row = next((c for c in owned_characters(db, owner_id, dataset) if c.id == character_id), None)
    if row is None:raise HTTPException(404, 'Owned, consented character not available for this dataset')
    return row


@router.get('/personal/characters')
def characters(dataset: Literal['pi','skills'] = 'skills', principal=Depends(scoped(None)), db: Session = Depends(get_db)):
    keys.checked(db, principal, 'pi:read' if dataset == 'pi' else 'skills:read')
    return {'private': True, 'characters': [dict(id=c.id, eve_id=c.character_id, name=c.name) for c in owned_characters(db, principal.owner_id, dataset)],
        'notice': 'Only owned characters with active dataset consent and collection enabled are included.'}


@router.get('/personal/pi')
def colonies(character_id: int | None = Query(None, gt=0), principal=Depends(scoped('pi:read')), db: Session = Depends(get_db)):
    _, user = keys.checked(db, principal, 'pi:read')
    rows = [own_character(db, user.id, 'pi', character_id)] if character_id else owned_characters(db, user.id, 'pi')
    scopes = [{'id': 'mine', 'name': 'My characters', 'character_ids': [r.id for r in rows]}]
    result = pi.build_planetary_payload(user, db, rows, scopes, False)
    keys.checked(db, principal, 'pi:read')
    for row in rows:own_character(db,user.id,'pi',row.id)
    return {'private': True, 'as_of': result['as_of'], 'characters': result['characters'], 'colonies': result['colonies'], 'summary': result['summary'],
        'notice': 'Cached ESI checkpoints with normal EQM projections; no live ESI refresh or corporate colonies are included.'}


@router.get('/personal/skills/{character_id}')
def skills(character_id: int, principal=Depends(scoped('skills:read')), db: Session = Depends(get_db)):
    own_character(db, principal.owner_id, 'skills', character_id)
    skill_rows = db.scalars(select(CharacterSkill).where(CharacterSkill.character_id == character_id)
        .options(selectinload(CharacterSkill.skill_type).selectinload(EveType.group).selectinload(EveGroup.category))).all()
    queue_rows = db.scalars(select(CharacterSkillQueueEntry).where(CharacterSkillQueueEntry.character_id == character_id)
        .options(selectinload(CharacterSkillQueueEntry.skill_type)).order_by(CharacterSkillQueueEntry.queue_position)).all()
    categories = defaultdict(int)
    values = [serialize_character_skill_record(row) for row in skill_rows]
    for row in values:categories[row['skill_category_name']] += row['skillpoints_in_skill']
    character = own_character(db, principal.owner_id, 'skills', character_id)
    keys.checked(db, principal, 'skills:read')
    return {'private': True, 'character': {'id': character.id, 'eve_id': character.character_id, 'name': character.name},
        'total_skill_points': character.total_skill_points, 'unallocated_skill_points': character.unallocated_skill_points,
        'skills_synced_at': character.skills_synced_at, 'queue_synced_at': character.skill_queue_synced_at,
        'categories': [dict(name=k, skill_points=v) for k,v in sorted(categories.items())], 'skills': values,
        'queue': [serialize_skill_queue_entry(r) for r in queue_rows], 'notice': 'Cached owner-only skill data; no training or injection history is inferred.'}


@router.get('/personal/pi/resources')
def resources(q: str = Query('', max_length=200), center: str = Query('', max_length=255), jumps: int = Query(3, ge=0, le=20),
    resource: str = Query('', max_length=40), metric: Literal['density','measured'] = 'density',
    limit: int = Query(10, ge=1, le=50), principal=Depends(scoped('pi:resources')), db: Session = Depends(get_db)):
    _, user = keys.checked(db, principal, 'pi:resources')
    result = pi_resources.list_resources(Response(), q=q, planet_type='', region='', center=center, jumps=jumps,
        resource=resource, minimum=None, coverage='all', sort=resource or 'system', direction='desc' if resource else 'asc',
        metric=metric, offset=0, limit=limit, user=user, db=db)
    result.pop('capabilities', None);result.pop('revisions', None)
    result['private'] = True
    result['filters'] = dict(q=q,center=center,jumps=jumps,resource=resource,metric=metric)
    keys.checked(db, principal, 'pi:resources')
    return result


@router.get('/sde/lookup')
def sde(q: str = Query(min_length=1, max_length=120), kind: Literal['item','skill','blueprint','system'] = 'item',
    principal=Depends(scoped('sde:read')), db: Session = Depends(get_db)):
    if kind == 'system':
        from app.services.navigation import search_systems
        result = search_systems(db, q, 20)
    else:
        statement = select(EveType).outerjoin(EveGroup, EveGroup.group_id == EveType.group_id).outerjoin(EveCategory, EveCategory.category_id == EveGroup.category_id).where(EveType.name.ilike('%'+q+'%')).options(selectinload(EveType.group).selectinload(EveGroup.category))
        if kind in ['skill', 'blueprint']:statement = statement.where(EveCategory.name == ('Skill' if kind == 'skill' else 'Blueprint'))
        rows = db.scalars(statement.order_by(EveType.name).limit(20)).all()
        result = [dict(type_id=r.type_id, name=r.name, group=r.group.name if r.group else None,
            category=r.group.category.name if r.group and r.group.category else None, volume=r.volume, mass=r.mass) for r in rows]
    return {'schema_version': 'eqm.integration-sde.v1', 'rows': result, 'kind': kind, 'limit': 20}
