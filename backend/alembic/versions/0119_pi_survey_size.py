"""Preserve reported planet sizes independently of SDE geometry."""
from alembic import op
import sqlalchemy as sa

revision = "0119_pi_survey_size"
down_revision = "0118_eqmbot"
branch_labels = depends_on = None


def upgrade():
    op.add_column("pi_resource_surveys", sa.Column("reported_size_km", sa.Float(), nullable=True))
    op.add_column("pi_resource_surveys", sa.Column("size_basis", sa.String(12), nullable=True))


def downgrade():
    op.drop_column("pi_resource_surveys", "size_basis")
    op.drop_column("pi_resource_surveys", "reported_size_km")
