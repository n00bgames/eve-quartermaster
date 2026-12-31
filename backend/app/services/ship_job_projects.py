"""Selected ESI jobs. Never serialize the complete Industry queue to a customer."""
from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.orm import selectinload

from app.models import EveCharacter, ResearchProject
from app.services.research_projects import ACTIVE_RESEARCH_STATUSES, RESEARCH_ACTIVITY_NAMES, visible_research_project_filter


def projects(db, scope, selected, *, picker=False):
    """Use stable ESI job IDs, even when a re-sync replaces a local row."""
    p = ResearchProject
    characters = scope.characters["jobs"]
    installers = select(EveCharacter.character_id).where(EveCharacter.id.in_(characters))
    authorized = (p.character_id.in_(characters) | p.installer_character_id.in_(installers) |
                  ((p.source_type == "corporation") & p.corporation_id.in_(scope.corporations["jobs"])))
    wanted = p.job_id.in_(selected)
    if picker:
        recent = datetime.now(timezone.utc) - timedelta(days=30)
        wanted |= p.status.in_(ACTIVE_RESEARCH_STATUSES) | (p.end_date >= recent) | (p.completed_date >= recent)
    query = (select(p).where(wanted, authorized, visible_research_project_filter(db))
             .options(selectinload(p.product_type), selectinload(p.blueprint_type))
             .order_by(p.status.in_(ACTIVE_RESEARCH_STATUSES).desc(), p.end_date.asc().nullslast(), p.job_id))
    return db.scalars(query).all()


def utc(value):
    return value.replace(tzinfo=value.tzinfo or timezone.utc).isoformat() if value else None


def customer_project(project):
    item = project.product_type or project.blueprint_type
    return {
        "product": item.name if item else "Unknown product",
        "activity": RESEARCH_ACTIVITY_NAMES.get(project.activity_id, "Industry"),
        "runs": project.runs, "status": project.status,
        "end": utc(project.completed_date or project.end_date),
        "synced": utc(project.last_synced_at),
    }
