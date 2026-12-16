"""Store scoped, editable POCO tax observations for PI planets."""
from alembic import op
import sqlalchemy as sa

revision = "0120_pi_poco_tax"
down_revision = "0119_pi_survey_size"
branch_labels = depends_on = None


def upgrade():
    op.add_column("pi_resource_surveys", sa.Column("poco_tax_percent", sa.Float(), nullable=True))
    op.add_column("pi_resource_surveys", sa.Column("poco_tax_basis", sa.String(12), nullable=True))


def downgrade():
    op.drop_column("pi_resource_surveys", "poco_tax_basis")
    op.drop_column("pi_resource_surveys", "poco_tax_percent")
