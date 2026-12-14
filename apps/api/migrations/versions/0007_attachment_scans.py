"""Record clean scans without backfilling legacy attachments."""

import sqlalchemy as sa
from alembic import op

revision = '0007_attachment_scans'
down_revision = '0006_login_throttle'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column('attachments', sa.Column('scanned_at', sa.DateTime(), nullable=True))


def downgrade() -> None:
    raise RuntimeError('Restoring a paired backup is required to roll back attachment scan metadata')
