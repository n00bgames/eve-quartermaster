"""Optional private travel events and summary for Commander recordings."""
import sqlalchemy as sa
from alembic import op

revision = "0122_commander_hauling"
down_revision = "0121_combat_history"
branch_labels = depends_on = None


def upgrade():
    op.add_column("commander_recordings", sa.Column("haul_summary", sa.JSON, nullable=True))
    op.add_column("commander_recordings", sa.Column("hauling", sa.JSON, nullable=True))


def downgrade():
    op.drop_column("commander_recordings", "hauling")
    op.drop_column("commander_recordings", "haul_summary")
