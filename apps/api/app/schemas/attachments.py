from datetime import UTC, datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, field_serializer


class AttachmentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    message_id: UUID
    conversation_id: UUID
    uploader_id: UUID
    original_filename: str
    mime_type: str
    file_extension: str
    file_size: int
    created_at: datetime
    deleted_at: datetime | None

    @field_serializer("created_at", "deleted_at")
    def serialize_utc(self, value: datetime | None) -> str | None:
        return value.replace(tzinfo=UTC).isoformat(timespec="microseconds") if value else None
