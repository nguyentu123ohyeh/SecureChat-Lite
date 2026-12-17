import asyncio
import base64
import json
import logging
import re
from hashlib import sha256
from time import monotonic
from urllib.parse import urlsplit
from uuid import UUID, uuid4

import requests
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ec
from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field, field_validator
from py_vapid import Vapid
from pywebpush import WebPushException, webpush
from sqlalchemy import delete, func, or_, select
from sqlalchemy.exc import SQLAlchemyError

from app.core.encryption import open_message, seal_message
from app.core.keyring import ProtectionError
from app.db.base import utc_now
from app.models.account import Session, User
from app.models.chat import Conversation, ConversationMember, Message
from app.models.push import PushSubscription
from app.models.messaging import ConversationPreference, GroupActivity, Mention, PinnedMessage
from app.services.chat import in_membership_period, not_hidden

logger = logging.getLogger(__name__)


def unread_total(db, user_id: UUID) -> int:
    return db.scalar(
        select(func.count()).select_from(Message)
        .join(Conversation, Conversation.id == Message.conversation_id)
        .join(ConversationMember, ConversationMember.conversation_id == Conversation.id)
        .where(
            ConversationMember.user_id == user_id, ConversationMember.left_at.is_(None),
            Message.sender_id != user_id, Message.deleted_at.is_(None), not_hidden(Message.id, user_id),
            ~select(GroupActivity.message_id).where(GroupActivity.message_id == Message.id).exists(),
            or_(ConversationMember.last_read_at.is_(None), Message.created_at > ConversationMember.last_read_at),
            or_(Conversation.type == 'direct', in_membership_period(Conversation.id, user_id, Message.created_at)),
        )
    )


PROVIDERS = re.compile(
    r'(?:(?:[a-z0-9-]+\.)+push\.apple\.com|'
    r'fcm\.googleapis\.com|updates\.push\.services\.mozilla\.com|'
    r'(?:[a-z0-9-]+\.)+notify\.windows\.com)'
)
MAX_SUBSCRIPTIONS = 5


def valid_endpoint(value: str) -> bool:
    try:
        parts = urlsplit(value)
    except ValueError:
        return False
    return (parts.scheme == 'https' and PROVIDERS.fullmatch(parts.netloc) is not None
            and bool(parts.path.strip('/')) and not parts.fragment and value.isascii()
            and all(32 < ord(char) < 127 and char != '\\' for char in value))


def urlsafe(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).decode('ascii').rstrip('=')


class SubscriptionKeys(BaseModel):
    model_config = ConfigDict(extra='forbid')
    p256dh: str = Field(pattern=r'^[a-zA-Z0-9_-]{87}$')
    auth: str = Field(pattern=r'^[a-zA-Z0-9_-]{22}$')

    @field_validator('p256dh')
    @classmethod
    def validate_point(cls, value: str) -> str:
        ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP256R1(), base64.urlsafe_b64decode(value + '='))
        return value


class SubscriptionData(BaseModel):
    model_config = ConfigDict(extra='forbid')
    endpoint: str = Field(max_length=2048)
    keys: SubscriptionKeys

    @field_validator('endpoint')
    @classmethod
    def validate_endpoint(cls, value: str) -> str:
        if not valid_endpoint(value):
            raise ValueError('Unsupported push provider')
        return value


def subscribe(db, session: Session, data: SubscriptionData) -> None:
    db.execute(delete(PushSubscription).where(PushSubscription.session_id.in_(
        select(Session.id).where(Session.user_id == session.user_id,
                                 (Session.revoked_at.is_not(None)) | (Session.expires_at <= utc_now())),
    )))
    digest = sha256(data.endpoint.encode('ascii')).hexdigest()
    item = db.scalar(select(PushSubscription).where(PushSubscription.endpoint_hash == digest))
    if item is not None and item.session_id != session.id:
        existing = db.get(Session, item.session_id)
        if existing.user_id != session.user_id and existing.revoked_at is None and existing.expires_at > utc_now():
            raise HTTPException(409, 'Remove the existing device subscription first')
    ids = db.scalars(select(PushSubscription.id).join(Session).where(Session.user_id == session.user_id)).all()
    if len(ids) >= MAX_SUBSCRIPTIONS and (item is None or item.id not in ids):
        raise HTTPException(409, 'Device subscription limit reached')
    if item is None:
        item = PushSubscription(id=uuid4(), endpoint_hash=digest)
        db.add(item)
    item.session_id = session.id
    item.ciphertext = seal_message(db.info['data_keys'], item.id, session.id, data.model_dump_json())
    db.commit()


class DirectPushRequest(requests.Session):
    def request(self, method, url, **kwargs):
        if not valid_endpoint(url):
            raise ValueError('Invalid push provider')
        kwargs['allow_redirects'] = False
        return super().request(method, url, **kwargs)


class WebPush:
    def __init__(self, factory, pem, origin: str):
        self.factory = factory
        key = serialization.load_pem_private_key(pem.read_bytes(), password=None)
        if not isinstance(key, ec.EllipticCurvePrivateKey) or not isinstance(key.curve, ec.SECP256R1):
            raise ProtectionError('Invalid Web Push signing key')
        self.public_key = urlsafe(key.public_key().public_bytes(serialization.Encoding.X962,
                                                             serialization.PublicFormat.UncompressedPoint))
        self.vapid = Vapid.from_string(urlsafe(key.private_numbers().private_value.to_bytes(32, 'big')))
        self.origin = origin
        self.queue: asyncio.Queue = asyncio.Queue(maxsize=128)
        self.activity_sent: dict[tuple[UUID | None, UUID], float] = {}

    def enqueue(self, conversation_id: UUID, message_id: UUID, kind='message', only=None, actor_id=None) -> None:
        try:
            self.queue.put_nowait((conversation_id, message_id, kind, only, actor_id))
        except asyncio.QueueFull:
            logger.warning('Web Push delivery queue full')

    async def run(self) -> None:
        while True:
            event = await self.queue.get()
            try:
                await asyncio.to_thread(self.deliver, *event)
            except (SQLAlchemyError, ProtectionError, ValueError):
                logger.warning('Web Push authorization unavailable')

    def _eligible(self, conversation_id: UUID, message_id: UUID, only=None, actor_id=None):
        muted = select(ConversationPreference.user_id).where(
            ConversationPreference.user_id == User.id, ConversationPreference.conversation_id == conversation_id,
            ConversationPreference.muted.is_(True),
            or_(ConversationPreference.muted_until.is_(None), ConversationPreference.muted_until > utc_now()),
        ).exists()
        return (
            select(PushSubscription)
            .join(Session, Session.id == PushSubscription.session_id)
            .join(User, User.id == Session.user_id)
            .join(ConversationMember, ConversationMember.user_id == User.id)
            .join(Conversation, Conversation.id == ConversationMember.conversation_id)
            .join(Message, Message.conversation_id == Conversation.id)
            .where(
                Conversation.id == conversation_id, Message.id == message_id, Message.deleted_at.is_(None),
                ConversationMember.left_at.is_(None), User.is_active.is_(True),
                Session.revoked_at.is_(None), Session.expires_at > utc_now(),
                User.id != (actor_id if actor_id is not None else Message.sender_id), ~muted,
                True if only is None else User.id.in_(only),
                not_hidden(Message.id, User.id),
                (Conversation.type == 'direct') | in_membership_period(Conversation.id, User.id, Message.created_at),
            )
        )

    def deliver(self, conversation_id: UUID, message_id: UUID, kind='message', only=None, actor_id=None) -> None:
        if kind == 'pin':
            now = monotonic()
            self.activity_sent = {event: time for event, time in self.activity_sent.items() if time > now - 20}
            event = (actor_id, message_id)
            if event in self.activity_sent:
                return
            self.activity_sent[event] = now
        query = self._eligible(conversation_id, message_id, only, actor_id)
        if kind == 'pin':
            query = query.where(select(PinnedMessage.message_id).where(PinnedMessage.message_id == message_id).exists())
        totals = {}
        with self.factory() as db:
            recipients = db.scalars(query.with_only_columns(PushSubscription.id)).all()
        for identifier in recipients:
            with self.factory() as db:
                subscription = db.scalar(query.where(PushSubscription.id == identifier))
                if subscription is None:
                    continue
                data = SubscriptionData.model_validate_json(open_message(
                    db.info['data_keys'], subscription.id, subscription.session_id, subscription.ciphertext,
                ))
                ciphertext = subscription.ciphertext
                user_id = db.get(Session, subscription.session_id).user_id
                if user_id not in totals:
                    totals[user_id] = unread_total(db, user_id)
                label = 'mention' if kind == 'message' and db.get(Mention, (message_id, user_id)) else kind
                payload = json.dumps({'conversation_id': str(conversation_id), 'message_id': str(message_id),
                                      'kind': label, 'unread_count': totals[user_id]})
            try:
                with DirectPushRequest() as transport:
                    transport.trust_env = False
                    webpush(
                        data.model_dump(), payload, vapid_private_key=self.vapid,
                        vapid_claims={'sub': self.origin}, timeout=3, ttl=60,
                        headers={'Urgency': 'normal'}, requests_session=transport,
                    )
            except WebPushException as error:
                status = error.response.status_code if error.response is not None else 0
                if status in (404, 410):
                    with self.factory() as db:
                        db.execute(delete(PushSubscription).where(
                            PushSubscription.id == identifier, PushSubscription.ciphertext == ciphertext,
                        ))
                        db.commit()
                    logger.info('Web Push subscription discarded (HTTP %d)', status)
                else:
                    logger.warning('Web Push provider rejected delivery (HTTP %d)', status)
            except requests.exceptions.SSLError:
                logger.warning('Web Push TLS failure')
            except requests.exceptions.Timeout:
                logger.warning('Web Push delivery timed out')
            except requests.exceptions.ConnectionError:
                logger.warning('Web Push provider connection failed')
            except (requests.RequestException, ValueError):
                logger.warning('Web Push delivery unavailable')
