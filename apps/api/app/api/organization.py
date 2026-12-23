from typing import Annotated, Literal
from uuid import UUID, uuid4

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, Request
from pydantic import BaseModel, ConfigDict, Field, StringConstraints
from sqlalchemy import func, select

from app.api.admin import require_admin, require_admin_write
from app.api.admin_audit import AuditedAdminRoute, save_audit
from app.api.auth import Db, check_origin
from app.api.chat import ChatUser, ChatWriter, require_chat_writer
from app.core.encryption import seal_message
from app.models.account import User
from app.models.chat import ConversationMember, GroupInfo
from app.models.messaging import SavedConversation
from app.models.organization import Department, DepartmentGroup, DepartmentMember, PersonalFolder, PersonalFolderConversation
from app.services.chat import require_member
from app.services.avatars import DEPARTMENT_AVATAR, prepare_avatar, protected_avatar
from starlette.concurrency import run_in_threadpool

router = APIRouter(tags=['organization'])
admin_router = APIRouter(prefix='/admin/departments', tags=['departments'], route_class=AuditedAdminRoute)
Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]


class FolderName(BaseModel):
    model_config = ConfigDict(extra='forbid')
    name: Name


FolderIcon = Literal['folder', 'star', 'briefcase', 'people', 'bookmark']


class FolderEdit(FolderName):
    icon: FolderIcon | None = None


class FolderCreate(FolderEdit):
    conversation_ids: list[UUID] = Field(default_factory=list, max_length=500)


class FolderMemberships(BaseModel):
    model_config = ConfigDict(extra='forbid')
    add: list[UUID] = Field(default_factory=list, max_length=500)
    remove: list[UUID] = Field(default_factory=list, max_length=500)


class DepartmentFields(FolderName):
    description: Annotated[str, StringConstraints(strip_whitespace=True, max_length=500)] = ''
    archived: bool = False


class MemberRole(BaseModel):
    model_config = ConfigDict(extra='forbid')
    role: Literal['manager', 'member']


class Ordering(BaseModel):
    model_config = ConfigDict(extra='forbid')
    ids: list[UUID] = Field(max_length=500)


def metadata(item):
    return {'id': item.id, 'name': item.name, 'position': item.position}


def department_metadata(item):
    return {**metadata(item), 'description': item.description, 'archived': item.archived, 'avatar_url': item.avatar_url}


def folder_metadata(item, conversation_ids):
    return {**metadata(item), 'icon': item.icon, 'conversation_ids': conversation_ids}


def invalidate(request, tasks, user_ids):
    for user_id in set(user_ids):
        tasks.add_task(request.app.state.chat_hub.invalidate_conversations, user_id)


def linked_people(db, department_id):
    return db.scalars(select(DepartmentMember.user_id).where(DepartmentMember.department_id == department_id)).all()


def department_or_404(db, department_id):
    department = db.get(Department, department_id)
    if department is None:
        raise HTTPException(404, 'Department not found')
    return department


def folder_or_404(db, folder_id, owner):
    folder = db.get(PersonalFolder, folder_id)
    if folder is None or folder.user_id != owner:
        raise HTTPException(404, 'Folder not found')
    return folder


def reorder(items, ids):
    by_id = {item.id: item for item in items}
    if len(ids) != len(by_id) or set(ids) != by_id.keys():
        raise HTTPException(409, 'Ordering no longer matches the current list')
    for position, identifier in enumerate(ids):
        by_id[identifier].position = position


@router.get('/organization')
def organization(db: Db, actor: ChatUser):
    # Use open conversation membership as the sole visibility boundary for linked chat IDs.
    visible = select(ConversationMember.conversation_id).where(
        ConversationMember.user_id == actor.id, ConversationMember.left_at.is_(None),
    )
    departments = db.execute(select(Department, DepartmentMember.role)
        .join(DepartmentMember, DepartmentMember.department_id == Department.id)
        .where(DepartmentMember.user_id == actor.id, Department.archived.is_(False))
        .order_by(Department.position, Department.id)).all()
    folders = db.scalars(select(PersonalFolder).where(PersonalFolder.user_id == actor.id)
        .order_by(PersonalFolder.position, PersonalFolder.id)).all()
    department_links = {item.id: [] for item, _ in departments}
    folder_links = {item.id: [] for item in folders}
    for item, conversation in db.execute(select(DepartmentGroup.department_id, DepartmentGroup.conversation_id)
            .where(DepartmentGroup.department_id.in_(department_links), DepartmentGroup.conversation_id.in_(visible))):
        department_links[item].append(conversation)
    for item, conversation in db.execute(select(PersonalFolderConversation.folder_id, PersonalFolderConversation.conversation_id)
            .where(PersonalFolderConversation.folder_id.in_(folder_links), PersonalFolderConversation.conversation_id.in_(visible))):
        folder_links[item].append(conversation)
    return {'departments': [{**department_metadata(item), 'role': role, 'conversation_ids': department_links[item.id]}
                            for item, role in departments],
            'folders': [folder_metadata(item, folder_links[item.id]) for item in folders]}


@router.get('/organization/departments/{department_id}/members')
def department_roster(db: Db, actor: ChatUser, department_id: UUID):
    department = department_or_404(db, department_id)
    membership = db.get(DepartmentMember, (department_id, actor.id))
    if actor.role != 'admin' and (department.archived or membership is None or membership.role != 'manager'):
        raise HTTPException(404, 'Department roster not found')
    return roster(db, department_id)


def roster(db, department_id):
    return [{'id': user.id, 'username': user.username, 'display_name': user.display_name,
             'is_active': user.is_active, 'role': membership.role}
            for membership, user in db.execute(select(DepartmentMember, User).join(User, User.id == DepartmentMember.user_id)
                .where(DepartmentMember.department_id == department_id).order_by(User.username))]


def department_avatar_access(db, department_id, actor, write=False):
    department = department_or_404(db, department_id)
    if actor.role == 'admin':
        return department
    member = db.get(DepartmentMember, (department_id, actor.id))
    if department.archived or member is None or (write and member.role != 'manager'):
        raise HTTPException(404, 'Department not found')
    return department


@router.get('/organization/departments/{department_id}/avatar')
def get_department_avatar(db: Db, actor: ChatUser, department_id: UUID):
    department = department_avatar_access(db, department_id, actor)
    return protected_avatar(db, department_id, DEPARTMENT_AVATAR, department.avatar_ciphertext)


@router.post('/organization/departments/{department_id}/avatar', status_code=204)
async def save_department_avatar(request: Request, tasks: BackgroundTasks, db: Db, actor: ChatUser, department_id: UUID):
    check_origin(request)
    department_avatar_access(db, department_id, actor, write=True)
    data = await request.body()

    def save():
        ready = prepare_avatar(data, request.app.state.attachment_scanner)
        writer = require_chat_writer(request, db)
        department = department_avatar_access(db, department_id, writer, write=True)
        department.avatar_ciphertext = seal_message(db.info['data_keys'], department_id, DEPARTMENT_AVATAR, ready)
        department.avatar_version = uuid4()
        people = linked_people(db, department_id)
        db.commit()
        invalidate(request, tasks, people)

    await run_in_threadpool(save)


@router.delete('/organization/departments/{department_id}/avatar', status_code=204)
def remove_department_avatar(request: Request, tasks: BackgroundTasks, db: Db, actor: ChatWriter, department_id: UUID):
    department = department_avatar_access(db, department_id, actor, write=True)
    department.avatar_ciphertext = None
    department.avatar_version = None
    people = linked_people(db, department_id)
    db.commit()
    invalidate(request, tasks, people)


@router.post('/folders', status_code=201)
def create_folder(request: Request, tasks: BackgroundTasks, db: Db, actor: ChatWriter, fields: FolderCreate):
    position, count = db.execute(select(func.max(PersonalFolder.position), func.count()).where(PersonalFolder.user_id == actor.id)).one()
    if count >= 100:
        raise HTTPException(409, 'Folder limit reached')
    ids = list(dict.fromkeys(fields.conversation_ids))
    for conversation in ids:
        require_member(db, conversation, actor.id)
    folder = PersonalFolder(name=fields.name, user_id=actor.id, icon=fields.icon or 'folder',
                            position=0 if position is None else position + 1)
    db.add(folder)
    db.flush()
    db.add_all(PersonalFolderConversation(folder_id=folder.id, conversation_id=item) for item in ids)
    result = folder_metadata(folder, ids)
    db.commit()
    invalidate(request, tasks, [actor.id])
    return result


@router.put('/folders/order', status_code=204)
def order_folders(request: Request, tasks: BackgroundTasks, db: Db, actor: ChatWriter, fields: Ordering):
    reorder(db.scalars(select(PersonalFolder).where(PersonalFolder.user_id == actor.id)), fields.ids)
    db.commit()
    invalidate(request, tasks, [actor.id])


@router.patch('/folders/{folder_id}', status_code=204)
def rename_folder(request: Request, tasks: BackgroundTasks, db: Db, actor: ChatWriter, folder_id: UUID, fields: FolderEdit):
    folder = folder_or_404(db, folder_id, actor.id)
    folder.name = fields.name
    if fields.icon is not None:
        folder.icon = fields.icon
    db.commit()
    invalidate(request, tasks, [actor.id])


@router.delete('/folders/{folder_id}', status_code=204)
def delete_folder(request: Request, tasks: BackgroundTasks, db: Db, actor: ChatWriter, folder_id: UUID):
    db.delete(folder_or_404(db, folder_id, actor.id))
    db.commit()
    invalidate(request, tasks, [actor.id])


@router.put('/folders/{folder_id}/conversations/{conversation_id}', status_code=204)
@router.delete('/folders/{folder_id}/conversations/{conversation_id}', status_code=204)
def link_folder(request: Request, tasks: BackgroundTasks, db: Db, actor: ChatWriter, folder_id: UUID, conversation_id: UUID):
    folder_or_404(db, folder_id, actor.id)
    change_folder_links(db, actor.id, folder_id, {conversation_id} if request.method == 'PUT' else set(),
                        {conversation_id} if request.method == 'DELETE' else set())
    db.commit()
    invalidate(request, tasks, [actor.id])


def change_folder_links(db, actor_id, folder_id, add, remove):
    for conversation_id in add:
        require_member(db, conversation_id, actor_id)
    for conversation_id in add:
        row = db.get(PersonalFolderConversation, (folder_id, conversation_id))
        if row is None:
            db.add(PersonalFolderConversation(folder_id=folder_id, conversation_id=conversation_id))
    for conversation_id in remove:
        row = db.get(PersonalFolderConversation, (folder_id, conversation_id))
        if row is not None:
            db.delete(row)


@router.patch('/folders/{folder_id}/memberships', status_code=204)
def update_folder_links(request: Request, tasks: BackgroundTasks, db: Db, actor: ChatWriter, folder_id: UUID,
                        fields: FolderMemberships):
    folder_or_404(db, folder_id, actor.id)
    add, remove = set(fields.add), set(fields.remove)
    if add & remove:
        raise HTTPException(422, 'A conversation cannot be both added and removed')
    change_folder_links(db, actor.id, folder_id, add, remove)
    db.commit()
    invalidate(request, tasks, [actor.id])


@admin_router.get('', dependencies=[Depends(require_admin)])
def list_departments(request: Request, db: Db):
    result = [department_metadata(item) for item in db.scalars(select(Department).order_by(Department.position, Department.id))]
    save_audit(db, request, 200)
    return result


@admin_router.get('/groups', dependencies=[Depends(require_admin)])
def search_groups(request: Request, db: Db, q: Annotated[str, Query(max_length=100)] = ''):
    result = [{'id': group.conversation_id, 'name': group.name} for group in db.scalars(select(GroupInfo)
        .where(GroupInfo.conversation_id.not_in(select(SavedConversation.conversation_id)))
        .where(func.lower(GroupInfo.name).contains(q.strip().lower(), autoescape=True)).order_by(GroupInfo.name, GroupInfo.conversation_id).limit(50))]
    save_audit(db, request, 200)
    return result


@admin_router.post('', status_code=201, dependencies=[Depends(require_admin_write)])
def create_department(request: Request, db: Db, fields: DepartmentFields):
    position, count = db.execute(select(func.max(Department.position), func.count())).one()
    if count >= 500:
        raise HTTPException(409, 'Department limit reached')
    department = Department(**fields.model_dump(), position=0 if position is None else position + 1)
    db.add(department)
    db.flush()
    result = department_metadata(department)
    save_audit(db, request, 201)
    return result


@admin_router.put('/order', status_code=204, dependencies=[Depends(require_admin_write)])
def order_departments(request: Request, tasks: BackgroundTasks, db: Db, fields: Ordering):
    reorder(db.scalars(select(Department)), fields.ids)
    members = db.scalars(select(DepartmentMember.user_id).distinct()).all()
    save_audit(db, request, 204)
    invalidate(request, tasks, members)


@admin_router.get('/{department_id}', dependencies=[Depends(require_admin)])
def get_department(request: Request, db: Db, department_id: UUID):
    department = department_or_404(db, department_id)
    groups = [{'id': group.conversation_id, 'name': group.name} for group in db.scalars(select(GroupInfo)
        .join(DepartmentGroup, DepartmentGroup.conversation_id == GroupInfo.conversation_id)
        .where(DepartmentGroup.department_id == department_id).order_by(GroupInfo.name, GroupInfo.conversation_id))]
    result = {**department_metadata(department), 'members': roster(db, department_id), 'groups': groups}
    save_audit(db, request, 200)
    return result


@admin_router.put('/{department_id}', status_code=204, dependencies=[Depends(require_admin_write)])
def edit_department(request: Request, tasks: BackgroundTasks, db: Db, department_id: UUID, fields: DepartmentFields):
    department = department_or_404(db, department_id)
    members = linked_people(db, department_id)
    for key, value in fields.model_dump().items():
        setattr(department, key, value)
    save_audit(db, request, 204)
    invalidate(request, tasks, members)


@admin_router.put('/{department_id}/members/{user_id}', status_code=204, dependencies=[Depends(require_admin_write)])
@admin_router.delete('/{department_id}/members/{user_id}', status_code=204, dependencies=[Depends(require_admin_write)])
def change_department_member(request: Request, tasks: BackgroundTasks, db: Db, department_id: UUID,
                             user_id: UUID, fields: MemberRole | None = None):
    department_or_404(db, department_id)
    request.state.audit_target = user_id
    membership = db.get(DepartmentMember, (department_id, user_id))
    if request.method == 'PUT':
        if fields is None:
            raise HTTPException(422, 'Department role required')
        user = db.get(User, user_id)
        if user is None or not user.is_active:
            raise HTTPException(404, 'Active employee not found')
        if membership is None:
            db.add(DepartmentMember(department_id=department_id, user_id=user_id, role=fields.role))
        else:
            membership.role = fields.role
    elif membership is not None:
        db.delete(membership)
    save_audit(db, request, 204)
    invalidate(request, tasks, [user_id])


@admin_router.put('/{department_id}/groups/{conversation_id}', status_code=204, dependencies=[Depends(require_admin_write)])
@admin_router.delete('/{department_id}/groups/{conversation_id}', status_code=204, dependencies=[Depends(require_admin_write)])
def change_department_group(request: Request, tasks: BackgroundTasks, db: Db, department_id: UUID, conversation_id: UUID):
    department_or_404(db, department_id)
    members = linked_people(db, department_id)
    link = db.get(DepartmentGroup, (department_id, conversation_id))
    if request.method == 'PUT':
        if db.get(GroupInfo, conversation_id) is None or db.scalar(select(SavedConversation.user_id)
                .where(SavedConversation.conversation_id == conversation_id)) is not None:
            raise HTTPException(404, 'Group not found')
        if link is None:
            db.add(DepartmentGroup(department_id=department_id, conversation_id=conversation_id))
    elif link is not None:
        db.delete(link)
    save_audit(db, request, 204)
    invalidate(request, tasks, members)
