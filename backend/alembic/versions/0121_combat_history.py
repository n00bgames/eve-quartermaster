"""Account-private Commander recording history."""
import sqlalchemy as sa
from alembic import op

revision = "0121_combat_history"
down_revision = "0120_pi_poco_tax"
branch_labels = depends_on = None


def upgrade():
    op.create_table("commander_recordings",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("user_id", sa.Integer, sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("character_id", sa.Integer, sa.ForeignKey("eve_characters.id", ondelete="CASCADE"), nullable=False),
        sa.Column("eve_id", sa.Integer, nullable=False),
        sa.Column("fingerprint", sa.String(64), nullable=False),
        *(sa.Column(key, sa.DateTime(timezone=True), nullable=False) for key in ("log_start","first_at","last_at")),
        sa.Column("source", sa.String(12), nullable=False),
        sa.Column("partial", sa.Boolean, nullable=False),
        sa.Column("operation", sa.String(80), nullable=False),
        sa.Column("activity", sa.String(40), nullable=False),
        sa.Column("dealt", sa.BigInteger, nullable=False),
        sa.Column("taken", sa.BigInteger, nullable=False),
        *(sa.Column(key, sa.Integer, nullable=False) for key in ("hits_out","hits_in","largest_out","largest_in","other")),
        sa.Column("events", sa.JSON, nullable=False),
        sa.UniqueConstraint("user_id","character_id","fingerprint",name="uq_combat_recording"))
    op.create_index("ix_combat_owner_start","commander_recordings",["user_id","first_at"])
    op.create_index("ix_combat_log","commander_recordings",["user_id","character_id","log_start"])


def downgrade():
    op.drop_table("commander_recordings")
