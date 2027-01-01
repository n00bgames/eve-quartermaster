"""Personal dashboard history. Only hashed upload credentials are persisted."""
from sqlalchemy import BigInteger, ForeignKey, JSON, String, Index, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column
from app.models.base import Base


class DashboardSession(Base):
    __tablename__ = "commander_sessions"
    __table_args__ = (Index("ix_commander_owner", "user_id", "started"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    auth_version: Mapped[int]
    credential: Mapped[str | None] = mapped_column(String(64))
    started: Mapped[int] = mapped_column(BigInteger)
    expires: Mapped[int] = mapped_column(BigInteger)
    received: Mapped[int | None] = mapped_column(BigInteger)
    sequence: Mapped[int] = mapped_column(default=0)
    samples: Mapped[int] = mapped_column(default=0)


class DashboardFrame(Base):
    __tablename__ = "commander_frames"
    __table_args__ = (UniqueConstraint("session_id", "sequence", name="uq_dashboard_sequence"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    session_id: Mapped[int] = mapped_column(ForeignKey("commander_sessions.id", ondelete="CASCADE"))
    sequence: Mapped[int]
    received: Mapped[int] = mapped_column(BigInteger)
    payload: Mapped[dict] = mapped_column(JSON)
