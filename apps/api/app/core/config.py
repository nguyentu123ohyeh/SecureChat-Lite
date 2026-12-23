import os
from pathlib import Path
from typing import Annotated, Literal
from urllib.parse import urlsplit

from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.engine import URL, make_url

ROOT = Path(__file__).resolve().parents[4]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="SECURECHAT_",
        env_file=ROOT / ".env",
        env_file_encoding="utf-8",
        env_ignore_empty=True,
        extra="ignore",
        hide_input_in_errors=True,
    )

    environment: Literal["development", "production"] = "development"
    sqlite_path: Path = Path("data/securechat.sqlite3")
    sqlite_encryption: Literal["legacy", "sqlcipher"] = "legacy"
    sqlite_key_file: Path | None = Field(default=None, repr=False)
    uploads_path: Path = Path("data/uploads")
    data_key_file: Path | None = None
    backup_key_file: Path | None = None
    push_key_file: Path | None = None
    e2ee_device_enrollment: bool = False
    e2ee_ciphertext_relay: bool = False
    attachment_scanning: Literal['disabled', 'required'] = 'disabled'
    clamav_socket: Path | None = None
    clamav_timeout_seconds: Annotated[int, Field(ge=1, le=120)] = 30
    max_upload_bytes: Annotated[int, Field(ge=1)] = 25 * 1024 * 1024
    max_upload_files: Annotated[int, Field(ge=1)] = 3
    max_concurrent_uploads: Annotated[int, Field(ge=1)] = 4
    upload_receive_timeout_seconds: Annotated[int, Field(ge=1)] = 300
    database_url: str | None = Field(default=None, repr=False)
    session_hours: Annotated[int, Field(ge=1, le=168)] = 24
    login_account_attempts: Annotated[int, Field(ge=1)] = 5
    login_source_attempts: Annotated[int, Field(ge=1)] = 60
    login_window_seconds: Annotated[int, Field(ge=1)] = 300
    device_challenge_seconds: Annotated[int, Field(ge=60, le=300)] = 180
    web_origins: tuple[str, ...] = (
        "http://127.0.0.1:5173",
        "http://localhost:5173",
    )

    @model_validator(mode="after")
    def validate_environment(self) -> "Settings":
        if self.sqlite_encryption == "sqlcipher":
            if self.sqlite_key_file is None and (directory := os.environ.get("CREDENTIALS_DIRECTORY")):
                self.sqlite_key_file = Path(directory) / "sqlite-key"
            endpoint = self.database_endpoint
            if (
                endpoint.drivername not in ("sqlite", "sqlite+pysqlite")
                or not endpoint.database or endpoint.database == ":memory:"
                or endpoint.query or self.sqlite_key_file is None
            ):
                raise ValueError("SQLCipher requires a private key and a file-backed SQLite database")
        elif self.sqlite_key_file is not None:
            raise ValueError("A SQLite key requires SQLCipher mode")
        if self.environment == 'production' and (self.e2ee_device_enrollment or self.e2ee_ciphertext_relay):
            raise ValueError('Experimental encryption endpoints are limited to the lab')
        if self.e2ee_ciphertext_relay and not self.e2ee_device_enrollment:
            raise ValueError('The ciphertext relay requires device enrollment')
        if self.attachment_scanning == 'required' and (
            self.clamav_socket is None or not self.clamav_socket.is_absolute()
        ):
            raise ValueError('Required attachment scanning needs an absolute ClamAV socket path')
        data_directory = self.upload_directory.resolve()
        for key_file in (self.data_key_file, self.backup_key_file, self.push_key_file, self.sqlite_key_file):
            if key_file is not None and (
                not key_file.is_absolute() or key_file.resolve().is_relative_to(data_directory)
            ):
                raise ValueError('Key files must use absolute paths outside the upload tree')
        if self.sqlite_key_file is not None and self.sqlite_key_file.resolve() == Path(self.database_endpoint.database).resolve():
            raise ValueError("SQLite key and database must be separate files")
        production = self.environment == "production"
        for origin in self.web_origins:
            parts = urlsplit(origin)
            schemes = ("https",) if production else ("http", "https")
            if (
                parts.scheme not in schemes
                or not parts.hostname
                or parts.username is not None
                or origin != f"{parts.scheme}://{parts.netloc}"
                or "*" in origin
            ):
                raise ValueError("WEB_ORIGINS must contain exact web origins")
        if production:
            if not self.web_origins:
                raise ValueError("Production requires at least one HTTPS origin")
            endpoint = self.database_endpoint
            sqlite_file = (
                endpoint.drivername in ("sqlite", "sqlite+pysqlite")
                and bool(endpoint.database)
                and endpoint.database != ":memory:"
                and not endpoint.query
            )
            if not sqlite_file and endpoint.drivername != "postgresql+psycopg":
                raise ValueError("Production requires file-backed SQLite or PostgreSQL via psycopg")
        if self.push_key_file and (not self.web_origins or not self.web_origins[0].startswith('https://')):
            raise ValueError("Push requires an HTTPS origin")
        return self

    @property
    def database_endpoint(self) -> URL:
        if self.database_url:
            return make_url(self.database_url)
        return URL.create("sqlite+pysqlite", database=str(ROOT / self.sqlite_path))

    @property
    def secure_cookie(self) -> bool:
        return self.environment == "production"

    @property
    def upload_directory(self) -> Path:
        return ROOT / self.uploads_path
