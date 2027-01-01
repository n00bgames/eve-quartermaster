"""Join the independent dashboard worktree and ship order branches when both ship."""
revision = "0127_merge_orders_dashboard"
down_revision = ("0125_merge_dashboard_inventory", "0126_ship_orders")
branch_labels = depends_on = None


def upgrade():
    pass


def downgrade():
    pass
