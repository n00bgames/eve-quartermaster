"""EQMBot encrypted configuration, account pairing, jobs and watches."""
from alembic import op
import sqlalchemy as sa

revision = '0118_eqmbot'
down_revision = '0117_integration_keys'
branch_labels = depends_on = None


def upgrade():
    op.create_table('eqmbot_config', sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column('enabled', sa.Boolean(), nullable=False), sa.Column('application_id', sa.String(20), nullable=False),
        sa.Column('public_key', sa.String(64), nullable=False), sa.Column('bot_token_encrypted', sa.Text()),
        sa.Column('public_api_key_encrypted', sa.Text()), sa.Column('public_api_key_id', sa.String(32), sa.ForeignKey('integration_keys.id', ondelete='SET NULL')),
        sa.Column('allow_personal_dms', sa.Boolean(), nullable=False), sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False))
    op.create_table('eqmbot_guilds', sa.Column('guild_id', sa.String(20), primary_key=True), sa.Column('label', sa.String(80), nullable=False),
        sa.Column('enabled', sa.Boolean(), nullable=False), sa.Column('command_rules', sa.JSON(), nullable=False), sa.Column('allow_public_results', sa.Boolean(), nullable=False))
    op.create_table('eqmbot_links', sa.Column('discord_user_id', sa.String(20), primary_key=True),
        sa.Column('owner_user_id', sa.Integer(), sa.ForeignKey('users.id', ondelete='CASCADE'), nullable=False, unique=True),
        sa.Column('api_key_id', sa.String(32), sa.ForeignKey('integration_keys.id', ondelete='SET NULL')),
        sa.Column('api_key_encrypted', sa.Text(), nullable=False), sa.Column('created_at', sa.DateTime(timezone=True), nullable=False))
    op.create_table('eqmbot_pairs', sa.Column('code_hash', sa.String(64), primary_key=True),
        sa.Column('owner_user_id', sa.Integer(), sa.ForeignKey('users.id', ondelete='CASCADE'), nullable=False),
        sa.Column('owner_auth_version', sa.Integer(), nullable=False),
        sa.Column('scopes', sa.JSON(), nullable=False), sa.Column('expires_at', sa.DateTime(timezone=True), nullable=False), sa.Column('used_at', sa.DateTime(timezone=True)))
    op.create_index('ix_eqmbot_pairs_owner_user_id', 'eqmbot_pairs', ['owner_user_id'])
    op.create_table('eqmbot_jobs', sa.Column('id', sa.String(20), primary_key=True), sa.Column('discord_user_id', sa.String(20), nullable=False),
        sa.Column('guild_id', sa.String(20)), sa.Column('channel_id', sa.String(20)), sa.Column('command', sa.String(32), nullable=False),
        sa.Column('options_encrypted', sa.Text(), nullable=False), sa.Column('interaction_token_encrypted', sa.Text(), nullable=False),
        sa.Column('application_id', sa.String(20), nullable=False), sa.Column('ephemeral', sa.Boolean(), nullable=False),
        sa.Column('status', sa.String(16), nullable=False), sa.Column('created_at', sa.DateTime(timezone=True), nullable=False), sa.Column('expires_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('lease', sa.String(32)), sa.Column('lease_until', sa.Float(), nullable=False), sa.Column('attempts', sa.Integer(), nullable=False), sa.Column('error', sa.String(500)))
    op.create_index('ix_eqmbot_jobs_status', 'eqmbot_jobs', ['status'])
    op.create_table('eqmbot_watches', sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column('guild_id', sa.String(20), sa.ForeignKey('eqmbot_guilds.guild_id', ondelete='CASCADE'), nullable=False),
        sa.Column('channel_id', sa.String(20), nullable=False), sa.Column('label', sa.String(80), nullable=False), sa.Column('kind', sa.String(20), nullable=False),
        sa.Column('enabled', sa.Boolean(), nullable=False), sa.Column('options', sa.JSON(), nullable=False), sa.Column('interval_minutes', sa.Integer(), nullable=False),
        sa.Column('next_check_at', sa.Float(), nullable=False), sa.Column('lease', sa.String(32)), sa.Column('lease_until', sa.Float(), nullable=False),
        sa.Column('last_checked_at', sa.DateTime(timezone=True)), sa.Column('last_status', sa.String(500)), sa.Column('cursor', sa.JSON(), nullable=False))
    op.create_index('ix_eqmbot_watches_guild_id', 'eqmbot_watches', ['guild_id'])
    op.create_table('eqmbot_deliveries', sa.Column('id', sa.String(64), primary_key=True),
        sa.Column('watch_id', sa.Integer(), sa.ForeignKey('eqmbot_watches.id', ondelete='CASCADE'), nullable=False),
        sa.Column('state', sa.String(16), nullable=False), sa.Column('message_id', sa.String(20)),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False), sa.Column('error', sa.String(500)))
    op.create_index('ix_eqmbot_deliveries_watch_id', 'eqmbot_deliveries', ['watch_id'])


def downgrade():
    for table in ['eqmbot_deliveries', 'eqmbot_watches', 'eqmbot_jobs', 'eqmbot_pairs', 'eqmbot_links', 'eqmbot_guilds', 'eqmbot_config']:
        op.drop_table(table)
