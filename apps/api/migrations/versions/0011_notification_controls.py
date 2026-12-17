"""Add notification preferences without rewriting existing rows."""

import sqlalchemy as sa
from alembic import op

revision = '0011_notification_controls'
down_revision = '0010_advanced_messaging'
branch_labels = None
depends_on = None


def upgrade():
    op.add_column('conversation_preferences', sa.Column('muted_until', sa.DateTime(), nullable=True))
    op.create_table('notification_preferences',
                    sa.Column('user_id', sa.Uuid(), nullable=False),
                    sa.Column('preview', sa.String(12), nullable=False),
                    sa.ForeignKeyConstraint(['user_id'], ['users.id']),
                    sa.PrimaryKeyConstraint('user_id'))


def downgrade():
    op.drop_table('notification_preferences')
    op.drop_column('conversation_preferences', 'muted_until')
