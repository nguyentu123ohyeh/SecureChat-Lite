from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Message, Receive, Scope, Send

MAX_CHAT_BODY = 64 * 1024


class ChatBodyLimit:
    def __init__(self, app: ASGIApp):
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if not (
            scope["type"] == "http" and scope["method"] in ("POST", "PATCH", "PUT")
            and scope["path"].startswith(("/api/auth/", "/api/admin/", "/api/conversations/", "/api/groups", "/api/push/", "/api/folders", "/api/profiles", "/api/organization/departments"))
            and not (
                scope["method"] == "POST" and scope["path"].startswith("/api/conversations/")
                and scope["path"].rstrip("/").endswith("/attachments")
            )
        ):
            await self.app(scope, receive, send)
            return

        limit = 2 * 1024 * 1024 if scope["path"].endswith("/avatar") else MAX_CHAT_BODY
        buffered = bytearray()
        while True:
            chunk = await receive()
            if chunk["type"] == "http.disconnect":
                return
            data = chunk.get("body", b"")
            if len(buffered) + len(data) > limit:
                response = JSONResponse({"detail": "Payload too large"}, status_code=413)
                await response(scope, receive, send)
                return
            buffered.extend(data)
            if not chunk.get("more_body", False):
                break

        body: bytes | None = bytes(buffered)

        async def bounded_receive() -> Message:
            nonlocal body
            if body is None:
                return await receive()
            message: Message = {"type": "http.request", "body": body, "more_body": False}
            body = None
            return message

        await self.app(scope, bounded_receive, send)
