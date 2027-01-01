"""Account-owned Commander sessions and time series."""
import sqlalchemy as sa
from alembic import op

revision = "0123_commander_dashboard"
down_revision = "0122_commander_hauling"
branch_labels = depends_on = None


def upgrade():
    op.create_table("commander_sessions",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("user_id", sa.Integer, sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("auth_version", sa.Integer, nullable=False),
        sa.Column("credential", sa.String(64)),
        sa.Column("started", sa.BigInteger, nullable=False),
        sa.Column("expires", sa.BigInteger, nullable=False),
        sa.Column("received", sa.BigInteger),
        sa.Column("sequence", sa.Integer, nullable=False),
        sa.Column("samples", sa.Integer, nullable=False))
    op.create_index("ix_commander_owner", "commander_sessions", ["user_id", "started"])
    op.create_table("commander_frames",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("session_id", sa.Integer, sa.ForeignKey("commander_sessions.id", ondelete="CASCADE"), nullable=False),
        sa.Column("sequence", sa.Integer, nullable=False),
        sa.Column("received", sa.BigInteger, nullable=False),
        sa.Column("payload", sa.JSON, nullable=False),
        sa.UniqueConstraint("session_id", "sequence", name="uq_dashboard_sequence"))


def downgrade():
    op.drop_table("commander_frames")
    op.drop_table("commander_sessions")
