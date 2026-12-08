"""Cached character market orders and shared regional books."""
from alembic import op
import sqlalchemy as sa

revision = "0115_market_orders"
down_revision = "0114_manufacturing_facility"
branch_labels = depends_on = None


def upgrade():
    op.create_table("market_order_cache",
        sa.Column("key", sa.String(180), primary_key=True), sa.Column("payload", sa.JSON()),
        *[sa.Column(name, sa.Float(), nullable=False, server_default="0") for name in
          ("fetched_at", "expires_at", "retry_at", "lease_until")],
        sa.Column("lease", sa.String(40)), sa.Column("error", sa.Text()))
    op.create_table("market_order_runs",
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("lease", sa.String(40)),
        *[sa.Column(name, sa.Float(), nullable=False, server_default="0") for name in
          ("lease_until", "started_at", "completed_at")], sa.Column("message", sa.Text()))


def downgrade():
    op.drop_table("market_order_runs")
    op.drop_table("market_order_cache")
