"""Add session descriptions and protected profile and department avatars."""
import sqlalchemy as sa
from alembic import op

revision = '0015_accounts_and_avatars'
down_revision = '0014_personal_folder_icons'
fields = {
    'sessions': [('device_label', sa.String(80)), ('device_platform', sa.String(30)),
                 ('device_browser', sa.String(30)), ('device_mode', sa.String(12)), ('last_activity_at', sa.DateTime()),
                 ('trusted_at', sa.DateTime())],
    'users': [('bio', sa.String(500)), ('avatar_ciphertext', sa.String()), ('avatar_version', sa.Uuid())],
    'departments': [('avatar_ciphertext', sa.String()), ('avatar_version', sa.Uuid())],
}


def upgrade():
    for table, columns in fields.items():
        for name, kind in columns:
            op.add_column(table, sa.Column(name, kind, nullable=True))
    op.create_table('login_policies',
        sa.Column('user_id', sa.Uuid(), sa.ForeignKey('users.id', ondelete='CASCADE'), primary_key=True),
        sa.Column('secret_ciphertext', sa.String(), nullable=False),
        sa.Column('issued_at', sa.DateTime(), nullable=False),
        sa.Column('enabled_at', sa.DateTime()),
        sa.Column('attempts', sa.Integer(), nullable=False), sa.Column('last_step', sa.Integer()))
    op.create_table('recovery_codes',
        sa.Column('code_hash', sa.String(64), primary_key=True),
        sa.Column('user_id', sa.Uuid(), sa.ForeignKey('login_policies.user_id', ondelete='CASCADE'), nullable=False))
    op.create_index('ix_recovery_codes_user_id', 'recovery_codes', ['user_id'])
    op.create_table('login_challenges',
        sa.Column('id', sa.Uuid(), primary_key=True),
        sa.Column('user_id', sa.Uuid(), sa.ForeignKey('login_policies.user_id', ondelete='CASCADE'), unique=True, nullable=False),
        sa.Column('token_hash', sa.String(64), unique=True, nullable=False),
        *(sa.Column(name, sa.DateTime(), nullable=False) for name in ('issued_at', 'expires_at', 'credential_at')),
        sa.Column('remember', sa.Boolean(), nullable=False),
        sa.Column('mode', sa.String(12)),
        sa.Column('attempts', sa.Integer(), nullable=False), sa.Column('decision', sa.String(12), nullable=False))


def downgrade():
    if op.get_bind().execute(sa.text('SELECT 1 FROM login_policies LIMIT 1')).first():
        raise RuntimeError('Verification policies exist. Keep the current database schema.')
    for table, columns in fields.items():
        predicate = ' OR '.join(f'{name} IS NOT NULL' for name, _kind in columns)
        if op.get_bind().execute(sa.text(f'SELECT 1 FROM {table} WHERE {predicate} LIMIT 1')).first():
            raise RuntimeError('Account settings exist. Roll back the application without downgrading the database.')
    op.drop_table('login_challenges')
    op.drop_table('recovery_codes')
    op.drop_table('login_policies')
    for table, columns in fields.items():
        for name, _kind in reversed(columns):
            op.drop_column(table, name)
