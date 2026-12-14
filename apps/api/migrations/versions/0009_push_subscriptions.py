"""Store Web Push subscriptions under their originating sessions."""
import sqlalchemy as sa
from alembic import op

revision = '0009_push_subscriptions'
down_revision = '0008_message_actions'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        'push_subscriptions',
        sa.Column('id', sa.Uuid(), nullable=False),
        sa.Column('session_id', sa.Uuid(), nullable=False),
        sa.Column('endpoint_hash', sa.String(length=64), nullable=False),
        sa.Column('ciphertext', sa.Text(), nullable=False),
        sa.ForeignKeyConstraint(['session_id'], ['sessions.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('endpoint_hash'),
    )
    op.create_index(op.f('ix_push_subscriptions_session_id'), 'push_subscriptions', ['session_id'])


def downgrade():
    op.drop_table('push_subscriptions')
