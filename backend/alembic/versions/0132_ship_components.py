"""Optional completion times for the saved hull inputs on a linked job."""
import sqlalchemy as sa
from alembic import op

revision = "0132_ship_components"
down_revision = "0130_ship_job_projects"
branch_labels = depends_on = None


def upgrade():
    op.add_column("manufacturing_jobs", sa.Column("components_visible", sa.Boolean))
    op.add_column("manufacturing_job_items", sa.Column("completed_at", sa.DateTime(timezone=True)))


def downgrade():
    op.drop_column("manufacturing_job_items", "completed_at")
    op.drop_column("manufacturing_jobs", "components_visible")
