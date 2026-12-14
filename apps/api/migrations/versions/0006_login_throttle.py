"""Add expiring counters for login throttling."""

from alembic import op
import sqlalchemy as sa

revision = "0006_login_throttle"
down_revision = "0005_file_attachments"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "login_windows",
        sa.Column("key", sa.String(64), primary_key=True),
        sa.Column("attempts", sa.Integer(), nullable=False),
        sa.Column("expires_at", sa.DateTime(), nullable=False),
        sa.CheckConstraint("attempts >= 0", name=op.f("ck_login_windows_nonnegative_attempts")),
    )
    op.create_index("ix_login_windows_expires_at", "login_windows", ["expires_at"])


def downgrade() -> None:
    op.drop_table("login_windows")
