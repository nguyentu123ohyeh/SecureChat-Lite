from uuid import UUID, uuid4

from sqlalchemy import CheckConstraint, ForeignKey, Index, String, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class Department(Base):
    __tablename__ = 'departments'

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    name: Mapped[str] = mapped_column(String(100))
    description: Mapped[str] = mapped_column(String(500))
    position: Mapped[int]
    archived: Mapped[bool]
    avatar_ciphertext: Mapped[str | None] = mapped_column(deferred=True)
    avatar_version: Mapped[UUID | None] = mapped_column(Uuid)

    @property
    def avatar_url(self) -> str | None:
        if self.avatar_version:
            return f'/api/organization/departments/{self.id}/avatar?v={self.avatar_version.hex}'
        return None


class DepartmentMember(Base):
    __tablename__ = 'department_members'
    __table_args__ = (CheckConstraint("role IN ('manager', 'member')", name='role'),)

    department_id: Mapped[UUID] = mapped_column(ForeignKey('departments.id', ondelete='CASCADE'), primary_key=True)
    user_id: Mapped[UUID] = mapped_column(ForeignKey('users.id', ondelete='CASCADE'), primary_key=True, index=True)
    role: Mapped[str] = mapped_column(String(10))


class DepartmentGroup(Base):
    __tablename__ = 'department_groups'

    department_id: Mapped[UUID] = mapped_column(ForeignKey('departments.id', ondelete='CASCADE'), primary_key=True)
    conversation_id: Mapped[UUID] = mapped_column(ForeignKey('group_info.conversation_id', ondelete='CASCADE'), primary_key=True)


class PersonalFolder(Base):
    __tablename__ = 'personal_folders'
    __table_args__ = (Index('ix_personal_folders_owner_position', 'user_id', 'position'),)

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    user_id: Mapped[UUID] = mapped_column(ForeignKey('users.id', ondelete='CASCADE'))
    name: Mapped[str] = mapped_column(String(100))
    position: Mapped[int]
    icon: Mapped[str] = mapped_column(String(16), default='folder', server_default='folder')


class PersonalFolderConversation(Base):
    __tablename__ = 'personal_folder_conversations'

    folder_id: Mapped[UUID] = mapped_column(ForeignKey('personal_folders.id', ondelete='CASCADE'), primary_key=True)
    conversation_id: Mapped[UUID] = mapped_column(ForeignKey('conversations.id', ondelete='CASCADE'), primary_key=True)
