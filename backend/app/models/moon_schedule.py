"""Manual moon-drill plans can exist before a structure appears online in ESI."""
from datetime import datetime
from sqlalchemy import BigInteger, DateTime, ForeignKey, Integer, JSON, String
from sqlalchemy.orm import Mapped, mapped_column
from app.models.base import Base


class MoonDrillSchedule(Base):
    __tablename__ = 'moon_drill_schedules'
    id: Mapped[int] = mapped_column(primary_key=True)
    owner_user_id: Mapped[int] = mapped_column(ForeignKey('users.id', ondelete='CASCADE'), index=True)
    structure_name: Mapped[str] = mapped_column(String(100))
    structure_id: Mapped[int | None] = mapped_column(BigInteger)
    moon: Mapped[str] = mapped_column(String(150))
    action: Mapped[str] = mapped_column(String(24))
    scheduled_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    chunk_ready_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    status: Mapped[str] = mapped_column(String(16), default='planned')
    roles: Mapped[list] = mapped_column(JSON, default=list)
    details: Mapped[str] = mapped_column(String(1000), default='')
    version: Mapped[int] = mapped_column(Integer, default=1)
    event_id: Mapped[int] = mapped_column(ForeignKey('events.id', ondelete='CASCADE'), unique=True)
