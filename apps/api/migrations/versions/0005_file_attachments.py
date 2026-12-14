"""Store attachment metadata while keeping uploaded bytes in private storage."""

from alembic import op
import sqlalchemy as sa

revision = "0005_file_attachments"
down_revision = "0004_group_chat"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "attachments",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("message_id", sa.Uuid(), sa.ForeignKey("messages.id"), nullable=False),
        sa.Column("conversation_id", sa.Uuid(), sa.ForeignKey("conversations.id"), nullable=False),
        sa.Column("uploader_id", sa.Uuid(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("original_filename", sa.String(255), nullable=False),
        sa.Column("storage_key", sa.String(80), nullable=False),
        sa.Column("mime_type", sa.String(127), nullable=False),
        sa.Column("file_extension", sa.String(8), nullable=False),
        sa.Column("file_size", sa.Integer(), nullable=False),
        sa.Column("sha256", sa.String(64), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("deleted_at", sa.DateTime(), nullable=True),
        sa.UniqueConstraint("storage_key"),
        sa.UniqueConstraint("message_id", "position", name="uq_attachments_message_position"),
    )


def downgrade() -> None:
    raise RuntimeError("Downgrading would discard attachment metadata and break message history")
