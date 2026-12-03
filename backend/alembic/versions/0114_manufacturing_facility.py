"""Record the facility used for a manufacturing ledger job."""
from alembic import op
import sqlalchemy as sa

revision = "0114_manufacturing_facility"
down_revision = "0113_notification_delivery"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("manufacturing_jobs", sa.Column("facility", sa.String(255), nullable=True))


def downgrade():
    op.drop_column("manufacturing_jobs", "facility")
