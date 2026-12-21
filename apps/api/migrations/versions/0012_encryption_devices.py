"""Add public device keys and the opt-in ciphertext relay."""

import sqlalchemy as sa
from alembic import op

revision = '0012_encryption_devices'
down_revision = '0011_notification_controls'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        'encryption_devices',
        sa.Column('id', sa.Uuid(), primary_key=True),
        sa.Column('user_id', sa.Uuid(), sa.ForeignKey('users.id'), nullable=False),
        sa.Column('signing_key', sa.String(64), nullable=False, unique=True),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.Column('revoked_at', sa.DateTime()),
    )
    op.create_index('ix_encryption_devices_user_id', 'encryption_devices', ['user_id'])
    op.create_table(
        'encrypted_events',
        sa.Column('sequence', sa.Integer(), primary_key=True),
        sa.Column('conversation_id', sa.Uuid(), sa.ForeignKey('conversations.id'), nullable=False),
        sa.Column('device_id', sa.Uuid(), sa.ForeignKey('encryption_devices.id'), nullable=False),
        sa.Column('client_id', sa.Uuid(), nullable=False),
        sa.Column('ciphertext', sa.LargeBinary(), nullable=False),
        sa.Column('ciphertext_sha256', sa.String(64), nullable=False),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.UniqueConstraint('conversation_id', 'device_id', 'client_id', name='uq_encrypted_events_device_client'),
        sa.UniqueConstraint('conversation_id', 'ciphertext_sha256', name='uq_encrypted_events_ciphertext'),
        sqlite_autoincrement=True,
    )
    op.create_index('ix_encrypted_events_conversation_sequence', 'encrypted_events', ['conversation_id', 'sequence'])


def downgrade():
    op.drop_table('encrypted_events')
    op.drop_table('encryption_devices')
