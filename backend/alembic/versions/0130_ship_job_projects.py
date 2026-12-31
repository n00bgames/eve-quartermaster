"""Optional ESI job selections for each tracked build."""
import sqlalchemy as sa
from alembic import op

revision = "0130_ship_job_projects"
down_revision = "0128_ship_jobs"
branch_labels = depends_on = None


def upgrade():
    op.add_column("manufacturing_jobs", sa.Column("shared_project_ids", sa.JSON))


def downgrade():
    op.drop_column("manufacturing_jobs", "shared_project_ids")
