"""Add department and personal chat organization without changing chat access."""

import sqlalchemy as sa
from alembic import op

revision = '0013_chat_organization'
down_revision = '0012_encryption_devices'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table('departments',
        sa.Column('id', sa.Uuid(), primary_key=True),
        sa.Column('name', sa.String(100), nullable=False),
        sa.Column('description', sa.String(500), nullable=False),
        sa.Column('position', sa.Integer(), nullable=False),
        sa.Column('archived', sa.Boolean(), nullable=False),
    )
    op.create_table('department_members',
        sa.Column('department_id', sa.Uuid(), sa.ForeignKey('departments.id', ondelete='CASCADE'), primary_key=True),
        sa.Column('user_id', sa.Uuid(), sa.ForeignKey('users.id', ondelete='CASCADE'), primary_key=True),
        sa.Column('role', sa.String(10), nullable=False),
        sa.CheckConstraint("role IN ('manager', 'member')", name='role'),
    )
    op.create_index('ix_department_members_user_id', 'department_members', ['user_id'])
    op.create_table('department_groups',
        sa.Column('department_id', sa.Uuid(), sa.ForeignKey('departments.id', ondelete='CASCADE'), primary_key=True),
        sa.Column('conversation_id', sa.Uuid(), sa.ForeignKey('group_info.conversation_id', ondelete='CASCADE'), primary_key=True),
    )
    op.create_table('personal_folders',
        sa.Column('id', sa.Uuid(), primary_key=True),
        sa.Column('user_id', sa.Uuid(), sa.ForeignKey('users.id', ondelete='CASCADE'), nullable=False),
        sa.Column('name', sa.String(100), nullable=False),
        sa.Column('position', sa.Integer(), nullable=False),
    )
    op.create_index('ix_personal_folders_owner_position', 'personal_folders', ['user_id', 'position'])
    op.create_table('personal_folder_conversations',
        sa.Column('folder_id', sa.Uuid(), sa.ForeignKey('personal_folders.id', ondelete='CASCADE'), primary_key=True),
        sa.Column('conversation_id', sa.Uuid(), sa.ForeignKey('conversations.id', ondelete='CASCADE'), primary_key=True),
    )


def downgrade():
    connection = op.get_bind()
    if any(connection.execute(sa.text(f'SELECT 1 FROM {table} LIMIT 1')).first()
           for table in ('departments', 'personal_folders')):
        raise RuntimeError('Organization data exists. Roll back the application artifact without downgrading the schema.')
    for table in ('personal_folder_conversations', 'personal_folders', 'department_groups', 'department_members', 'departments'):
        op.drop_table(table)
