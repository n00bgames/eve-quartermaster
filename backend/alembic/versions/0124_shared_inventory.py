"""Private, named shares of personal inventory."""
import sqlalchemy as sa
from alembic import op

revision = "0124_shared_inventory"
down_revision = "0122_commander_hauling"
branch_labels = depends_on = None


def upgrade():
    op.create_table(
        "inventory_shares",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("owner_id", sa.Integer, sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("recipient_id", sa.Integer, sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("pilot_id", sa.Integer, sa.ForeignKey("eve_characters.id", ondelete="CASCADE"), nullable=False),
        sa.Column("facility_id", sa.Integer, sa.ForeignKey("locations.id", ondelete="CASCADE"), nullable=False),
        sa.Column("title", sa.String(80), nullable=False),
        sa.Column("cans", sa.JSON, nullable=False),
        sa.Column("hulls", sa.Boolean, nullable=False),
        sa.Column("excluded", sa.JSON, nullable=False),
    )
    for key in ("owner_id", "recipient_id"):
        op.create_index(f"ix_inventory_shares_{key}", "inventory_shares", [key])


def downgrade():
    op.drop_table("inventory_shares")
