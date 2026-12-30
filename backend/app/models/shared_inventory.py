from sqlalchemy import JSON, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class InventoryShare(Base):
    """A revocable grant. Stock is read from the current personal asset sync."""
    __tablename__ = "inventory_shares"

    id: Mapped[int] = mapped_column(primary_key=True)
    owner_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    recipient_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    pilot_id: Mapped[int] = mapped_column(ForeignKey("eve_characters.id", ondelete="CASCADE"))
    facility_id: Mapped[int] = mapped_column(ForeignKey("locations.id", ondelete="CASCADE"))
    title: Mapped[str] = mapped_column(String(80))
    cans: Mapped[list[dict]] = mapped_column(JSON)
    hulls: Mapped[bool]
    excluded: Mapped[list[int]] = mapped_column(JSON)
