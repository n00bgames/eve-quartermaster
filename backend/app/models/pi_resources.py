"""Public provider observations and explicitly scoped, append-only local surveys."""
from datetime import date, datetime, timezone
from sqlalchemy import BigInteger, Date, DateTime, Float, ForeignKey, Index, Integer, JSON, String, Text
from sqlalchemy.orm import Mapped, mapped_column
from app.models.base import Base


class PiResourceProvider(Base):
    __tablename__ = "pi_resource_provider"
    planet_id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    densities: Mapped[dict] = mapped_column(JSON, nullable=False)
    measured: Mapped[dict] = mapped_column(JSON, nullable=False)
    fetched_at: Mapped[float] = mapped_column(Float, nullable=False)


class PiResourceState(Base):
    __tablename__ = "pi_resource_state"
    key: Mapped[str] = mapped_column(String(40), primary_key=True)
    fetched_at: Mapped[float] = mapped_column(Float, default=0, nullable=False)
    expires_at: Mapped[float] = mapped_column(Float, default=0, nullable=False)
    retry_at: Mapped[float] = mapped_column(Float, default=0, nullable=False)
    lease_until: Mapped[float] = mapped_column(Float, default=0, nullable=False)
    lease: Mapped[str | None] = mapped_column(String(40))
    error: Mapped[str | None] = mapped_column(String(500))
    summary: Mapped[dict | None] = mapped_column(JSON)


class PiResourceSurvey(Base):
    __tablename__ = "pi_resource_surveys"
    __table_args__ = (Index("ix_pi_resource_survey_scope_planet", "scope", "owner_user_id", "planet_id", "id"),)
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    owner_user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    scope: Mapped[str] = mapped_column(String(12), nullable=False)
    planet_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    # Sparse values are updates; explicit nulls relinquish an override, never mean zero.
    densities: Mapped[dict] = mapped_column(JSON, nullable=False)
    observed_on: Mapped[date] = mapped_column(Date, nullable=False)
    reported_size_km: Mapped[float | None] = mapped_column(Float)
    # 'unspecified' preserves the source label; 'inherit' relinquishes a size override.
    size_basis: Mapped[str | None] = mapped_column(String(12))
    # Player-entered customs-office (POCO) tax percentage for this planet.
    poco_tax_percent: Mapped[float | None] = mapped_column(Float)
    # 'inherit' relinquishes a scoped POCO-tax override.
    poco_tax_basis: Mapped[str | None] = mapped_column(String(12))
    notes: Mapped[str] = mapped_column(String(500), default="", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)


class PiResourceImport(Base):
    __tablename__ = "pi_resource_imports"
    id: Mapped[str] = mapped_column(String(40), primary_key=True)
    owner_user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    scope: Mapped[str] = mapped_column(String(12), nullable=False)
    rows: Mapped[list] = mapped_column(JSON, nullable=False)
    revision: Mapped[int] = mapped_column(Integer, nullable=False)
    expires_at: Mapped[float] = mapped_column(Float, nullable=False)
    applied_at: Mapped[float | None] = mapped_column(Float)
