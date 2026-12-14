"""Add conversation message actions and encrypted group avatars."""

import sqlalchemy as sa
from alembic import op

revision = "0008_message_actions"
down_revision = "0007_attachment_scans"
branch_labels = None
depends_on = None


def upgrade() -> None:
    if op.get_context().dialect.name == "sqlite":
        op.execute("ALTER TABLE messages ADD COLUMN reply_to_id CHAR(32) REFERENCES messages(id)")
    else:
        op.add_column("messages", sa.Column("reply_to_id", sa.Uuid(), sa.ForeignKey("messages.id")))
    op.add_column("messages", sa.Column("forwarded_at", sa.DateTime(), nullable=True))
    op.add_column("group_info", sa.Column("avatar_ciphertext", sa.Text(), nullable=True))
    op.create_index("ix_conversation_members_visibility", "conversation_members", ["user_id", "conversation_id", "joined_at"])
    op.create_table(
        "hidden_messages",
        sa.Column("user_id", sa.Uuid(), sa.ForeignKey("users.id"), primary_key=True),
        sa.Column("message_id", sa.Uuid(), sa.ForeignKey("messages.id"), primary_key=True),
    )


def downgrade() -> None:
    raise RuntimeError("Restore a verified pre-upgrade backup to roll back this release")
