import json
import logging
import re
from contextlib import AbstractContextManager
from typing import BinaryIO
from urllib.parse import quote
from time import perf_counter
from uuid import UUID

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request
from fastapi.responses import StreamingResponse
from pydantic import ValidationError
from sqlalchemy.exc import SQLAlchemyError
from starlette.concurrency import run_in_threadpool
from starlette.types import Receive, Scope, Send

from app.api.auth import Db, check_origin
from app.api.chat import ChatUser, ChatWriter
from app.core.security import COOKIE_NAME
from app.db.base import utc_now
from app.schemas.attachments import AttachmentResponse
from app.schemas.chat import ForwardMessage, MessageResponse, NewAttachmentMessage
from app.services import attachments, chat
from app.services.file_types import FILE_TYPES, IMAGE_TYPES, CheckedFile, check_file
from app.services.scanner import AttachmentScanner, RejectedAttachment, ScannerUnavailable
from app.services.storage import CHUNK_SIZE
from app.services.upload_form import parse_upload

router = APIRouter(tags=["attachments"])
logger = logging.getLogger('uvicorn.error')


def check_upload_membership(conversation_id: UUID, db: Db, actor: ChatUser) -> None:
    chat.require_member(db, conversation_id, actor.id)
    db.rollback()


def scan_files(scanner: AttachmentScanner, files: list[CheckedFile]) -> None:
    for file in files:
        stream = file.part.stream
        try:
            scanner.scan(stream)
        finally:
            stream.seek(0)


@router.get("/attachments/limits")
def attachment_limits(request: Request, _actor: ChatUser):
    settings = request.app.state.settings
    return {
        "max_file_size": settings.max_upload_bytes,
        "max_files": settings.max_upload_files,
        "extensions": list(FILE_TYPES),
    }


@router.post(
    "/conversations/{conversation_id}/attachments", response_model=MessageResponse, status_code=201,
    dependencies=[Depends(check_origin), Depends(check_upload_membership)],
    openapi_extra={"requestBody": {"required": True, "content": {"multipart/form-data": {"schema": {
        "type": "object", "required": ["files"], "properties": {
            "files": {"type": "array", "items": {"type": "string", "format": "binary"}},
            "client_id": {"type": "string", "format": "uuid"},
            "content": {"type": "string", "description": "Optional caption"},
        },
    }}}}},
)
async def upload(request: Request, tasks: BackgroundTasks, conversation_id: UUID):
    state = request.app.state
    settings = state.settings
    started = perf_counter()
    if state.upload_slots.locked():
        raise HTTPException(status_code=429, detail="Too many active uploads", headers={"Retry-After": "1"})
    try:
        async with state.upload_slots:
            async with parse_upload(
                request, settings.max_upload_bytes, settings.max_upload_files,
                timeout_seconds=settings.upload_receive_timeout_seconds,
            ) as form:
                received = perf_counter()
                digest_field = form.fields.pop('sha256', None)
                if digest_field is not None:
                    try:
                        expected = json.loads(digest_field)
                    except ValueError:
                        raise HTTPException(status_code=422, detail="Invalid attachment checksums") from None
                    if expected != [part.sha256 for part in form.files]:
                        raise HTTPException(status_code=422, detail="Attachment checksum mismatch")
                fields = NewAttachmentMessage.model_validate(form.fields)
                files = await run_in_threadpool(lambda: [check_file(part) for part in form.files])
                validated = perf_counter()
                scanned_at = None
                if state.attachment_scanner is not None:
                    await run_in_threadpool(scan_files, state.attachment_scanner, files)
                    scanned_at = utc_now()
                scanned = perf_counter()
                message, created = await run_in_threadpool(
                    attachments.persist_upload, state.session_factory, state.storage, request.cookies.get(COOKIE_NAME),
                    conversation_id, fields, files, scanned_at=scanned_at,
                )
    except RejectedAttachment:
        raise HTTPException(status_code=422, detail="Attachment rejected by security scan") from None
    except ScannerUnavailable:
        raise HTTPException(status_code=503, detail="Attachment security scan unavailable") from None
    except ValidationError:
        raise HTTPException(status_code=422, detail="Invalid attachment message fields") from None
    except (OSError, SQLAlchemyError):
        raise HTTPException(status_code=503, detail="Could not store attachment") from None
    if created:
        tasks.add_task(state.chat_hub.publish_message, conversation_id, message.created_at,
                       message.model_dump(mode="json") | {"reply": None})
    finished = perf_counter()
    if finished - started >= 1:
        logger.info('Slow attachment stages ms receive=%d validate=%d scan=%d store=%d',
                    (received-started)*1000, (validated-received)*1000, (scanned-validated)*1000, (finished-scanned)*1000)
    return message


@router.post("/conversations/{conversation_id}/messages/{message_id}/forward",
             response_model=MessageResponse, status_code=201, dependencies=[Depends(check_origin)])
def forward(request: Request, tasks: BackgroundTasks, db: Db, actor: ChatUser,
            conversation_id: UUID, message_id: UUID, fields: ForwardMessage):
    state = request.app.state
    db.rollback()
    try:
        result, created = attachments.forward_message(
            state.session_factory, state.storage, request.cookies.get(COOKIE_NAME),
            conversation_id, message_id, fields.conversation_id, fields.client_id,
            requires_scan=state.attachment_scanner is not None,
        )
    except (OSError, SQLAlchemyError):
        raise HTTPException(status_code=503, detail="Could not forward message") from None
    if created:
        tasks.add_task(state.chat_hub.publish_message, fields.conversation_id, result.created_at, result.model_dump(mode="json"))
    return result


@router.get("/attachments/{attachment_id}", response_model=AttachmentResponse)
def get_metadata(request: Request, db: Db, actor: ChatUser, attachment_id: UUID):
    file, _ = attachments.accessible_attachment(db, attachment_id, actor.id)
    attachments.ensure_available(request.app.state.storage, file)
    return file


class PrivateStream(StreamingResponse):
    def __init__(self, stream: BinaryIO, manager: AbstractContextManager[BinaryIO], hub, authorize,
                 start: int = 0, length: int | None = None, **kwargs):
        self.manager = manager
        self.hub = hub
        self.authorize = authorize
        def chunks():
            remaining = length
            offset = start
            while offset:
                block = stream.read(min(offset, 4 * CHUNK_SIZE))
                if not block:
                    return
                offset -= len(block)
            while remaining is None or remaining:
                block = stream.read(4 * CHUNK_SIZE if remaining is None else min(remaining, 4 * CHUNK_SIZE))
                if not block:
                    return
                if remaining is not None:
                    remaining -= len(block)
                yield block

        super().__init__(chunks(), **kwargs)

    async def stream_response(self, send: Send) -> None:
        await send({"type": "http.response.start", "status": self.status_code, "headers": self.raw_headers})
        async for chunk in self.body_iterator:
            if not await self.hub.send_authorized(self.authorize, send, chunk):
                break
        await send({"type": "http.response.body", "body": b"", "more_body": False})

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        try:
            await super().__call__(scope, receive, send)
        finally:
            self.manager.__exit__(None, None, None)


def video_range(value: str, total: int) -> tuple[int, int]:
    match = re.fullmatch(r"bytes=(\d{0,18})-(\d{0,18})", value)
    if match:
        first, last = match.groups()
        if first:
            start, end = int(first), min(int(last), total - 1) if last else total - 1
        else:
            start, end = max(0, total - int(last or 0)), total - 1
        if 0 <= start <= end < total:
            return start, end
    raise HTTPException(416, "Invalid video range", headers={"Content-Range": f"bytes */{total}"})


@router.get("/attachments/{attachment_id}/download")
@router.get("/attachments/{attachment_id}/preview")
def stream_attachment(request: Request, db: Db, actor: ChatUser, attachment_id: UUID):
    file, _ = attachments.accessible_attachment(db, attachment_id, actor.id)
    storage = request.app.state.storage
    attachments.ensure_available(storage, file)
    if request.app.state.attachment_scanner is not None and file.scanned_at is None:
        raise HTTPException(status_code=423, detail="Attachment requires a clean security scan")
    preview = request.url.path.rstrip("/").endswith("/preview")
    video = preview and file.mime_type == "video/mp4" and file.file_extension == "mp4"
    if preview and not video and file.file_extension not in IMAGE_TYPES:
        raise HTTPException(status_code=415, detail="Unsupported preview type")
    disposition = "inline" if preview else "attachment"
    headers = {
        "Content-Disposition": (
            f'{disposition}; filename="attachment.{file.file_extension}"; '
            f"filename*=UTF-8''{quote(file.original_filename, safe='')}"
        ),
        "X-Content-SHA256": file.sha256,
        "Cache-Control": "private, no-store",
        "X-Content-Type-Options": "nosniff",
        "Content-Security-Policy": "default-src 'none'; sandbox",
    }
    status = 200
    start = 0
    length = None
    if video:
        total = file.file_size
        headers["Accept-Ranges"] = "bytes"
        headers["Content-Length"] = str(total)
        if requested := request.headers.get("range"):
            start, end = video_range(requested, total)
            length = end - start + 1
            headers.update({"Content-Range": f"bytes {start}-{end}/{total}", "Content-Length": str(length)})
            status = 206
    key, mime_type = file.storage_key, file.mime_type
    db.rollback()
    stream_context = storage.open(key)
    try:
        stream = stream_context.__enter__()
    except FileNotFoundError:
        raise HTTPException(status_code=410, detail="Attachment no longer available") from None
    except OSError:
        raise HTTPException(status_code=503, detail="Attachment storage unavailable") from None
    token = request.cookies.get(COOKIE_NAME)
    factory = request.app.state.session_factory
    requires_scan = request.app.state.attachment_scanner is not None

    def still_allowed() -> bool:
        with factory() as access_db:
            try:
                user = attachments.require_actor(access_db, token)
                current, _ = attachments.accessible_attachment(access_db, attachment_id, user.id)
            except HTTPException:
                return False
            return current.deleted_at is None and (not requires_scan or current.scanned_at is not None)

    return PrivateStream(stream, stream_context, request.app.state.chat_hub, still_allowed,
                         start=start, length=length, media_type=mime_type, headers=headers, status_code=status)


@router.delete("/attachments/{attachment_id}", status_code=204)
def delete_attachment(request: Request, tasks: BackgroundTasks, db: Db, actor: ChatWriter, attachment_id: UUID) -> None:
    file, message = attachments.accessible_attachment(db, attachment_id, actor.id)
    if file.uploader_id != actor.id:
        raise HTTPException(status_code=403, detail="Only the uploader can remove this attachment")
    if file.deleted_at is not None:
        return
    file.deleted_at = utc_now()
    response = chat.message_response(db, message, actor)
    request.app.state.chat_hub.commit_access_change(db)
    tasks.add_task(
        request.app.state.chat_hub.publish, message.conversation_id, "message.updated",
        created_at=message.created_at, message=response.model_dump(mode="json") | {"reply": None},
    )
    tasks.add_task(request.app.state.chat_hub.publish, message.conversation_id, "conversation.updated")
