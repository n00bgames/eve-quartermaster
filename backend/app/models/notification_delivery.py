"""Owner-scoped delivery preferences, durable outbox and sampled undock timers."""
from datetime import datetime
from sqlalchemy import Boolean, DateTime, ForeignKey, Index, Integer, JSON, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column
from app.models.base import Base


class NotificationPreference(Base):
    __tablename__ = 'notification_preferences'
    __table_args__ = (UniqueConstraint('user_id', 'source', name='uq_notification_preference'),)
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey('users.id', ondelete='CASCADE'), index=True)
    source: Mapped[str] = mapped_column(String(24))
    enabled: Mapped[bool] = mapped_column(Boolean, default=False)
    browser: Mapped[bool] = mapped_column(Boolean, default=False)
    email: Mapped[bool] = mapped_column(Boolean, default=False)
    lead_minutes: Mapped[int] = mapped_column(Integer, default=15)
    calendar_scope: Mapped[str] = mapped_column(String(16), default='attending')
    enabled_since: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class NotificationDelivery(Base):
    __tablename__ = 'notification_deliveries'
    __table_args__ = (UniqueConstraint('user_id', 'source', 'delivery_key', name='uq_notification_delivery'),
                     Index('ix_notification_email_due', 'email_state', 'next_attempt_at'))
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey('users.id', ondelete='CASCADE'), index=True)
    source: Mapped[str] = mapped_column(String(24))
    source_id: Mapped[int] = mapped_column(Integer)
    delivery_key: Mapped[str] = mapped_column(String(160))
    context: Mapped[dict] = mapped_column(JSON, default=dict)
    notice_id: Mapped[int | None] = mapped_column(ForeignKey('audit_events.id', ondelete='SET NULL'), index=True)
    browser: Mapped[bool] = mapped_column(Boolean, default=False)
    email_state: Mapped[str] = mapped_column(String(16), default='disabled')
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    next_attempt_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    lease_token: Mapped[str | None] = mapped_column(String(36))
    lease_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class UndockRule(Base):
    __tablename__ = 'undock_rules'
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey('users.id', ondelete='CASCADE'), index=True)
    name: Mapped[str] = mapped_column(String(100))
    character_id: Mapped[int | None] = mapped_column(ForeignKey('eve_characters.id', ondelete='CASCADE'))
    filter_kind: Mapped[str] = mapped_column(String(8), default='any')
    filter_id: Mapped[int | None] = mapped_column(Integer)
    duration_seconds: Mapped[int] = mapped_column(Integer, default=300)
    enabled: Mapped[bool] = mapped_column(Boolean, default=False)
    browser: Mapped[bool] = mapped_column(Boolean, default=False)
    email: Mapped[bool] = mapped_column(Boolean, default=False)


class UndockTracker(Base):
    __tablename__ = 'undock_trackers'
    __table_args__ = (UniqueConstraint('user_id', 'character_id', name='uq_undock_tracker'),
                     Index('ix_undock_due', 'enabled', 'next_poll_at', 'lease_until'))
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey('users.id', ondelete='CASCADE'), index=True)
    character_id: Mapped[int] = mapped_column(ForeignKey('eve_characters.id', ondelete='CASCADE'))
    enabled: Mapped[bool] = mapped_column(Boolean, default=False)
    state: Mapped[str] = mapped_column(String(24), default='paused')
    ship_type_id: Mapped[int | None] = mapped_column(Integer)
    episode: Mapped[str | None] = mapped_column(String(36))
    undocked_since: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_seen_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    checked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    next_poll_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    failures: Mapped[int] = mapped_column(Integer, default=0)
    lease_token: Mapped[str | None] = mapped_column(String(36))
    lease_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
