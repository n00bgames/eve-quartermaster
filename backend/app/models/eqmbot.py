from datetime import datetime
from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, JSON, String, Text
from sqlalchemy.orm import Mapped, mapped_column
from app.models.base import Base


class EQMBotConfig(Base):
    __tablename__ = 'eqmbot_config'
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    enabled: Mapped[bool] = mapped_column(Boolean, default=False)
    application_id: Mapped[str] = mapped_column(String(20), default='')
    public_key: Mapped[str] = mapped_column(String(64), default='')
    bot_token_encrypted: Mapped[str | None] = mapped_column(Text)
    public_api_key_encrypted: Mapped[str | None] = mapped_column(Text)
    public_api_key_id: Mapped[str | None] = mapped_column(ForeignKey('integration_keys.id', ondelete='SET NULL'))
    allow_personal_dms: Mapped[bool] = mapped_column(Boolean, default=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class EQMBotGuild(Base):
    __tablename__ = 'eqmbot_guilds'
    guild_id: Mapped[str] = mapped_column(String(20), primary_key=True)
    label: Mapped[str] = mapped_column(String(80))
    enabled: Mapped[bool] = mapped_column(Boolean, default=False)
    command_rules: Mapped[dict] = mapped_column(JSON, default=dict)
    allow_public_results: Mapped[bool] = mapped_column(Boolean, default=False)


class EQMBotLink(Base):
    __tablename__ = 'eqmbot_links'
    discord_user_id: Mapped[str] = mapped_column(String(20), primary_key=True)
    owner_user_id: Mapped[int] = mapped_column(ForeignKey('users.id', ondelete='CASCADE'), unique=True)
    api_key_id: Mapped[str | None] = mapped_column(ForeignKey('integration_keys.id', ondelete='SET NULL'))
    api_key_encrypted: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class EQMBotPair(Base):
    __tablename__ = 'eqmbot_pairs'
    code_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    owner_user_id: Mapped[int] = mapped_column(ForeignKey('users.id', ondelete='CASCADE'), index=True)
    owner_auth_version: Mapped[int] = mapped_column(Integer)
    scopes: Mapped[list] = mapped_column(JSON)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    used_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class EQMBotJob(Base):
    __tablename__ = 'eqmbot_jobs'
    id: Mapped[str] = mapped_column(String(20), primary_key=True)
    discord_user_id: Mapped[str] = mapped_column(String(20))
    guild_id: Mapped[str | None] = mapped_column(String(20))
    channel_id: Mapped[str | None] = mapped_column(String(20))
    command: Mapped[str] = mapped_column(String(32))
    options_encrypted: Mapped[str] = mapped_column(Text)
    interaction_token_encrypted: Mapped[str] = mapped_column(Text)
    application_id: Mapped[str] = mapped_column(String(20))
    ephemeral: Mapped[bool] = mapped_column(Boolean, default=True)
    status: Mapped[str] = mapped_column(String(16), default='queued', index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    lease: Mapped[str | None] = mapped_column(String(32))
    lease_until: Mapped[float] = mapped_column(Float, default=0)
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    error: Mapped[str | None] = mapped_column(String(500))


class EQMBotWatch(Base):
    __tablename__ = 'eqmbot_watches'
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    guild_id: Mapped[str] = mapped_column(ForeignKey('eqmbot_guilds.guild_id', ondelete='CASCADE'), index=True)
    channel_id: Mapped[str] = mapped_column(String(20))
    label: Mapped[str] = mapped_column(String(80))
    kind: Mapped[str] = mapped_column(String(20))
    enabled: Mapped[bool] = mapped_column(Boolean, default=False)
    options: Mapped[dict] = mapped_column(JSON)
    interval_minutes: Mapped[int] = mapped_column(Integer, default=60)
    next_check_at: Mapped[float] = mapped_column(Float, default=0)
    lease: Mapped[str | None] = mapped_column(String(32))
    lease_until: Mapped[float] = mapped_column(Float, default=0)
    last_checked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_status: Mapped[str | None] = mapped_column(String(500))
    cursor: Mapped[dict] = mapped_column(JSON, default=dict)


class EQMBotDelivery(Base):
    __tablename__ = 'eqmbot_deliveries'
    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    watch_id: Mapped[int] = mapped_column(ForeignKey('eqmbot_watches.id', ondelete='CASCADE'), index=True)
    state: Mapped[str] = mapped_column(String(16), default='pending')
    message_id: Mapped[str | None] = mapped_column(String(20))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    error: Mapped[str | None] = mapped_column(String(500))
