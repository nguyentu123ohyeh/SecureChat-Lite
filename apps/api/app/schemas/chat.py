from datetime import UTC, datetime
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_serializer, field_validator

from app.schemas.attachments import AttachmentResponse

MAX_MESSAGE_LENGTH = 4000


class Person(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    username: str
    display_name: str
    avatar_url: str | None = Field(default=None, exclude_if=lambda value: value is None)


class NewDirect(BaseModel):
    model_config = ConfigDict(extra="forbid")

    user_id: UUID


def clean_message(value: str) -> str:
    value = value.strip()
    if "\x00" in value:
        raise ValueError("Invalid message content")
    try:
        value.encode("utf-8")
    except UnicodeEncodeError:
        raise ValueError("Invalid Unicode in message content") from None
    return value


class NewMessage(BaseModel):
    model_config = ConfigDict(extra="forbid")

    content: Annotated[str, Field(max_length=MAX_MESSAGE_LENGTH)]
    client_id: UUID | None = None
    reply_to_id: UUID | None = None

    @field_validator("content")
    @classmethod
    def nonblank(cls, value: str) -> str:
        value = clean_message(value)
        if not value:
            raise ValueError("Invalid message content")
        return value


class NewAttachmentMessage(BaseModel):
    model_config = ConfigDict(extra="forbid")

    content: Annotated[str, Field(max_length=MAX_MESSAGE_LENGTH)] = ""
    client_id: UUID | None = None
    reply_to_id: UUID | None = None

    @field_validator("content")
    @classmethod
    def valid_caption(cls, value: str) -> str:
        return clean_message(value)


class ReadMessage(BaseModel):
    model_config = ConfigDict(extra="forbid")

    message_id: UUID


class ForwardMessage(BaseModel):
    model_config = ConfigDict(extra="forbid")

    conversation_id: UUID
    client_id: UUID


class EditMessage(BaseModel):
    model_config = ConfigDict(extra="forbid")

    content: Annotated[str, Field(max_length=MAX_MESSAGE_LENGTH)]

    @field_validator("content")
    @classmethod
    def valid_content(cls, value: str) -> str:
        return clean_message(value)


class ReplyPreview(BaseModel):
    id: UUID
    sender: Person
    content: str


class MessageResponse(BaseModel):
    id: UUID
    conversation_id: UUID
    sender: Person
    content: str
    created_at: datetime
    edited_at: datetime | None
    attachments: list[AttachmentResponse] = Field(default_factory=list)
    reply: ReplyPreview | None = None
    has_reply: bool = False
    forwarded: bool = False
    recalled: bool = False
    system: bool = False
    mention_labels: list[str] = Field(default_factory=list)
    mentioned: bool = False

    @field_serializer("created_at", "edited_at")
    def serialize_utc(self, value: datetime | None) -> str | None:
        return value.replace(tzinfo=UTC).isoformat(timespec="microseconds") if value else None


class DirectConversationResponse(BaseModel):
    id: UUID
    type: Literal["direct"] = "direct"
    peer: Person
    last_message: MessageResponse | None
    unread_count: int
    last_read_at: datetime | None = None


class GroupSummary(BaseModel):
    id: UUID
    name: str
    avatar_url: str | None
    member_count: int


class GroupConversationResponse(BaseModel):
    id: UUID
    type: Literal["group"] = "group"
    group: GroupSummary
    membership_id: UUID
    last_message: MessageResponse | None
    unread_count: int
    last_read_at: datetime | None = None
    unread_mention_id: UUID | None = None


ConversationResponse = Annotated[
    DirectConversationResponse | GroupConversationResponse, Field(discriminator="type"),
]


class MessagePage(BaseModel):
    items: list[MessageResponse]
    next_before: UUID | None


class MessageSearch(BaseModel):
    model_config = ConfigDict(extra='forbid')
    query: str = Field(default='', max_length=100)
    before: UUID | None = None
    sender: UUID | None = None
    since: datetime | None = None
    until: datetime | None = None
    kind: Literal['text', 'image', 'video', 'document', 'link'] | None = None
    mentioned: bool = False
    filename_only: bool = False


class TypingEvent(BaseModel):
    model_config = ConfigDict(extra="forbid")

    type: Literal["typing.start", "typing.stop"]
    conversation_id: UUID
