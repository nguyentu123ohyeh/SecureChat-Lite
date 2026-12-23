import asyncio
import logging
from contextlib import asynccontextmanager
from dataclasses import dataclass, field
from datetime import datetime
from threading import Lock
from time import monotonic
from uuid import UUID

from anyio import from_thread
from fastapi import WebSocket
from pydantic import ValidationError
from sqlalchemy import or_, select
from sqlalchemy.exc import SQLAlchemyError
from starlette.concurrency import run_in_threadpool
from starlette.websockets import WebSocketDisconnect

from app.core.security import COOKIE_NAME
from app.models.chat import Conversation, ConversationMember, GroupInfo, Message
from app.models.messaging import ConversationPreference, PinnedMessage
from app.schemas.chat import TypingEvent
from app.services.auth import session_user
from app.services.chat import in_membership_period, membership, not_hidden

logger = logging.getLogger(__name__)
SESSION_CHECK_INTERVAL = 3
MAX_EVENT_BYTES = 1024
MAX_SOCKETS_PER_USER = 8


@dataclass(eq=False)
class ClientSocket:
    socket: WebSocket = field(repr=False)
    user_id: UUID
    write_lock: asyncio.Lock = field(default_factory=asyncio.Lock)


class ChatHub:
    def __init__(self, session_factory, web_push=None):
        self.session_factory = session_factory
        self.web_push = web_push
        self.clients: dict[UUID, set[ClientSocket]] = {}
        self._access_lock = Lock()
        self._access_revision = 0

    @asynccontextmanager
    async def authorization_boundary(self):
        while not self._access_lock.acquire(blocking=False):
            await asyncio.sleep(0.001)
        try:
            yield
        finally:
            self._access_lock.release()

    def commit_access_change(self, db) -> None:
        # The writer already holds the DB write lock. Do not read the DB inside this boundary.
        async def commit():
            async with self.authorization_boundary():
                await asyncio.to_thread(db.commit)
                self._access_revision += 1

        from_thread.run(commit)

    async def send_authorized(self, authorize, send, chunk: bytes) -> bool:
        while True:
            revision = self._access_revision
            allowed = await run_in_threadpool(authorize)
            async with self.authorization_boundary():
                if revision != self._access_revision:
                    continue
                if allowed:
                    await asyncio.wait_for(send({"type": "http.response.body", "body": chunk, "more_body": True}), timeout=3)
                return allowed

    def resolve_user(self, socket: WebSocket) -> UUID | None:
        with self.session_factory() as db:
            user = session_user(db, socket.cookies.get(COOKIE_NAME))
            return user.id if user else None

    def _typing_user(self, socket: WebSocket, conversation_id: UUID) -> tuple[UUID, str | None] | None:
        with self.session_factory() as db:
            user = session_user(db, socket.cookies.get(COOKIE_NAME))
            if user is None or not membership(db, conversation_id, user.id):
                return None
            label = user.display_name if db.get(GroupInfo, conversation_id) else None
            return user.id, label

    def _delivery_access(
        self, client: ClientSocket, conversation_id: UUID | None, created_at: datetime | None,
        source: WebSocket | None = None,
    ) -> tuple[bool, bool]:
        with self.session_factory() as db:
            user = session_user(db, client.socket.cookies.get(COOKIE_NAME))
            if user is None or user.id != client.user_id:
                return False, False
            if conversation_id is None:
                return True, True
            member = membership(db, conversation_id, user.id)
            allowed = member is not None and (
                created_at is None or member.joined_at <= created_at or db.get(GroupInfo, conversation_id) is None
            )
            if allowed and source is not None:
                author = session_user(db, source.cookies.get(COOKIE_NAME))
                allowed = author is not None and membership(db, conversation_id, author.id) is not None
            return True, allowed

    def _message_delivery_allowed(self, user_id: UUID, conversation_id: UUID, event: dict) -> bool:
        payload = event.get("message")
        identifier = event.get("message_id") or (payload and payload.get("id"))
        if not identifier:
            return True
        with self.session_factory() as db:
            query = select(Message.id).join(Conversation, Conversation.id == Message.conversation_id).where(
                Message.id == UUID(identifier), Message.conversation_id == conversation_id,
                or_(Conversation.type == "direct", in_membership_period(conversation_id, user_id, Message.created_at)),
            )
            if payload:
                query = query.where(Message.deleted_at.is_(None), not_hidden(Message.id, user_id))
                if payload.get("edited_at") is None:
                    query = query.where(Message.edited_at.is_(None))
            if event['type'] == 'pin.notification':
                preference = db.get(ConversationPreference, (user_id, conversation_id))
                if (preference and preference.notifications_muted) or not db.get(PinnedMessage, UUID(identifier)):
                    return False
                query = query.where(Message.deleted_at.is_(None), not_hidden(Message.id, user_id))
            return db.scalar(query) is not None

    def remove(self, client: ClientSocket) -> None:
        sockets = self.clients.get(client.user_id)
        if sockets is not None:
            sockets.discard(client)
            if not sockets:
                self.clients.pop(client.user_id)

    async def close(self, client: ClientSocket, code: int) -> None:
        self.remove(client)
        async with client.write_lock:
            try:
                await asyncio.wait_for(client.socket.close(code=code), timeout=2)
            except (RuntimeError, OSError, WebSocketDisconnect, TimeoutError):
                pass

    def _audience(self, conversation_id: UUID, only: UUID | None, exclude: UUID | None) -> list[UUID]:
        with self.session_factory() as db:
            query = select(ConversationMember.user_id).where(
                ConversationMember.conversation_id == conversation_id, ConversationMember.left_at.is_(None),
            )
            if only is not None:
                query = query.where(ConversationMember.user_id == only)
            if exclude is not None:
                query = query.where(ConversationMember.user_id != exclude)
            return list(db.scalars(query))

    async def _deliver(
        self, client: ClientSocket, conversation_id: UUID | None, event: dict, created_at: datetime | None = None,
        source: WebSocket | None = None,
    ) -> None:
        try:
            async with client.write_lock:
                while True:
                    revision = self._access_revision
                    session_valid, allowed = await run_in_threadpool(
                        self._delivery_access, client, conversation_id, created_at, source,
                    )
                    if allowed and conversation_id is not None and ("message" in event or "message_id" in event):
                        allowed = await run_in_threadpool(self._message_delivery_allowed, client.user_id, conversation_id, event)
                    async with self.authorization_boundary():
                        if revision != self._access_revision:
                            continue
                        if session_valid:
                            if allowed:
                                await asyncio.wait_for(client.socket.send_json(event), timeout=2)
                            return
                        break
            await self.close(client, 1008)
        except (RuntimeError, OSError, WebSocketDisconnect, TimeoutError):
            await self.close(client, 1011)
        except SQLAlchemyError:
            logger.warning("Chat WebSocket authorization unavailable")
            await self.close(client, 1011)

    async def publish(
        self, conversation_id: UUID, event_type: str, *, only: UUID | None = None,
        exclude: UUID | None = None, created_at: datetime | None = None, source: WebSocket | None = None, **payload,
    ) -> None:
        if not self.clients:
            return
        try:
            audience = await run_in_threadpool(self._audience, conversation_id, only, exclude)
            recipients = [client for user_id in audience for client in self.clients.get(user_id, ())]
            event = {"type": event_type, "conversation_id": str(conversation_id), **payload}
            await asyncio.gather(*(self._deliver(client, conversation_id, event, created_at, source) for client in recipients))
        except SQLAlchemyError:
            logger.warning("Chat broadcast unavailable")

    async def publish_message(self, conversation_id: UUID, created_at: datetime, message: dict) -> None:
        await self.publish(conversation_id, "message.new", created_at=created_at, message=message)
        await self.publish(conversation_id, "conversation.updated")
        if self.web_push:
            self.web_push.enqueue(conversation_id, UUID(message["id"]))

    async def push_activity(self, conversation_id, message_id, kind, only, actor_id) -> None:
        if self.web_push:
            self.web_push.enqueue(conversation_id, message_id, kind, only, actor_id)

    async def invalidate_conversations(self, user_id: UUID) -> None:
        sockets = tuple(self.clients.get(user_id, ()))
        event = {"type": "conversations.invalidated"}
        await asyncio.gather(*(self._deliver(client, None, event) for client in sockets))

    async def notify_login_request(self, user_id: UUID) -> None:
        sockets = tuple(self.clients.get(user_id, ()))
        await asyncio.gather(*(self._deliver(client, None, {'type': 'login.notice'}) for client in sockets))

    async def connect(self, socket: WebSocket) -> None:
        origins = socket.headers.getlist("origin")
        if len(origins) != 1 or origins[0] not in socket.app.state.settings.web_origins:
            await socket.close(code=1008)
            return
        while True:
            revision = self._access_revision
            try:
                user_id = await run_in_threadpool(self.resolve_user, socket)
            except SQLAlchemyError:
                await socket.close(code=1011)
                return
            async with self.authorization_boundary():
                if revision != self._access_revision:
                    continue
                if user_id is not None and len(self.clients.get(user_id, ())) < MAX_SOCKETS_PER_USER:
                    await asyncio.wait_for(socket.accept(), timeout=2)
                    client = ClientSocket(socket, user_id)
                    self.clients.setdefault(user_id, set()).add(client)
                    break
            await socket.close(code=1008)
            return
        next_check = monotonic() + SESSION_CHECK_INTERVAL
        next_typing = 0.0
        next_ping = 0.0
        active_typing: UUID | None = None
        try:
            while True:
                if monotonic() >= next_check:
                    if await run_in_threadpool(self.resolve_user, socket) != user_id:
                        await self.close(client, 1008)
                        return
                    next_check = monotonic() + SESSION_CHECK_INTERVAL
                try:
                    frame = await asyncio.wait_for(socket.receive(), timeout=max(0, next_check - monotonic()))
                except TimeoutError:
                    continue
                if frame["type"] == "websocket.disconnect":
                    return
                raw = frame.get("text")
                if raw is None or len(raw.encode("utf-8")) > MAX_EVENT_BYTES:
                    await self.close(client, 1009)
                    return
                if raw == '{"type":"ping"}':
                    if monotonic() >= next_ping:
                        next_ping = monotonic() + 2
                        await self._deliver(client, None, {"type": "pong"})
                    continue
                try:
                    event = TypingEvent.model_validate_json(raw)
                except ValidationError:
                    continue
                if event.type == "typing.start":
                    if monotonic() < next_typing:
                        continue
                    next_typing = monotonic() + 0.15
                elif active_typing != event.conversation_id:
                    continue
                typist = await run_in_threadpool(self._typing_user, socket, event.conversation_id)
                if typist and typist[0] == user_id:
                    active_typing = event.conversation_id if event.type == "typing.start" else None
                    payload = {"user_id": str(user_id)}
                    if typist[1] is not None:
                        payload["display_name"] = typist[1]
                    await self.publish(event.conversation_id, event.type, exclude=user_id, source=socket, **payload)
        except (RuntimeError, OSError, WebSocketDisconnect):
            pass
        except SQLAlchemyError:
            logger.warning("Chat WebSocket unavailable")
            await self.close(client, 1011)
        finally:
            self.remove(client)
