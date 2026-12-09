"""Planet resource provider cache and private/shared survey observations."""
from alembic import op
import sqlalchemy as sa

revision = "0116_pi_resources"
down_revision = "0115_market_orders"
branch_labels = depends_on = None


def upgrade():
    op.create_table("pi_resource_provider", sa.Column("planet_id", sa.BigInteger(), primary_key=True),
        sa.Column("densities", sa.JSON(), nullable=False), sa.Column("measured", sa.JSON(), nullable=False),
        sa.Column("fetched_at", sa.Float(), nullable=False))
    op.create_table("pi_resource_state", sa.Column("key", sa.String(40), primary_key=True),
        *[sa.Column(n, sa.Float(), server_default="0", nullable=False) for n in ["fetched_at", "expires_at", "retry_at", "lease_until"]],
        sa.Column("lease", sa.String(40)), sa.Column("error", sa.String(500)), sa.Column("summary", sa.JSON()))
    op.bulk_insert(sa.table("pi_resource_state", sa.column("key", sa.String)), [{"key":"community"}, {"key":"shared-surveys"}])
    op.create_table("pi_resource_surveys", sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("owner_user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("scope", sa.String(12), nullable=False), sa.Column("planet_id", sa.BigInteger(), nullable=False),
        sa.Column("densities", sa.JSON(), nullable=False), sa.Column("observed_on", sa.Date(), nullable=False),
        sa.Column("notes", sa.String(500), server_default="", nullable=False), sa.Column("created_at", sa.DateTime(timezone=True), nullable=False))
    op.create_index("ix_pi_resource_survey_scope_planet", "pi_resource_surveys", ["scope","owner_user_id","planet_id","id"])
    op.create_table("pi_resource_imports", sa.Column("id", sa.String(40), primary_key=True),
        sa.Column("owner_user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("scope", sa.String(12), nullable=False), sa.Column("rows", sa.JSON(), nullable=False),
        sa.Column("revision", sa.Integer(), nullable=False), sa.Column("expires_at", sa.Float(), nullable=False), sa.Column("applied_at", sa.Float()))


def downgrade():
    for table in ["pi_resource_imports","pi_resource_surveys","pi_resource_state","pi_resource_provider"]:op.drop_table(table)
