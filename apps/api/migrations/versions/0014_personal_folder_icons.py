"""Store personal folder icons with a compatible default."""
from alembic import op
import sqlalchemy as sa

revision = '0014_personal_folder_icons'
down_revision = '0013_chat_organization'


def upgrade():
    op.add_column('personal_folders', sa.Column('icon', sa.String(16), nullable=False, server_default='folder'))


def downgrade():
    if op.get_bind().execute(sa.text("SELECT 1 FROM personal_folders WHERE icon <> 'folder' LIMIT 1")).first():
        raise RuntimeError('Folder icons exist. Roll back the application while retaining the additive column.')
    op.drop_column('personal_folders', 'icon')
