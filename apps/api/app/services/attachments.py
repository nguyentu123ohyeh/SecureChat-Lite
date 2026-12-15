import logging
from collections.abc import Callable
from contextlib import ExitStack
from datetime import datetime
from uuid import UUID

from fastapi import HTTPException
from sqlalchemy import or_, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, sessionmaker

from app.db.account_lock import lock_account_writes
from app.core.encryption import open_message
from app.models.account import User
from app.models.attachment import Attachment
from app.models.chat import Conversation, ConversationMember, Message
from app.schemas.chat import MessageResponse, NewAttachmentMessage
from app.services import chat
from app.services.auth import session_user
from app.services.file_types import CheckedFile
from app.services.storage import ObjectStorage, new_storage_key
from app.services.upload_form import UploadedPart

logger = logging.getLogger(__name__)


def require_actor(db: Session, token: str | None) -> User:
    actor = session_user(db, token)
    if actor is None:
        raise HTTPException(status_code=401, detail="Authentication required")
    return actor


def check_retry(storage: ObjectStorage, message: Message, files: list[CheckedFile]) -> None:
    existing = [(file.original_filename, file.mime_type, file.file_size, file.sha256) for file in message.attachments]
    requested = [(file.name, file.mime_type, file.part.size, file.part.sha256) for file in files]
    if existing != requested:
        raise HTTPException(status_code=409, detail="Message key already used")
    if any(file.deleted_at is None and not storage.publish(file.storage_key) for file in message.attachments):
        raise HTTPException(status_code=410, detail="Attachment no longer available")


def persist_upload(
    session_factory: sessionmaker[Session], storage: ObjectStorage, token: str | None,
    conversation_id: UUID, fields: NewAttachmentMessage, files: list[CheckedFile], *, scanned_at: datetime | None = None,
    authorize: Callable[[Session, User], None] | None = None, forwarded: bool = False,
) -> tuple[MessageResponse, bool]:
    with session_factory() as db:
        actor = require_actor(db, token)
        if authorize:
            authorize(db, actor)
        existing = chat.previous_message(
            db, conversation_id, actor.id, fields.content, fields.client_id, with_files=True,
            reply_to_id=fields.reply_to_id, forwarded=forwarded,
        )
        if existing is not None:
            check_retry(storage, existing, files)
            return chat.message_response(db, existing, actor), False

    storage_keys = []
    commit_attempted = False
    committed = False
    try:
        for file in files:
            key = new_storage_key()
            stored = storage.stage(key, file.part.stream, content_type=file.mime_type)
            storage_keys.append(key)
            if stored.size != file.part.size or stored.sha256 != file.part.sha256:
                raise HTTPException(status_code=503, detail="Attachment storage verification failed")

        with session_factory() as db:
            lock_account_writes(db)
            actor = require_actor(db, token)
            if authorize:
                authorize(db, actor)
            message, created = chat.write_message(
                db, conversation_id, actor.id, fields.content, fields.client_id, with_files=True,
                reply_to_id=fields.reply_to_id, forwarded=forwarded,
            )
            if not created:
                check_retry(storage, message, files)
                return chat.message_response(db, message, actor), False
            message.attachments = [
                Attachment(
                    conversation_id=conversation_id, uploader_id=actor.id, position=position,
                    original_filename=file.name, storage_key=key, mime_type=file.mime_type,
                    file_extension=file.extension, file_size=file.part.size, sha256=file.part.sha256,
                    created_at=message.created_at, scanned_at=scanned_at,
                )
                for position, (file, key) in enumerate(zip(files, storage_keys, strict=True))
            ]
            db.flush()
            response = chat.message_response(db, message, actor)
            # A failed commit can have an ambiguous result. Recovery consults the durable DB reference.
            commit_attempted = True
            db.commit()
            committed = True
        for key in storage_keys:
            if not storage.publish(key):
                raise OSError('Committed attachment could not be published')
        return response, True
    finally:
        if not committed:
            unreferenced = set(storage_keys)
            if commit_attempted:
                try:
                    with session_factory() as recovery:
                        referenced = recovery.scalars(select(Attachment.storage_key).where(
                            Attachment.storage_key.in_(storage_keys),
                        ))
                        unreferenced.difference_update(referenced)
                except SQLAlchemyError:
                    # Leave ambiguous state for exclusive startup recovery when the DB is available.
                    unreferenced.clear()
            for key in unreferenced:
                try:
                    storage.discard_pending(key)
                except OSError:
                    logger.warning("Failed to clean up an uncommitted attachment")


def accessible_attachment(db: Session, attachment_id: UUID, actor_id: UUID) -> tuple[Attachment, Message]:
    result = db.execute(
        select(Attachment, Message)
        .join(Message, (Message.id == Attachment.message_id)
              & (Message.conversation_id == Attachment.conversation_id) & (Message.sender_id == Attachment.uploader_id))
        .join(Conversation, Conversation.id == Message.conversation_id)
        .join(ConversationMember, ConversationMember.conversation_id == Conversation.id)
        .where(
            Attachment.id == attachment_id, Message.deleted_at.is_(None),
            ConversationMember.user_id == actor_id, ConversationMember.left_at.is_(None),
            chat.not_hidden(Message.id, actor_id),
            or_(Conversation.type == "direct", chat.in_membership_period(Message.conversation_id, actor_id, Message.created_at)),
        )
    ).one_or_none()
    if result is None:
        raise HTTPException(status_code=404, detail="Attachment not found")
    return result._tuple()


def ensure_available(storage: ObjectStorage, attachment: Attachment) -> None:
    try:
        available = attachment.deleted_at is None and storage.publish(attachment.storage_key)
    except ValueError:
        available = False
    except OSError:
        raise HTTPException(status_code=503, detail="Attachment storage unavailable") from None
    if not available:
        raise HTTPException(status_code=410, detail="Attachment no longer available")


def forward_message(
    factory: sessionmaker[Session], storage: ObjectStorage, token: str | None,
    source_id: UUID, message_id: UUID, target_id: UUID, client_id: UUID, *, requires_scan: bool,
) -> tuple[MessageResponse, bool]:
    def read_source(db: Session, actor: User):
        chat.require_member(db, target_id, actor.id)
        return chat.ordinary_message(db, chat.require_visible(db, chat.require_member(db, source_id, actor.id), message_id))

    def files_from(message: Message) -> list[Attachment]:
        return [file for file in message.attachments if file.deleted_at is None]

    with factory() as db:
        actor = require_actor(db, token)
        source = read_source(db, actor)
        content = open_message(db.info['data_keys'], source.id, source_id, source.content)
        ciphertext = source.content
        files = files_from(source)
        source_files = [file.id for file in files]
        if requires_scan and any(file.scanned_at is None for file in files):
            raise HTTPException(status_code=423, detail="Attachment requires a clean security scan")
        if not (content or files):
            raise HTTPException(status_code=410, detail="Message content is no longer available")

    def check_source(db: Session, actor: User) -> None:
        item = read_source(db, actor)
        if item.content != ciphertext or [file.id for file in files_from(item)] != source_files:
            raise HTTPException(status_code=409, detail="Source message changed")

    if not files:
        with factory() as db:
            lock_account_writes(db)
            actor = require_actor(db, token)
            check_source(db, actor)
            message, created = chat.write_message(db, target_id, actor.id, content, client_id, forwarded=True)
            result = chat.message_response(db, message, actor)
            db.commit()
            return result, created

    with ExitStack() as stack:
        copies = []
        for file in files:
            ensure_available(storage, file)
            stream = stack.enter_context(storage.open(file.storage_key))
            copies.append(CheckedFile(
                UploadedPart(file.original_filename, file.mime_type, stream, file.file_size, file.sha256),
                file.original_filename, file.file_extension, file.mime_type,
            ))
        scan_dates = [file.scanned_at for file in files if file.scanned_at is not None]
        return persist_upload(
            factory, storage, token, target_id, NewAttachmentMessage(content=content, client_id=client_id), copies,
            scanned_at=min(scan_dates) if len(scan_dates) == len(files) else None,
            authorize=check_source, forwarded=True,
        )
