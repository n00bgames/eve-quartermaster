"""One private order desk per Industry account."""
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Index, JSON, String
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class ShipDesk(Base):
    __tablename__ = "ship_desks"

    owner_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    token: Mapped[str] = mapped_column(String(64), unique=True)
    paused: Mapped[bool] = mapped_column(default=False)


class ShipOrder(Base):
    __tablename__ = "ship_orders"
    __table_args__ = (Index("ix_ship_orders_queue", "owner_id", "position"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    owner_id: Mapped[int] = mapped_column(ForeignKey("ship_desks.owner_id", ondelete="CASCADE"))
    reference: Mapped[str] = mapped_column(String(20), unique=True)
    created: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    product_id: Mapped[int]
    hull: Mapped[str] = mapped_column(String(255))
    quantity: Mapped[int]
    requester: Mapped[str] = mapped_column(String(80))
    contact: Mapped[str] = mapped_column(String(120))
    notes: Mapped[str] = mapped_column(String(500))
    status: Mapped[str] = mapped_column(String(20))
    position: Mapped[int]
    revision: Mapped[int] = mapped_column(default=1)
    plan: Mapped[dict | None] = mapped_column(JSON)
