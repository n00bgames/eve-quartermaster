"""Join the pending dashboard branch with ship invoices."""
revision = "0135_merge_invoice_dashboard"
down_revision = ("0133_merge_components_dashboard", "0134_ship_invoices")
branch_labels = depends_on = None


def upgrade():
    pass


def downgrade():
    pass
