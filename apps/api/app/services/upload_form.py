import asyncio
import hashlib
from contextlib import ExitStack, asynccontextmanager
from dataclasses import dataclass
from io import BytesIO
from typing import AsyncIterator, BinaryIO

from fastapi import HTTPException, Request
from python_multipart.exceptions import MultipartParseError
from python_multipart.multipart import MultipartParser, parse_options_header
from starlette.concurrency import run_in_threadpool
from starlette.requests import ClientDisconnect

FORM_OVERHEAD = 64 * 1024
MAX_PART_HEADERS = 8 * 1024
MAX_FIELD_BYTES = 16 * 1024


@dataclass(frozen=True)
class UploadedPart:
    filename: str
    claimed_type: str
    stream: BinaryIO
    size: int
    sha256: str


class AttachmentForm:
    def __init__(self, stack: ExitStack, max_bytes: int, max_files: int):
        self.stack = stack
        self.max_bytes = max_bytes
        self.max_files = max_files
        self.files: list[UploadedPart] = []
        self.fields: dict[str, str] = {}
        self.finished = False

    def begin(self) -> None:
        self.headers: dict[bytes, bytes] = {}
        self.header_name = bytearray()
        self.header_value = bytearray()
        self.header_size = 0
        self.field = bytearray()
        self.stream: BinaryIO | None = None
        self.size = 0
        self.digest = hashlib.sha256()

    def append_header(self, buffer: bytearray, data: bytes, start: int, end: int) -> None:
        self.header_size += end - start
        if self.header_size > MAX_PART_HEADERS:
            raise HTTPException(status_code=413, detail="Multipart headers too large")
        buffer.extend(data[start:end])

    def end_header(self) -> None:
        name = bytes(self.header_name).lower()
        if name in self.headers:
            raise HTTPException(status_code=400, detail="Duplicate multipart header")
        self.headers[name] = bytes(self.header_value)
        self.header_name.clear()
        self.header_value.clear()

    def end_headers(self) -> None:
        raw = self.headers.get(b"content-disposition", b"")
        # The multipart library normalizes old browser drive paths. Reject those paths before parsing.
        if b"\\" in raw:
            raise HTTPException(status_code=422, detail="Invalid attachment filename")
        disposition, options = parse_options_header(raw)
        self.name = options.get(b"name", b"").decode("ascii")
        if disposition != b"form-data":
            raise HTTPException(status_code=400, detail="Invalid multipart disposition")
        if b"filename" in options:
            if self.name != "files":
                raise HTTPException(status_code=422, detail="Unexpected attachment field")
            if len(self.files) >= self.max_files:
                raise HTTPException(status_code=413, detail="Too many attachments")
            self.filename = options[b"filename"].decode("utf-8")
            self.claimed_type = self.headers.get(b"content-type", b"").decode("ascii")
            self.stream = self.stack.enter_context(BytesIO())
        elif self.name not in {"content", "client_id", "reply_to_id", "sha256"} or self.name in self.fields:
            raise HTTPException(status_code=422, detail="Unexpected or duplicate form field")

    def data(self, data: bytes, start: int, end: int) -> None:
        if self.stream is None:
            if len(self.field) + end - start > MAX_FIELD_BYTES:
                raise HTTPException(status_code=413, detail="Form field too large")
            self.field.extend(data[start:end])
            return
        self.size += end - start
        if self.size > self.max_bytes:
            raise HTTPException(status_code=413, detail="Attachment exceeds file size limit")
        block = memoryview(data)[start:end]
        self.stream.write(block)
        self.digest.update(block)

    def end_part(self) -> None:
        if self.stream is None:
            self.fields[self.name] = self.field.decode("utf-8")
            return
        self.stream.seek(0)
        self.files.append(UploadedPart(self.filename, self.claimed_type, self.stream, self.size, self.digest.hexdigest()))

    def finish(self) -> None:
        self.finished = True

    def parser(self, boundary: bytes) -> MultipartParser:
        return MultipartParser(boundary, {
            "on_part_begin": self.begin,
            "on_header_field": lambda data, start, end: self.append_header(self.header_name, data, start, end),
            "on_header_value": lambda data, start, end: self.append_header(self.header_value, data, start, end),
            "on_header_end": self.end_header,
            "on_headers_finished": self.end_headers,
            "on_part_data": self.data,
            "on_part_end": self.end_part,
            "on_end": self.finish,
        })


@asynccontextmanager
async def parse_upload(
    request: Request, max_bytes: int, max_files: int, *, timeout_seconds: int = 300,
) -> AsyncIterator[AttachmentForm]:
    media_type, parameters = parse_options_header(request.headers.get("content-type", ""))
    if media_type != b"multipart/form-data":
        raise HTTPException(status_code=415, detail="Expected multipart form data")
    boundary = parameters.get(b"boundary", b"")
    if not 1 <= len(boundary) <= 70:
        raise HTTPException(status_code=400, detail="Invalid multipart boundary")
    limit = max_bytes * max_files + FORM_OVERHEAD
    length = request.headers.get("content-length")
    if length is not None:
        if not length.isascii() or not length.isdecimal() or len(length) > 20:
            raise HTTPException(status_code=400, detail="Invalid content length")
        if int(length) > limit:
            raise HTTPException(status_code=413, detail="Upload exceeds request size limit")

    with ExitStack() as stack:
        form = AttachmentForm(stack, max_bytes, max_files)
        parser = form.parser(boundary)
        received = 0
        try:
            async with asyncio.timeout(timeout_seconds):
                async for chunk in request.stream():
                    received += len(chunk)
                    if received > limit:
                        raise HTTPException(status_code=413, detail="Upload exceeds request size limit")
                    if not form.finished:
                        await run_in_threadpool(parser.write, chunk)
            parser.finalize()
        except TimeoutError:
            raise HTTPException(status_code=408, detail="Upload timed out") from None
        except (ClientDisconnect, MultipartParseError, UnicodeError):
            raise HTTPException(status_code=400, detail="Invalid or interrupted upload") from None
        if not form.finished or (length is not None and received != int(length)):
            raise HTTPException(status_code=400, detail="Incomplete upload")
        if not form.files:
            raise HTTPException(status_code=422, detail="Select at least one file")
        yield form
