"""Join the dashboard worktree with private manufacturing jobs when both ship."""
revision = "0129_merge_ship_jobs_dashboard"
down_revision = ("0127_merge_orders_dashboard", "0128_ship_jobs")
branch_labels = depends_on = None


def upgrade():
    pass


def downgrade():
    pass
