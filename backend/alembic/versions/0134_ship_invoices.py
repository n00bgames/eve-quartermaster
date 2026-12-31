"""Private ship invoice settings and a separately published customer copy."""
import sqlalchemy as sa
from alembic import op

revision = "0134_ship_invoices"
down_revision = "0132_ship_components"
branch_labels = depends_on = None


def upgrade():
    op.add_column("manufacturing_jobs", sa.Column("invoice_draft", sa.JSON))
    op.add_column("manufacturing_jobs", sa.Column("customer_invoice", sa.JSON))
    op.add_column("manufacturing_jobs", sa.Column("hull_progress", sa.JSON))
    op.add_column("manufacturing_job_items", sa.Column("hull_number", sa.Integer))


def downgrade():
    op.drop_column("manufacturing_job_items", "hull_number")
    op.drop_column("manufacturing_jobs", "hull_progress")
    op.drop_column("manufacturing_jobs", "customer_invoice")
    op.drop_column("manufacturing_jobs", "invoice_draft")
