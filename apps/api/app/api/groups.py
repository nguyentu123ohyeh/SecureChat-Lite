import base64
import re
from io import BytesIO
from urllib.parse import urlsplit
from uuid import UUID

from fastapi import APIRouter, BackgroundTasks, HTTPException, Request, Response
from PIL import Image, ImageOps, UnidentifiedImageError
from pydantic import HttpUrl

from app.api.auth import Db
from app.api.chat import ChatUser, ChatWriter, require_chat_writer
from app.core.encryption import AVATAR_CONTEXT, open_message, seal_message
from app.db.base import utc_now
from app.models.account import User
from app.models.chat import Conversation
from starlette.concurrency import run_in_threadpool
from app.schemas.chat import GroupSummary
from app.schemas.groups import AddMember, ChangeMemberRole, GroupResponse, NewGroup, UpdateGroup
from app.services import chat, groups, messaging

router = APIRouter(prefix="/groups", tags=["groups"])


def prepare_avatar(data: bytes) -> str:
    try:
        with Image.open(BytesIO(data), formats=('PNG', 'JPEG', 'WEBP')) as image:
            if image.width * image.height > 16_000_000 or getattr(image, 'is_animated', False):
                raise ValueError
            image = ImageOps.exif_transpose(image)
            image.thumbnail((384, 384))
            clean = Image.new('RGB', image.size, (255, 255, 255))
            pixels = image.convert('RGBA')
            clean.paste(pixels, mask=pixels.getchannel('A'))
            output = BytesIO()
            clean.save(output, format='JPEG', quality=88, optimize=True)
            return base64.b64encode(output.getvalue()).decode('ascii')
    except (UnidentifiedImageError, Image.DecompressionBombError, OSError, SyntaxError, ValueError):
        raise HTTPException(status_code=415, detail="Invalid avatar image") from None


@router.get('/{group_id}/avatar')
def get_avatar(db: Db, actor: ChatUser, group_id: UUID):
    info, _ = groups.group_access(db, group_id, actor.id)
    if not info.avatar_ciphertext:
        raise HTTPException(status_code=404, detail="Avatar not found")
    encoded = open_message(db.info['data_keys'], group_id, AVATAR_CONTEXT, info.avatar_ciphertext)
    return Response(base64.b64decode(encoded), media_type='image/jpeg', headers={
        'Cache-Control': 'private, no-store', 'X-Content-Type-Options': 'nosniff',
    })


@router.post('/{group_id}/avatar', response_model=GroupResponse)
async def upload_avatar(request: Request, tasks: BackgroundTasks, db: Db, actor: ChatUser, group_id: UUID):
    _, member = groups.group_access(db, group_id, actor.id)
    groups.require_role(member, 'owner')
    data = await request.body()

    def save():
        prepared = prepare_avatar(data)
        writer = require_chat_writer(request, db)
        info, membership = groups.group_access(db, group_id, writer.id)
        groups.require_role(membership, 'owner')
        if info.avatar_ciphertext and open_message(db.info['data_keys'], group_id, AVATAR_CONTEXT,
                                                    info.avatar_ciphertext) == prepared:
            return groups.get_group(db, group_id, writer.id), False
        info.avatar_ciphertext = seal_message(db.info['data_keys'], group_id, AVATAR_CONTEXT, prepared)
        info.avatar_url = None
        info.updated_at = chat.advance_conversation(db.get(Conversation, group_id), utc_now())
        messaging.activity(db, group_id, writer.id, 'avatar', f'{writer.display_name} đã đổi ảnh đại diện nhóm.')
        result = groups.get_group(db, group_id, writer.id)
        db.commit()
        return result, True

    result, changed = await run_in_threadpool(save)
    if changed:
        notify(request, tasks, group_id, 'group.updated')
    return result


def require_local_avatar(request: Request, avatar: HttpUrl | None) -> None:
    if avatar is None:
        return
    url = urlsplit(str(avatar))
    if (
        f"{url.scheme}://{url.netloc}" not in request.app.state.settings.web_origins
        or avatar.username is not None or avatar.password is not None or avatar.query is not None or avatar.fragment is not None
        or not re.fullmatch(r"/assets/[a-zA-Z0-9_-]+\.(?:png|jpe?g|webp)", avatar.path or "", re.IGNORECASE)
    ):
        raise HTTPException(status_code=422, detail="Group avatar must use a local raster asset")


def notify(request: Request, tasks: BackgroundTasks, group_id: UUID, event: str) -> None:
    tasks.add_task(request.app.state.chat_hub.publish, group_id, event)


@router.post("", response_model=GroupResponse, status_code=201)
def create_group(request: Request, tasks: BackgroundTasks, db: Db, actor: ChatWriter, fields: NewGroup):
    require_local_avatar(request, fields.avatar_url)
    group_id = groups.create_group(db, actor.id, fields)
    event = messaging.activity(db, group_id, actor.id, 'created', f'{actor.display_name} đã tạo nhóm.')
    invited = set(fields.member_ids) - {actor.id}
    if invited:
        tasks.add_task(request.app.state.chat_hub.push_activity, group_id, event.id, 'invite', invited, actor.id)
    response = groups.get_group(db, group_id, actor.id)
    db.commit()
    notify(request, tasks, group_id, "group.created")
    return response


@router.get("", response_model=list[GroupSummary])
def list_groups(db: Db, actor: ChatUser):
    return groups.list_groups(db, actor.id)


@router.get("/{group_id}", response_model=GroupResponse)
def get_group(db: Db, actor: ChatUser, group_id: UUID):
    return groups.get_group(db, group_id, actor.id)


@router.patch("/{group_id}", response_model=GroupResponse)
def update_group(
    request: Request, tasks: BackgroundTasks, db: Db, actor: ChatWriter, group_id: UUID, fields: UpdateGroup,
):
    info, member = groups.group_access(db, group_id, actor.id)
    groups.require_role(member, "owner")
    require_local_avatar(request, fields.avatar_url)
    old_name, old_url, old_avatar = info.name, info.avatar_url, info.avatar_ciphertext
    changed = groups.update_group(db, info, fields)
    if info.name != old_name:
        messaging.activity(db, group_id, actor.id, 'rename', f'{actor.display_name} đã đổi tên nhóm thành {info.name}.')
    if (old_url, old_avatar) != (info.avatar_url, info.avatar_ciphertext):
        messaging.activity(db, group_id, actor.id, 'avatar', f'{actor.display_name} đã đổi ảnh đại diện nhóm.')
    response = groups.get_group(db, group_id, actor.id)
    db.commit()
    if changed:
        notify(request, tasks, group_id, "group.updated")
    return response


@router.post("/{group_id}/members", response_model=GroupResponse)
def add_member(
    request: Request, tasks: BackgroundTasks, db: Db, actor: ChatWriter, group_id: UUID, fields: AddMember,
):
    _, member = groups.group_access(db, group_id, actor.id)
    groups.require_role(member, "owner", "admin")
    changed = groups.add_member(db, group_id, fields.user_id)
    if changed:
        person = db.get(User, fields.user_id)
        event = messaging.activity(db, group_id, actor.id, 'joined', f'{actor.display_name} đã thêm {person.display_name} vào nhóm.')
        tasks.add_task(request.app.state.chat_hub.push_activity, group_id, event.id, 'invite', {person.id}, actor.id)
    response = groups.get_group(db, group_id, actor.id)
    request.app.state.chat_hub.commit_access_change(db)
    if changed:
        notify(request, tasks, group_id, "group.member_added")
    return response


@router.delete("/{group_id}/members/{user_id}", status_code=204)
def remove_member(
    request: Request, tasks: BackgroundTasks, db: Db, actor: ChatWriter, group_id: UUID, user_id: UUID,
) -> None:
    _, member = groups.group_access(db, group_id, actor.id)
    groups.require_role(member, "owner", "admin")
    target = groups.target_member(db, group_id, user_id)
    if member.role == "admin" and target.role != "member":
        raise HTTPException(status_code=403, detail="Group permission required")
    groups.end_membership(db, target)
    person = db.get(User, user_id)
    messaging.activity(db, group_id, actor.id, 'removed', f'{actor.display_name} đã xóa {person.display_name} khỏi nhóm.')
    request.app.state.chat_hub.commit_access_change(db)
    notify(request, tasks, group_id, "group.member_removed")
    tasks.add_task(request.app.state.chat_hub.invalidate_conversations, user_id)


@router.patch("/{group_id}/members/{user_id}/role", response_model=GroupResponse)
def change_role(
    request: Request, tasks: BackgroundTasks, db: Db, actor: ChatWriter,
    group_id: UUID, user_id: UUID, fields: ChangeMemberRole,
):
    _, owner = groups.group_access(db, group_id, actor.id)
    groups.require_role(owner, "owner")
    target = groups.target_member(db, group_id, user_id)
    changed = groups.change_role(db, owner, target, fields.role)
    if changed:
        person = db.get(User, user_id)
        action = {'owner': 'đã chuyển quyền sở hữu nhóm cho', 'admin': 'đã cấp quyền quản trị nhóm cho',
                  'member': 'đã thu hồi quyền quản trị nhóm của'}[fields.role]
        messaging.activity(db, group_id, actor.id, 'role', f'{actor.display_name} {action} {person.display_name}.')
    response = groups.get_group(db, group_id, actor.id)
    db.commit()
    if changed:
        notify(request, tasks, group_id, "group.member_role_updated")
    return response


@router.post("/{group_id}/leave", status_code=204)
def leave_group(request: Request, tasks: BackgroundTasks, db: Db, actor: ChatWriter, group_id: UUID) -> None:
    _, member = groups.group_access(db, group_id, actor.id)
    groups.end_membership(db, member)
    messaging.activity(db, group_id, actor.id, 'left', f'{actor.display_name} đã rời nhóm.')
    request.app.state.chat_hub.commit_access_change(db)
    notify(request, tasks, group_id, "group.member_left")
    tasks.add_task(request.app.state.chat_hub.invalidate_conversations, actor.id)
