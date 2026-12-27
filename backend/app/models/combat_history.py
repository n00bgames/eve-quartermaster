"""Pilot-owned combat recordings. No raw Gamelog text or target identities."""
from datetime import datetime
from sqlalchemy import JSON, BigInteger, DateTime, ForeignKey, Index, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column
from app.models.base import Base


class CombatRecording(Base):
    __tablename__ = "commander_recordings"
    __table_args__ = (
        UniqueConstraint("user_id", "character_id", "fingerprint", name="uq_combat_recording"),
        Index("ix_combat_owner_start", "user_id", "first_at"),
        Index("ix_combat_log", "user_id", "character_id", "log_start"),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    character_id: Mapped[int] = mapped_column(ForeignKey("eve_characters.id", ondelete="CASCADE"))
    eve_id: Mapped[int]
    fingerprint: Mapped[str] = mapped_column(String(64))
    log_start: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    first_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    last_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    source: Mapped[str] = mapped_column(String(12))
    partial: Mapped[bool]
    operation: Mapped[str] = mapped_column(String(80), default="")
    activity: Mapped[str] = mapped_column(String(40), default="")
    dealt: Mapped[int] = mapped_column(BigInteger)
    taken: Mapped[int] = mapped_column(BigInteger)
    hits_out: Mapped[int]
    hits_in: Mapped[int]
    largest_out: Mapped[int]
    largest_in: Mapped[int]
    other: Mapped[int]
    events: Mapped[list] = mapped_column(JSON, deferred=True)
    haul_summary: Mapped[dict | None] = mapped_column(JSON(none_as_null=True))
    hauling: Mapped[list | None] = mapped_column(JSON(none_as_null=True), deferred=True)
