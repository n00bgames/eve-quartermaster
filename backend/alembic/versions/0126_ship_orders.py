"""Owner-managed ship request links, queues and planning inputs."""
import sqlalchemy as sa
from alembic import op

revision = "0126_ship_orders"
down_revision = "0124_shared_inventory"
branch_labels = depends_on = None


def upgrade():
    op.create_table("ship_desks",
        sa.Column("owner_id", sa.Integer, sa.ForeignKey("users.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("token", sa.String(64), unique=True, nullable=False),
        sa.Column("paused", sa.Boolean, nullable=False))
    op.create_table("ship_orders",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("owner_id", sa.Integer, sa.ForeignKey("ship_desks.owner_id", ondelete="CASCADE"), nullable=False),
        sa.Column("reference", sa.String(20), unique=True, nullable=False),
        sa.Column("created", sa.DateTime(timezone=True), nullable=False),
        sa.Column("product_id", sa.Integer, nullable=False),
        sa.Column("hull", sa.String(255), nullable=False),
        sa.Column("quantity", sa.Integer, nullable=False),
        sa.Column("requester", sa.String(80), nullable=False),
        sa.Column("contact", sa.String(120), nullable=False),
        sa.Column("notes", sa.String(500), nullable=False),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("position", sa.Integer, nullable=False),
        sa.Column("revision", sa.Integer, nullable=False),
        sa.Column("plan", sa.JSON))
    op.create_index("ix_ship_orders_queue", "ship_orders", ["owner_id", "position"])


def downgrade():
    op.drop_table("ship_orders")
    op.drop_table("ship_desks")
