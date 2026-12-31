"""Link private ship plans to manufacturing jobs. Sharing is opt-in."""
import sqlalchemy as sa
from alembic import op

revision = "0128_ship_jobs"
down_revision = "0126_ship_orders"
branch_labels = depends_on = None


def upgrade():
    with op.batch_alter_table("manufacturing_jobs") as table:
        table.add_column(sa.Column("ship_order_id", sa.Integer))
        table.add_column(sa.Column("tracking_token", sa.String(64)))
        table.create_foreign_key("fk_job_order", "ship_orders", ["ship_order_id"], ["id"])
        table.create_unique_constraint("uq_job_order", ["ship_order_id"])
        table.create_unique_constraint("uq_job_tracking", ["tracking_token"])


def downgrade():
    # Never turn private plans into ordinary shared ledger rows on rollback.
    if op.get_bind().scalar(sa.text("SELECT count(*) FROM manufacturing_jobs WHERE ship_order_id IS NOT NULL")):
        raise RuntimeError("Archive and remove linked ship jobs before downgrading.")
    with op.batch_alter_table("manufacturing_jobs") as table:
        table.drop_constraint("uq_job_tracking", type_="unique")
        table.drop_constraint("uq_job_order", type_="unique")
        table.drop_constraint("fk_job_order", type_="foreignkey")
        table.drop_column("tracking_token")
        table.drop_column("ship_order_id")
