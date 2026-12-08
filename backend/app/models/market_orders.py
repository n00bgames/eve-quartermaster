"""Durable, coalesced read-only ESI market snapshots."""
from sqlalchemy import Float, ForeignKey, JSON, String, Text
from sqlalchemy.orm import Mapped, mapped_column
from app.models.base import Base


class MarketOrderCache(Base):
    __tablename__ = "market_order_cache"
    key: Mapped[str] = mapped_column(String(180), primary_key=True)
    payload: Mapped[dict | None] = mapped_column(JSON)
    fetched_at: Mapped[float] = mapped_column(Float, default=0, nullable=False)
    expires_at: Mapped[float] = mapped_column(Float, default=0, nullable=False)
    retry_at: Mapped[float] = mapped_column(Float, default=0, nullable=False)
    lease_until: Mapped[float] = mapped_column(Float, default=0, nullable=False)
    lease: Mapped[str | None] = mapped_column(String(40))
    error: Mapped[str | None] = mapped_column(Text)


class MarketOrderRun(Base):
    __tablename__ = "market_order_runs"
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    lease: Mapped[str | None] = mapped_column(String(40))
    lease_until: Mapped[float] = mapped_column(Float, default=0, nullable=False)
    started_at: Mapped[float] = mapped_column(Float, default=0, nullable=False)
    completed_at: Mapped[float] = mapped_column(Float, default=0, nullable=False)
    message: Mapped[str | None] = mapped_column(Text)
