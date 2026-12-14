"""Enable group conversations and retain each membership period."""

from alembic import op
import sqlalchemy as sa

revision = "0004_group_chat"
down_revision = "0003_direct_chat"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("conversations") as batch:
        batch.drop_constraint(op.f("ck_conversations_direct"), type_="check")
        batch.drop_constraint(op.f("ck_conversations_pair_order"), type_="check")
        batch.alter_column("first_user_id", existing_type=sa.Uuid(), nullable=True)
        batch.alter_column("second_user_id", existing_type=sa.Uuid(), nullable=True)
        batch.create_check_constraint(
            op.f("ck_conversations_type_pair"),
            "(type = 'direct' AND first_user_id IS NOT NULL AND second_user_id IS NOT NULL "
            "AND first_user_id < second_user_id) OR "
            "(type = 'group' AND first_user_id IS NULL AND second_user_id IS NULL)",
        )
    with op.batch_alter_table("conversation_members") as batch:
        batch.drop_constraint(op.f("uq_conversation_members_pair"), type_="unique")
        batch.add_column(sa.Column("role", sa.String(16), nullable=False, server_default="member"))
        batch.add_column(sa.Column("left_at", sa.DateTime(), nullable=True))
        batch.create_check_constraint(op.f("ck_conversation_members_role"), "role IN ('owner', 'admin', 'member')")
        batch.create_check_constraint(op.f("ck_conversation_members_period"), "left_at IS NULL OR left_at > joined_at")
    active = sa.text("left_at IS NULL")
    owner = sa.text("left_at IS NULL AND role = 'owner'")
    op.create_index(
        "uq_conversation_members_active_pair", "conversation_members", ["conversation_id", "user_id"],
        unique=True, sqlite_where=active, postgresql_where=active,
    )
    op.create_index(
        "uq_conversation_members_active_owner", "conversation_members", ["conversation_id"],
        unique=True, sqlite_where=owner, postgresql_where=owner,
    )
    op.create_table(
        "group_info",
        sa.Column("conversation_id", sa.Uuid(), sa.ForeignKey("conversations.id"), primary_key=True),
        sa.Column("name", sa.String(100), nullable=False),
        sa.Column("avatar_url", sa.String(2048), nullable=True),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("created_by", sa.Uuid(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
    )


def downgrade() -> None:
    raise RuntimeError("Downgrading group chat would discard group records and membership history")
