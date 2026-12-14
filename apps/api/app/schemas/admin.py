from datetime import UTC, datetime
from typing import Annotated, Literal

from pydantic import BaseModel, BeforeValidator, ConfigDict, Field, SecretStr, field_serializer, field_validator, model_validator

from app.schemas.auth import USERNAME, UserResponse, normalize_username

Role = Literal["admin", "member"]


def validate_username(value: str) -> str:
    if not isinstance(value, str) or not USERNAME.fullmatch(normalize_username(value)):
        raise ValueError("Invalid username")
    return normalize_username(value)


def trim_display_name(value: str) -> str:
    return value.strip() if isinstance(value, str) else value


Username = Annotated[str, BeforeValidator(validate_username)]
DisplayName = Annotated[str, Field(min_length=1, max_length=100), BeforeValidator(trim_display_name)]


class PasswordInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    password: Annotated[SecretStr, Field(min_length=12, max_length=1024)]

    @field_validator("password")
    @classmethod
    def reject_blank_password(cls, value: SecretStr) -> SecretStr:
        if not value.get_secret_value().strip():
            raise ValueError("Password cannot be blank")
        return value


class CreateUser(PasswordInput):
    username: Username
    display_name: DisplayName
    role: Role = "member"


class UpdateUser(BaseModel):
    model_config = ConfigDict(extra="forbid")

    username: Username | None = None
    display_name: DisplayName | None = None
    role: Role | None = None

    @model_validator(mode="after")
    def require_changes(self) -> "UpdateUser":
        if not self.model_fields_set or None in self.model_dump(exclude_unset=True).values():
            raise ValueError("Provide at least one non-null account field")
        return self


class AdminUser(UserResponse):
    is_active: bool
    created_at: datetime
    updated_at: datetime

    @field_serializer("created_at", "updated_at")
    def serialize_utc(self, value: datetime) -> str:
        return value.replace(tzinfo=UTC).isoformat()


class UserList(BaseModel):
    items: list[AdminUser]
    has_more: bool
