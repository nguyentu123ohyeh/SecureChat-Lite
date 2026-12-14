from datetime import UTC, datetime
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, HttpUrl, StringConstraints, field_serializer, model_validator

from app.schemas.chat import GroupSummary, Person

GroupRole = Literal["owner", "admin", "member"]
GroupName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
GroupDescription = Annotated[str, StringConstraints(strip_whitespace=True, max_length=1000)]


class NewGroup(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: GroupName
    description: GroupDescription | None = None
    avatar_url: HttpUrl | None = None
    member_ids: list[UUID] = Field(default_factory=list, max_length=100)


class UpdateGroup(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: GroupName | None = None
    description: GroupDescription | None = None
    avatar_url: HttpUrl | None = None

    @model_validator(mode="after")
    def require_fields(self) -> "UpdateGroup":
        if not self.model_fields_set or ("name" in self.model_fields_set and self.name is None):
            raise ValueError("Invalid group changes")
        return self


class AddMember(BaseModel):
    model_config = ConfigDict(extra="forbid")

    user_id: UUID


class ChangeMemberRole(BaseModel):
    model_config = ConfigDict(extra="forbid")

    role: GroupRole


class GroupMemberResponse(BaseModel):
    user: Person
    role: GroupRole
    joined_at: datetime

    @field_serializer("joined_at")
    def serialize_utc(self, value: datetime) -> str:
        return value.replace(tzinfo=UTC).isoformat(timespec="microseconds")


class GroupResponse(GroupSummary):
    description: str | None
    created_by: UUID
    creator: Person
    created_at: datetime
    updated_at: datetime
    membership_id: UUID
    my_role: GroupRole
    members: list[GroupMemberResponse]

    @field_serializer("created_at", "updated_at")
    def serialize_utc(self, value: datetime) -> str:
        return value.replace(tzinfo=UTC).isoformat(timespec="microseconds")
