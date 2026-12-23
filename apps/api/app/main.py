import asyncio
import json
import logging
from contextlib import ExitStack, asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request, WebSocket
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import func, inspect, select, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import sessionmaker

from app.api.admin import router as admin_router
from app.api.admin_audit import AnonymousAuditBudget
from app.api.attachments import router as attachments_router
from app.api.auth import router as auth_router
from app.api.chat import router as chat_router
from app.api.chat_limits import ChatBodyLimit
from app.api.devices import router as devices_router
from app.api.encrypted_events import router as encrypted_events_router
from app.api.groups import router as groups_router
from app.api.messaging import router as messaging_router
from app.api.organization import admin_router as departments_router, router as organization_router
from app.api.profiles import router as profiles_router
from app.api.push import router as push_router
from app.core.config import Settings
from app.core.encryption import message_key_id
from app.core.keyring import ProtectionError, load_keyring
from app.db.base import Base
from app.db.session import build_engine
from app.models.chat import GroupInfo, Message
from app.models.account import LoginPolicy, User
from app.models.organization import Department
from app.models.attachment import Attachment
from app.models.push import PushSubscription
from app.services.auth import AuthTelemetry
from app.services.realtime import ChatHub
from app.services.push import WebPush
from app.services.scanner import ClamAVScanner
from app.services.storage import LocalStorageProvider
from app.services.storage_lease import storage_identity, storage_lease
from app.storage_audit import recover_pending

SCHEMA_REVISION = '0015_accounts_and_avatars'


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or Settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        keys = load_keyring(settings.data_key_file, 'data')
        database = settings.database_endpoint
        if settings.secure_cookie and database.get_backend_name() == 'sqlite' and not Path(database.database).is_file():
            raise ProtectionError('Initialize or migrate the production database before startup')
        engine = build_engine(settings)
        stack = ExitStack()
        try:
            with engine.connect() as connection:
                schema = inspect(connection)
                if settings.secure_cookie and (
                    not (set(Base.metadata.tables) | {'alembic_version'}).issubset(schema.get_table_names())
                    or connection.execute(text('SELECT version_num FROM alembic_version')).scalars().all() != [SCHEMA_REVISION]
                    or 'scanned_at' not in {column['name'] for column in schema.get_columns('attachments')}
                ):
                    raise ProtectionError('Apply the release database schema before startup')
                if schema.has_table('messages'):
                    columns = [Message.content]
                    if schema.has_table('group_info') and 'avatar_ciphertext' in {c['name'] for c in schema.get_columns('group_info')}:
                        columns.append(GroupInfo.avatar_ciphertext)
                    if schema.has_table('push_subscriptions'):
                        columns.append(PushSubscription.ciphertext)
                    for model in (User, Department):
                        table = model.__tablename__
                        if schema.has_table(table) and 'avatar_ciphertext' in {c['name'] for c in schema.get_columns(table)}:
                            columns.append(model.avatar_ciphertext)
                    if schema.has_table('login_policies'):
                        columns.append(LoginPolicy.secret_ciphertext)
                    for prefix in (
                        value for column in columns for value in connection.scalars(
                            select(func.substr(column, 1, 39)).where(column.is_not(None)).distinct(),
                        )
                    ):
                        try:
                            keys.key(message_key_id(prefix))
                        except ValueError:
                            raise ProtectionError('Legacy or unavailable encrypted data. Verify keys or use the offline migration.') from None
            storage = LocalStorageProvider(settings.upload_directory, keys=keys)
            lease, first = stack.enter_context(storage_lease(storage.root, storage_identity(database), runtime=True))
            if first:
                if any(storage.pending_objects()) or any(storage.scratch_objects()):
                    with engine.connect() as connection:
                        exists = inspect(connection).has_table('attachments')
                        if not exists:
                            raise ProtectionError('Cannot reconcile storage against a database without attachments')
                        expected = set(connection.scalars(select(Attachment.storage_key)))
                    recovered = recover_pending(storage, expected)
                    if any(recovered.values()):
                        logging.getLogger('uvicorn.error').info('Attachment startup recovery %s', recovered)
                lease.ready = True
        except BaseException:
            stack.close()
            engine.dispose()
            raise
        app.state.session_factory = sessionmaker(engine, expire_on_commit=False, info={'data_keys': keys})
        app.state.storage = storage
        app.state.upload_slots = asyncio.Semaphore(settings.max_concurrent_uploads)
        app.state.attachment_scanner = (
            ClamAVScanner(settings.clamav_socket, settings.clamav_timeout_seconds)
            if settings.attachment_scanning == 'required' else None
        )
        app.state.web_push = None
        push_task = None
        if settings.push_key_file:
            try:
                app.state.web_push = WebPush(app.state.session_factory, settings.push_key_file, settings.web_origins[0])
            except (OSError, ValueError):
                stack.close()
                engine.dispose()
                raise ProtectionError('Invalid Web Push signing key') from None
            push_task = asyncio.create_task(app.state.web_push.run())
        app.state.chat_hub = ChatHub(app.state.session_factory, app.state.web_push)
        app.state.anonymous_audit = AnonymousAuditBudget()
        app.state.auth_telemetry = AuthTelemetry()
        try:
            yield
        finally:
            if push_task:
                push_task.cancel()
                await asyncio.gather(push_task, return_exceptions=True)
            engine.dispose()
            app.state.auth_telemetry.flush()
            stack.close()

    app = FastAPI(
        title="SecureChat Lite",
        lifespan=lifespan,
        docs_url=None if settings.secure_cookie else "/docs",
        redoc_url=None if settings.secure_cookie else "/redoc",
        openapi_url=None if settings.secure_cookie else "/openapi.json",
    )
    app.state.settings = settings
    app.add_middleware(ChatBodyLimit)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=list(settings.web_origins),
        allow_credentials=True,
        allow_methods=["GET", "POST", "PATCH", "DELETE"],
        allow_headers=["Content-Type"],
        expose_headers=["X-Content-SHA256"],
    )

    @app.middleware("http")
    async def protect_response(request: Request, call_next):
        response = await call_next(request)
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "no-referrer")
        if settings.secure_cookie:
            response.headers.setdefault("Strict-Transport-Security", "max-age=31536000")
        if request.url.path.startswith((
            "/api/auth/", "/api/admin/", "/api/users/", "/api/conversations", "/api/groups", "/api/attachments/", "/api/push/",
        )):
            response.headers["Cache-Control"] = "no-store"
        return response

    @app.exception_handler(RequestValidationError)
    async def invalid_request(_request: Request, _error: RequestValidationError):
        return JSONResponse(status_code=422, content={"detail": "Invalid request data"})

    @app.exception_handler(ProtectionError)
    async def protected_data_unavailable(_request: Request, _error: ProtectionError):
        return JSONResponse(status_code=503, content={'detail': 'Protected data unavailable'})

    @app.get("/api/health", tags=["health"])
    def health(request: Request):
        try:
            with request.app.state.session_factory() as db:
                db.execute(text('SELECT 1'))
        except SQLAlchemyError:
            return JSONResponse(status_code=503, content={'status': 'unavailable'})
        return {"status": "ok"}

    @app.get("/api/release", tags=["health"])
    def release():
        path = Path(__file__).resolve().parents[3] / 'RELEASE.json'
        try:
            revision = json.loads(path.read_text(encoding='utf-8'))['revision']
        except FileNotFoundError:
            revision = 'development'
        return JSONResponse({'revision': revision, 'schema': SCHEMA_REVISION}, headers={'Cache-Control': 'no-store'})

    app.include_router(auth_router, prefix="/api")
    app.include_router(profiles_router, prefix="/api")
    app.include_router(devices_router, prefix="/api")
    app.include_router(encrypted_events_router, prefix="/api")
    app.include_router(admin_router, prefix="/api")
    app.include_router(chat_router, prefix="/api")
    app.include_router(push_router, prefix="/api")
    app.include_router(groups_router, prefix="/api")
    app.include_router(messaging_router, prefix="/api")
    app.include_router(organization_router, prefix="/api")
    app.include_router(departments_router, prefix="/api")
    app.include_router(attachments_router, prefix="/api")

    @app.websocket("/api/ws")
    async def realtime(socket: WebSocket) -> None:
        await socket.app.state.chat_hub.connect(socket)

    return app
