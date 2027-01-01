"""Join the pending dashboard branch with purchase records."""
revision = "0137_merge_purchase_dashboard"
down_revision = ("0135_merge_invoice_dashboard", "0136_ship_purchases")
branch_labels = depends_on = None


def upgrade():
    pass


def downgrade():
    pass
