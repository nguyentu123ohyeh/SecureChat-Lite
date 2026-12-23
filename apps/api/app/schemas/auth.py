import re
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, SecretStr

USERNAME = re.compile(r"[a-z0-9][a-z0-9_.-]{2,63}")


def normalize_username(value: str) -> str:
    return value.strip().lower()


class LoginRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    username: Annotated[str, Field(min_length=1, max_length=64)]
    password: Annotated[SecretStr, Field(min_length=1, max_length=1024)]
    remember_session: bool = False
    device_mode: Literal['web', 'pwa'] | None = None


class ChangePassword(BaseModel):
    model_config = ConfigDict(extra="forbid")

    current_password: Annotated[SecretStr, Field(min_length=1, max_length=1024)]
    new_password: Annotated[SecretStr, Field(min_length=12, max_length=1024)]


class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    username: str
    display_name: str
    role: Literal["admin", "member"]
    avatar_url: str | None = Field(default=None, exclude_if=lambda value: value is None)
