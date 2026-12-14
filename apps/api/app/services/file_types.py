import codecs
import re
import unicodedata
import zipfile
from dataclasses import dataclass
from pathlib import PurePath
from typing import BinaryIO
from xml.etree import ElementTree

import olefile
from fastapi import HTTPException
from PIL import Image

from app.services.storage import CHUNK_SIZE
from app.services.upload_form import UploadedPart

FILE_TYPES = {
    "pdf": "application/pdf",
    "doc": "application/msword",
    "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    "xls": "application/vnd.ms-excel",
    "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    "txt": "text/plain",
    "jpg": "image/jpeg",
    "jpeg": "image/jpeg",
    "png": "image/png",
    "webp": "image/webp",
    "zip": "application/zip",
    "mp4": "video/mp4",
}
IMAGE_TYPES = {"jpg": "JPEG", "jpeg": "JPEG", "png": "PNG", "webp": "WEBP"}
OOXML = {
    "docx": ("word/document.xml", "application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"),
    "xlsx": ("xl/workbook.xml", "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"),
}
OLE_HEADER = bytes.fromhex("d0cf11e0a1b11ae1")
ZIP_HEADERS = (b"PK\x03\x04", b"PK\x05\x06")
TEXT_CONTROLS = frozenset("\r\n\t\f")
WINDOWS_DEVICES = re.compile(r"(?:CON|PRN|AUX|NUL|COM[1-9¹²³]|LPT[1-9¹²³])", re.I)


@dataclass(frozen=True)
class CheckedFile:
    part: UploadedPart
    name: str
    extension: str
    mime_type: str


def validate_filename(filename: str) -> tuple[str, str]:
    name = unicodedata.normalize("NFC", filename)
    if (
        not name or len(name) > 255 or name != name.strip() or name.startswith(".") or name.endswith(".")
        or any(char in '<>:"/\\|?*' or unicodedata.category(char).startswith("C") for char in name)
        or WINDOWS_DEVICES.fullmatch(name.split(".", 1)[0].rstrip())
    ):
        raise HTTPException(status_code=422, detail="Invalid attachment filename")
    extension = PurePath(name).suffix.lower().removeprefix(".")
    if extension not in FILE_TYPES:
        raise HTTPException(status_code=415, detail="Unsupported attachment extension")
    return name, extension


def inspect_ooxml(stream: BinaryIO, extension: str) -> bool:
    part, mime_type = OOXML[extension]
    with zipfile.ZipFile(stream) as archive:
        manifest = archive.getinfo("[Content_Types].xml")
        if manifest.file_size > 64 * 1024 or part not in archive.namelist():
            return False
        with archive.open(manifest) as entry:
            content = entry.read(64 * 1024 + 1)
        if len(content) > 64 * 1024 or b"<!" in content or b"\x00" in content:
            return False
        namespace = "{http://schemas.openxmlformats.org/package/2006/content-types}"
        types = ElementTree.fromstring(content)
        return types.tag == f"{namespace}Types" and any(
            child.tag == f"{namespace}Override"
            and child.get("PartName") == f"/{part}" and child.get("ContentType") == mime_type
            for child in types
        )


def inspect_ole(stream: BinaryIO, extension: str) -> bool:
    with olefile.OleFileIO(stream) as compound:
        if extension == "doc":
            if not compound.exists("WordDocument") or not (compound.exists("0Table") or compound.exists("1Table")):
                return False
            with compound.openstream("WordDocument") as data:
                return data.read(2) == b"\xec\xa5"
        name = "Workbook" if compound.exists("Workbook") else "Book"
        if not compound.exists(name):
            return False
        with compound.openstream(name) as data:
            return data.read(2) in (b"\x09\x08", b"\x09\x04", b"\x09\x02", b"\x09\x00")


def inspect_text(stream: BinaryIO, signature: bytes) -> bool:
    encoding = "utf-16" if signature.startswith((b"\xff\xfe", b"\xfe\xff")) else "utf-8-sig"
    decoder = codecs.getincrementaldecoder(encoding)()
    first_block = True
    while True:
        block = stream.read(CHUNK_SIZE)
        text = decoder.decode(block, final=not block)
        if any(unicodedata.category(char) == "Cc" and char not in TEXT_CONTROLS for char in text):
            return False
        if first_block and re.match(
            r"(?is)\s*(?:<!doctype\s+html\b|<(?:html|head|body|script|svg)(?:\s|>)|<\?xml\b)", text,
        ):
            return False
        first_block = False
        if not block:
            return True


def matches_signature(part: UploadedPart, extension: str) -> bool:
    stream = part.stream
    signature = stream.read(16)
    stream.seek(0)
    if extension in IMAGE_TYPES:
        with Image.open(stream, formats=[IMAGE_TYPES[extension]]) as image:
            if image.width * image.height > 40_000_000:
                return False
            image.verify()
        return True
    if extension == "pdf":
        if not re.match(br"%PDF-[12]\.\d", signature):
            return False
        stream.seek(max(0, part.size - 2048))
        return stream.read().rstrip().endswith(b"%%EOF")
    if extension in OOXML:
        return signature.startswith(ZIP_HEADERS) and inspect_ooxml(stream, extension)
    if extension in ("doc", "xls"):
        return signature.startswith(OLE_HEADER) and inspect_ole(stream, extension)
    if extension == "zip":
        return signature.startswith(ZIP_HEADERS) and zipfile.is_zipfile(stream)
    if extension == "mp4":
        return inspect_mp4(stream, part.size)
    return inspect_text(stream, signature)


def inspect_mp4(stream: BinaryIO, size: int) -> bool:
    seen: set[bytes] = set()
    offset = 0
    for _ in range(4096):
        if size - offset < 8:
            return False
        stream.seek(offset)
        header = stream.read(8)
        length, kind = int.from_bytes(header[:4], "big"), header[4:]
        minimum = 8
        if length == 1:
            length = int.from_bytes(stream.read(8), "big")
            minimum = 16
        if length == 0:
            length = size - offset
        if not minimum <= length <= size - offset:
            return False
        if offset == 0 and (kind != b"ftyp" or length < minimum + 8):
            return False
        seen.add(kind)
        offset += length
        if offset == size:
            return {b"moov", b"mdat"} <= seen
    return False


def check_file(part: UploadedPart) -> CheckedFile:
    name, extension = validate_filename(part.filename)
    expected = FILE_TYPES[extension]
    claimed = part.claimed_type.split(";", 1)[0].strip().lower()
    compatible = {"", "application/octet-stream", expected}
    if extension in ("zip", "docx", "xlsx"):
        compatible.update({"application/zip", "application/x-zip-compressed"})
    if claimed not in compatible:
        raise HTTPException(status_code=415, detail="Attachment MIME type does not match the format")
    if not part.size:
        raise HTTPException(status_code=422, detail="Empty attachment")
    try:
        valid = matches_signature(part, extension)
    except (OSError, ValueError, KeyError, SyntaxError, zipfile.BadZipFile, RuntimeError,
            Image.DecompressionBombError, ElementTree.ParseError):
        valid = False
    finally:
        part.stream.seek(0)
    if not valid:
        raise HTTPException(status_code=415, detail="Attachment content does not match the format")
    return CheckedFile(part, name, extension, expected)
