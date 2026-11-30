"""Live permission checks for manual moon-drill calendar plans."""
from sqlalchemy import select
from app.models import User
from app.models.moon_schedule import MoonDrillSchedule as Schedule
from app.services.permissions import assigned_roles, can_view_section

def manager(user, db):
    from app.services.events import can_create_event
    return bool(user and not user.deleted_at and can_view_section(user, 'structures', db) and can_create_event(user, db))


def managed_event(event, db):
    return db.scalar(select(Schedule).where(Schedule.event_id == event.id)) if event.id else None


def visible(row, user, db):
    return bool(user and not user.deleted_at and can_view_section(user, 'structures', db)
        and can_view_section(user, 'calendar_events', db) and manager(db.get(User, row.owner_user_id), db)
        and (user.id == row.owner_user_id or set(assigned_roles(user, db)) & set(row.roles)))
