"""Add the administrative audit trail."""

from alembic import op
import sqlalchemy as sa

revision = "0002_admin_audit"
down_revision = "0001_accounts"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "admin_audit_events",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("actor_id", sa.Uuid(), nullable=True),
        sa.Column("action", sa.String(40), nullable=False),
        sa.Column("target_user_id", sa.Uuid(), nullable=True),
        sa.Column("occurred_at", sa.DateTime(), nullable=False),
        sa.Column("succeeded", sa.Boolean(), nullable=False),
        sa.Column("status_code", sa.Integer(), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_admin_audit_events")),
    )
    for column in ("actor_id", "target_user_id"):
        op.create_index(f"ix_admin_audit_events_{column}", "admin_audit_events", [column])


def downgrade() -> None:
    op.drop_table("admin_audit_events")
