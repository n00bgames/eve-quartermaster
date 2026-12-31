"""Confirmed purchase lines and optional proof for a ship estimate."""
import sqlalchemy as sa
from alembic import op

revision = "0136_ship_purchases"
down_revision = "0134_ship_invoices"
branch_labels = depends_on = None


def upgrade():
    op.create_table("ship_purchases",
        sa.Column("id", sa.String(32), primary_key=True),
        sa.Column("job_id", sa.Integer, sa.ForeignKey("manufacturing_jobs.id", ondelete="CASCADE"), nullable=False),
        sa.Column("recorded_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("lines", sa.JSON, nullable=False),
        sa.Column("image_hash", sa.String(64)),
        sa.Column("screenshot", sa.LargeBinary))
    op.create_index("ix_ship_purchases_job_id", "ship_purchases", ["job_id"])


def downgrade():
    op.drop_table("ship_purchases")
