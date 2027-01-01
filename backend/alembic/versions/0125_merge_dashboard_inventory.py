"""Join the independent Commander dashboard and Shared Inventory branches.

This merge belongs with the second feature to ship. Each feature migration
can be applied directly to the 2.8.0 schema on its own.
"""

revision = "0125_merge_dashboard_inventory"
down_revision = ("0123_commander_dashboard", "0124_shared_inventory")
branch_labels = depends_on = None


def upgrade():
    pass


def downgrade():
    pass
