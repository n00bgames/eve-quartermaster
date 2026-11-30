"""Private notification outbox and opt-in undock rules."""
from alembic import op
import sqlalchemy as sa

revision = '0113_notification_delivery'
down_revision = '0112_journey_analytics_views'
branch_labels = None
depends_on = None


def user_column():
    return sa.Column('user_id', sa.Integer(), sa.ForeignKey('users.id', ondelete='CASCADE'), nullable=False)


def upgrade():
    op.create_table('notification_preferences',
        sa.Column('id', sa.Integer(), primary_key=True), user_column(),
        sa.Column('source', sa.String(24), nullable=False), sa.Column('enabled', sa.Boolean(), nullable=False),
        sa.Column('browser', sa.Boolean(), nullable=False), sa.Column('email', sa.Boolean(), nullable=False),
        sa.Column('lead_minutes', sa.Integer(), nullable=False), sa.Column('calendar_scope', sa.String(16), nullable=False),
        sa.Column('enabled_since', sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint('user_id', 'source', name='uq_notification_preference'))
    op.create_table('notification_deliveries',
        sa.Column('id', sa.Integer(), primary_key=True), user_column(),
        sa.Column('source', sa.String(24), nullable=False), sa.Column('source_id', sa.Integer(), nullable=False),
        sa.Column('delivery_key', sa.String(160), nullable=False), sa.Column('context', sa.JSON(), nullable=False),
        sa.Column('notice_id', sa.Integer(), sa.ForeignKey('audit_events.id', ondelete='SET NULL')),
        sa.Column('browser', sa.Boolean(), nullable=False), sa.Column('email_state', sa.String(16), nullable=False),
        sa.Column('attempts', sa.Integer(), nullable=False), sa.Column('next_attempt_at', sa.DateTime(timezone=True)),
        sa.Column('lease_token', sa.String(36)), sa.Column('lease_until', sa.DateTime(timezone=True)),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint('user_id', 'source', 'delivery_key', name='uq_notification_delivery'))
    op.create_table('undock_rules', sa.Column('id', sa.Integer(), primary_key=True), user_column(),
        sa.Column('name', sa.String(100), nullable=False),
        sa.Column('character_id', sa.Integer(), sa.ForeignKey('eve_characters.id', ondelete='CASCADE')),
        sa.Column('filter_kind', sa.String(8), nullable=False), sa.Column('filter_id', sa.Integer()),
        sa.Column('duration_seconds', sa.Integer(), nullable=False), sa.Column('enabled', sa.Boolean(), nullable=False),
        sa.Column('browser', sa.Boolean(), nullable=False), sa.Column('email', sa.Boolean(), nullable=False))
    op.create_table('undock_trackers', sa.Column('id', sa.Integer(), primary_key=True), user_column(),
        sa.Column('character_id', sa.Integer(), sa.ForeignKey('eve_characters.id', ondelete='CASCADE'), nullable=False),
        sa.Column('enabled', sa.Boolean(), nullable=False), sa.Column('state', sa.String(24), nullable=False),
        sa.Column('ship_type_id', sa.Integer()), sa.Column('episode', sa.String(36)),
        sa.Column('undocked_since', sa.DateTime(timezone=True)), sa.Column('last_seen_at', sa.DateTime(timezone=True)),
        sa.Column('checked_at', sa.DateTime(timezone=True)), sa.Column('next_poll_at', sa.DateTime(timezone=True)),
        sa.Column('failures', sa.Integer(), nullable=False), sa.Column('lease_token', sa.String(36)),
        sa.Column('lease_until', sa.DateTime(timezone=True)), sa.UniqueConstraint('user_id', 'character_id', name='uq_undock_tracker'))
    op.create_table('moon_drill_schedules', sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column('owner_user_id', sa.Integer(), sa.ForeignKey('users.id', ondelete='CASCADE'), nullable=False),
        sa.Column('structure_name', sa.String(100), nullable=False), sa.Column('structure_id', sa.BigInteger()),
        sa.Column('moon', sa.String(150), nullable=False), sa.Column('action', sa.String(24), nullable=False),
        sa.Column('scheduled_at', sa.DateTime(timezone=True), nullable=False), sa.Column('chunk_ready_at', sa.DateTime(timezone=True)),
        sa.Column('status', sa.String(16), nullable=False), sa.Column('roles', sa.JSON(), nullable=False),
        sa.Column('details', sa.String(1000), nullable=False), sa.Column('version', sa.Integer(), nullable=False),
        sa.Column('event_id', sa.Integer(), sa.ForeignKey('events.id', ondelete='CASCADE'), nullable=False, unique=True))
    op.create_index('ix_moon_drill_schedules_owner_user_id', 'moon_drill_schedules', ['owner_user_id'])
    for table in ['notification_preferences', 'notification_deliveries', 'undock_rules', 'undock_trackers']:
        op.create_index('ix_'+table+'_user_id', table, ['user_id'])
    op.create_index('ix_notification_deliveries_notice_id', 'notification_deliveries', ['notice_id'])
    op.create_index('ix_notification_email_due', 'notification_deliveries', ['email_state', 'next_attempt_at'])
    op.create_index('ix_undock_due', 'undock_trackers', ['enabled', 'next_poll_at', 'lease_until'])
    op.create_table('calendar_import_previews', sa.Column('id', sa.String(36), primary_key=True), user_column(),
        sa.Column('character_id', sa.Integer(), sa.ForeignKey('eve_characters.id', ondelete='CASCADE'), nullable=False),
        sa.Column('events', sa.JSON(), nullable=False), sa.Column('fetched_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('expires_at', sa.DateTime(timezone=True), nullable=False))
    op.create_index('ix_calendar_import_previews_user_id', 'calendar_import_previews', ['user_id'])
    op.create_index('ix_calendar_import_previews_expires_at', 'calendar_import_previews', ['expires_at'])
    op.create_table('imported_calendar_events', sa.Column('id', sa.Integer(), primary_key=True), user_column(),
        sa.Column('character_id', sa.Integer(), sa.ForeignKey('eve_characters.id', ondelete='SET NULL')),
        sa.Column('eve_event_id', sa.BigInteger(), nullable=False),
        sa.Column('event_id', sa.Integer(), sa.ForeignKey('events.id', ondelete='CASCADE'), nullable=False, unique=True),
        sa.Column('shared', sa.Boolean(), nullable=False), sa.Column('source_metadata', sa.JSON(), nullable=False),
        sa.Column('imported_at', sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint('user_id', 'eve_event_id', name='uq_imported_eve_calendar_event'))
    op.create_index('ix_imported_calendar_events_user_id', 'imported_calendar_events', ['user_id'])


def downgrade():
    bind = op.get_bind()
    if any(bind.execute(sa.text('SELECT 1 FROM '+table+' LIMIT 1')).first() for table in
           ['notification_preferences', 'notification_deliveries', 'undock_rules', 'undock_trackers', 'moon_drill_schedules', 'calendar_import_previews', 'imported_calendar_events']):
        raise RuntimeError('Export/remove notification settings, rules, moon schedules and calendar imports before downgrade')
    for table in ['imported_calendar_events', 'calendar_import_previews', 'moon_drill_schedules', 'undock_trackers', 'undock_rules', 'notification_deliveries', 'notification_preferences']:
        op.drop_table(table)
