"""Merge the pending dashboard work and optional ship job selections."""
revision = "0131_merge_project_dashboard"
down_revision = ("0129_merge_ship_jobs_dashboard", "0130_ship_job_projects")
branch_labels = depends_on = None


def upgrade():
    pass


def downgrade():
    pass
