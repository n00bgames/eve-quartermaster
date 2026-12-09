"""Scoped, revocable integration API credentials."""
from alembic import op
import sqlalchemy as sa

revision = '0117_integration_keys'
down_revision = '0116_pi_resources'
branch_labels = depends_on = None


def upgrade():
    op.create_table('integration_keys',
        sa.Column('id', sa.String(32), primary_key=True),
        sa.Column('owner_user_id', sa.Integer(), sa.ForeignKey('users.id', ondelete='CASCADE'), nullable=False),
        sa.Column('name', sa.String(80), nullable=False),
        sa.Column('prefix', sa.String(24), nullable=False),
        sa.Column('secret_hash', sa.String(64), nullable=False),
        sa.Column('scopes', sa.JSON(), nullable=False),
        sa.Column('auth_version', sa.Integer(), nullable=False),
        sa.Column('requests_per_minute', sa.Integer(), nullable=False),
        sa.Column('heavy_per_hour', sa.Integer(), nullable=False, server_default='6'),
        *[sa.Column(n, sa.DateTime(timezone=True), nullable=False) for n in ['created_at', 'expires_at']],
        *[sa.Column(n, sa.DateTime(timezone=True)) for n in ['revoked_at', 'last_used_at']],
        *[sa.Column(n, sa.Integer(), nullable=False, server_default='0') for n in ['request_window', 'request_count', 'refresh_window', 'refresh_count']])
    op.create_index('ix_integration_keys_owner_user_id', 'integration_keys', ['owner_user_id'])


def downgrade():
    op.drop_table('integration_keys')
