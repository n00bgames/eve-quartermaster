"""Expiring private previews and explicitly finalized EVE calendar copies."""
from datetime import datetime
from sqlalchemy import BigInteger, Boolean, DateTime, ForeignKey, JSON, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column
from app.models.base import Base


class CalendarImportPreview(Base):
    __tablename__ = 'calendar_import_previews'
    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey('users.id', ondelete='CASCADE'), index=True)
    character_id: Mapped[int] = mapped_column(ForeignKey('eve_characters.id', ondelete='CASCADE'))
    events: Mapped[list] = mapped_column(JSON, default=list)
    fetched_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)


class ImportedCalendarEvent(Base):
    __tablename__ = 'imported_calendar_events'
    __table_args__ = (UniqueConstraint('user_id', 'eve_event_id', name='uq_imported_eve_calendar_event'),)
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey('users.id', ondelete='CASCADE'), index=True)
    character_id: Mapped[int | None] = mapped_column(ForeignKey('eve_characters.id', ondelete='SET NULL'))
    eve_event_id: Mapped[int] = mapped_column(BigInteger)
    event_id: Mapped[int] = mapped_column(ForeignKey('events.id', ondelete='CASCADE'), unique=True)
    shared: Mapped[bool] = mapped_column(Boolean, default=False)
    source_metadata: Mapped[dict] = mapped_column(JSON, default=dict)
    imported_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
