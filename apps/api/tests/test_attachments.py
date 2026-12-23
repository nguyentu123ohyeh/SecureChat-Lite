import asyncio
import hashlib
import io
import secrets
import zipfile
from pathlib import Path
from uuid import UUID, uuid4

import pytest
from alembic import command
from fastapi import HTTPException, Request
from fastapi.testclient import TestClient
from PIL import Image
from sqlalchemy import func, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app import encrypt_legacy
from app.cli import bootstrap_admin
from app.db.base import utc_now
from app.main import create_app
from app.models.attachment import Attachment
from app.models.chat import Conversation, ConversationMember, GroupInfo, Message
from app.services.file_types import FILE_TYPES
from app.services.storage import new_storage_key
from app.services.upload_form import parse_upload
from test_chat import ADMIN, CONVERSATIONS, historical_sign_in, member, messages_path, seed_historical_user, send, sign_in, start_direct
from test_groups import add, create, remove, thread

ATTACHMENTS = "/api/attachments"


def pdf_bytes():
    content = b"BT /F1 18 Tf 48 700 Td (SecureChat - file verification) Tj ET"
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Resources "
        b"<< /Font << /F1 4 0 R >> >> /Contents 5 0 R >>",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
        b"<< /Length %d >>\nstream\n" % len(content) + content + b"\nendstream",
    ]
    result = bytearray(b"%PDF-1.4\n")
    offsets = []
    for index, obj in enumerate(objects, 1):
        offsets.append(len(result))
        result.extend(b"%d 0 obj\n" % index + obj + b"\nendobj\n")
    start = len(result)
    result.extend(b"xref\n0 6\n0000000000 65535 f \n")
    for offset in offsets:
        result.extend(b"%010d 00000 n \n" % offset)
    result.extend(b"trailer\n<< /Size 6 /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n" % start)
    return bytes(result)


def zip_bytes(entries):
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for name, payload in entries.items():
            archive.writestr(zipfile.ZipInfo(name, (2026, 1, 1, 0, 0, 0)), payload, compress_type=zipfile.ZIP_DEFLATED)
    return buffer.getvalue()


def office_bytes(extension):
    relationships = "http://schemas.openxmlformats.org/package/2006/relationships"
    relationship_base = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
    content_base = "application/vnd.openxmlformats-officedocument"
    if extension == "docx":
        main = "word/document.xml"
        overrides = {main: f"{content_base}.wordprocessingml.document.main+xml"}
        entries = {main: (
            '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
            '<w:body><w:p><w:r><w:t>SecureChat document</w:t></w:r></w:p></w:body></w:document>'
        )}
    else:
        main = "xl/workbook.xml"
        sheet = "xl/worksheets/sheet1.xml"
        overrides = {main: f"{content_base}.spreadsheetml.sheet.main+xml", sheet: f"{content_base}.spreadsheetml.worksheet+xml"}
        sheet_ns = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
        entries = {
            main: f'<workbook xmlns="{sheet_ns}" xmlns:r="{relationship_base}"><sheets>'
                  '<sheet name="SecureChat" sheetId="1" r:id="rId1"/></sheets></workbook>',
            sheet: f'<worksheet xmlns="{sheet_ns}"><sheetData><row r="1"><c r="A1"><v>42</v></c></row>'
                   '</sheetData></worksheet>',
            "xl/_rels/workbook.xml.rels": f'<Relationships xmlns="{relationships}"><Relationship Id="rId1" '
                                         f'Type="{relationship_base}/worksheet" Target="worksheets/sheet1.xml"/></Relationships>',
        }
    entries["[Content_Types].xml"] = (
        '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
        f'<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
        + "".join(f'<Override PartName="/{part}" ContentType="{kind}"/>' for part, kind in overrides.items())
        + '</Types>'
    )
    entries["_rels/.rels"] = (
        f'<Relationships xmlns="{relationships}"><Relationship Id="rId1" Type="{relationship_base}/officeDocument" '
        f'Target="{main}"/></Relationships>'
    )
    return zip_bytes(entries)


def image_bytes(extension):
    formats = {"jpg": "JPEG", "jpeg": "JPEG", "png": "PNG", "webp": "WEBP"}
    buffer = io.BytesIO()
    with Image.new("RGB", (320, 200), color="#4e8277") as image:
        image.save(buffer, format=formats[extension])
    return buffer.getvalue()


@pytest.fixture
def owner(client, credentials):
    return sign_in(client, credentials)


@pytest.fixture
def peer(owner):
    return member(owner, "file-peer", "Người nhận")


@pytest.fixture
def outsider(owner):
    return member(owner, "file-outsider", "Người ngoài")


def upload(actor, conversation_id, filename, data, mime=None, *, key=None, caption=""):
    return actor.post(
        f"{CONVERSATIONS}/{conversation_id}/attachments",
        data={"client_id": key or str(uuid4()), "content": caption},
        files=[("files", (filename, data, mime or "application/octet-stream"))],
    )


def sent_file(response):
    assert response.status_code == 201, response.text
    file, = response.json()["attachments"]
    return f"{ATTACHMENTS}/{file['id']}", file


def physical_files(actor):
    root = actor.client.app.state.storage.root
    return [path for path in root.rglob("*") if path.is_file() and not path.name.startswith('.securechat')]


@pytest.mark.parametrize("extension", ["pdf", "docx", "xlsx", "zip", "png", "jpg", "jpeg", "webp", "txt"])
def test_upload_supported_format(extension, owner, peer):
    generators = {
        "pdf": pdf_bytes, "docx": lambda: office_bytes("docx"), "xlsx": lambda: office_bytes("xlsx"),
        "zip": lambda: zip_bytes({"note.txt": "Archive content"}),
        "txt": lambda: "Tệp văn bản\r\n".encode("utf-8"),
    }
    data = generators.get(extension, lambda: image_bytes(extension))()
    conversation = start_direct(owner, peer)
    response = upload(owner, conversation, f"Tệp kiểm thử.{extension}", data, FILE_TYPES[extension])
    _, file = sent_file(response)
    assert file["mime_type"] == FILE_TYPES[extension]
    assert file["file_size"] == len(data)
    assert file["original_filename"] == f"Tệp kiểm thử.{extension}"
    assert len(physical_files(owner)) == 1


def test_direct_upload_download_keeps_original_bytes_and_safe_headers(owner, peer):
    conversation = start_direct(owner, peer)
    source = pdf_bytes()
    sent = upload(owner, conversation, "Bàn giao.pdf", source, caption="Tài liệu hôm nay")
    path, public = sent_file(sent)
    assert peer.get(path).json() == public
    downloaded = peer.get(f"{path}/download")
    assert downloaded.status_code == 200
    assert downloaded.content == source
    assert downloaded.headers["content-disposition"].startswith("attachment;")
    assert "B%C3%A0n%20giao.pdf" in downloaded.headers["content-disposition"]
    assert downloaded.headers["x-content-type-options"] == "nosniff"
    assert downloaded.headers["cache-control"] == "no-store"
    assert peer.get(f"{path}/preview").status_code == 415
    assert peer.get(messages_path(conversation)).json()["items"] == [sent.json()]
    assert send(peer, conversation, "Đã nhận tệp")["attachments"] == []


def test_preview_is_inline_and_matches_image(owner, peer):
    source = image_bytes("png")
    path, _ = sent_file(upload(owner, start_direct(owner, peer), "preview.png", source))
    preview = peer.get(f"{path}/preview")
    assert preview.status_code == 200 and preview.content == source
    assert preview.headers["content-type"] == "image/png"
    assert preview.headers["content-disposition"].startswith("inline;")
    assert preview.headers["x-content-type-options"] == "nosniff"


def test_sha256_matches_source_and_file_on_disk_without_exposing_key(owner, peer):
    source = pdf_bytes()
    _, public = sent_file(upload(owner, start_direct(owner, peer), "source.pdf", source))
    with owner.client.app.state.session_factory() as db:
        file = db.get(Attachment, UUID(public["id"]))
        assert file.sha256 == hashlib.sha256(source).hexdigest()
        assert file.storage_key != file.id.hex
        assert "storage_key" not in public and "sha256" not in public
        physical, = physical_files(owner)
        assert physical.relative_to(owner.client.app.state.storage.root).as_posix() == file.storage_key
        assert source not in physical.read_bytes()
        with owner.client.app.state.storage.open(file.storage_key) as stream:
            assert hashlib.file_digest(stream, 'sha256').hexdigest() == file.sha256


def test_recipient_receives_attachment_realtime_once_and_can_fetch_it(owner, peer):
    conversation = start_direct(owner, peer)
    key = str(uuid4())
    with peer.socket() as receiver:
        result = upload(owner, conversation, "archive.zip", zip_bytes({"a.txt": "zip"}), key=key)
        path, public = sent_file(result)
        event = receiver.receive_json()
        assert event == {"type": "message.new", "conversation_id": conversation, "message": result.json()}
        assert event["message"]["attachments"] == [public]
        assert receiver.receive_json()["type"] == "conversation.updated"
        assert upload(owner, conversation, "archive.zip", zip_bytes({"a.txt": "zip"}), key=key).json() == result.json()
        next_message = send(owner, conversation, "Sau tệp")
        assert receiver.receive_json()["message"]["id"] == next_message["id"]
    assert peer.get(f"{path}/download").status_code == 200


def test_group_file_realtime_and_history_survive_offline_recipient(owner, peer):
    group, _ = create(owner, peer)
    group_id = thread(group)
    with peer.socket() as receiver:
        uploaded = upload(owner, group_id, "nhom.png", image_bytes("png"))
        path, _ = sent_file(uploaded)
        assert receiver.receive_json()["message"] == uploaded.json()
        assert receiver.receive_json()["type"] == "conversation.updated"
    assert peer.post("/api/auth/logout").status_code == 204
    later = upload(owner, group_id, "file.pdf", pdf_bytes())
    later_path, _ = sent_file(later)
    returning = sign_in(owner.client, peer.credentials)
    assert returning.get(messages_path(group_id)).json()["items"] == [uploaded.json(), later.json()]
    assert returning.get(f"{path}/preview").status_code == 200
    assert returning.get(f"{later_path}/download").content == pdf_bytes()
    assert send(returning, group_id, "Đã nhận cả hai tệp")["attachments"] == []


def test_outsider_cannot_download_or_see_metadata(owner, peer, outsider):
    path, _ = sent_file(upload(owner, start_direct(owner, peer), "file.pdf", pdf_bytes()))
    assert outsider.get(path).status_code == 404
    assert outsider.get(f"{path}/download").status_code == 404


def test_outsider_cannot_preview_even_with_valid_attachment_id(owner, peer, outsider):
    path, _ = sent_file(upload(owner, start_direct(owner, peer), "ảnh.png", image_bytes("png")))
    assert outsider.get(f"{path}/preview").status_code == 404


def test_removed_member_cannot_download_existing_or_new_group_files(owner, peer):
    group, _ = create(owner, peer)
    earlier, _ = sent_file(upload(owner, thread(group), "earlier.pdf", pdf_bytes()))
    assert remove(owner, group, peer).status_code == 204
    newer, _ = sent_file(upload(owner, thread(group), "newer.pdf", pdf_bytes()))
    assert peer.get(f"{earlier}/download").status_code == 404
    assert peer.get(f"{newer}/download").status_code == 404
    assert upload(peer, thread(group), "denied.pdf", pdf_bytes()).status_code == 404


def test_rejoined_member_can_recover_authorized_attachments_but_not_the_gap(owner, peer):
    group, _ = create(owner)
    path, _ = sent_file(upload(owner, thread(group), "before.png", image_bytes("png")))
    assert add(owner, group, peer).status_code == 200
    assert peer.get(path).status_code == 404
    assert peer.get(f"{path}/download").status_code == 404
    assert peer.get(f"{path}/preview").status_code == 404
    during, _ = sent_file(upload(owner, thread(group), "during.pdf", pdf_bytes()))
    assert peer.get(f"{during}/download").status_code == 200
    assert remove(owner, group, peer).status_code == 204
    gap, _ = sent_file(upload(owner, thread(group), "gap.pdf", pdf_bytes()))
    assert add(owner, group, peer).status_code == 200
    assert peer.get(f"{during}/download").status_code == 200
    assert peer.get(f"{gap}/download").status_code == 404


def test_locked_account_cannot_upload_download_or_preview(owner, peer):
    conversation = start_direct(owner, peer)
    path, _ = sent_file(upload(owner, conversation, "preview.png", image_bytes("png")))
    assert owner.post(f"{ADMIN}/{peer.id}/lock").status_code == 200
    assert upload(peer, conversation, "locked.pdf", pdf_bytes()).status_code == 401
    assert peer.get(f"{path}/download").status_code == 401
    assert peer.get(f"{path}/preview").status_code == 401


def test_executable_extensions_rejected_even_for_valid_pdf_bytes(owner, peer):
    conversation = start_direct(owner, peer)
    for extension in ("exe", "bat", "cmd", "ps1", "js", "svg", "html"):
        assert upload(owner, conversation, f"forbidden.{extension}", pdf_bytes(), "application/pdf").status_code == 415
    assert not physical_files(owner)


def test_claimed_mime_and_extension_cannot_spoof_file_content(owner, peer):
    conversation = start_direct(owner, peer)
    source = image_bytes("png")
    assert upload(owner, conversation, "mismatch.pdf", source, "application/pdf").status_code == 415
    assert upload(owner, conversation, "mismatch.png", source, "application/pdf").status_code == 415
    assert upload(owner, conversation, "mismatch.docx", office_bytes("xlsx")).status_code == 415
    assert upload(owner, conversation, "page.txt", b"<html><body>Document</body></html>").status_code == 415
    assert physical_files(owner) == []


def test_backend_enforces_real_size_and_file_count(owner, peer):
    conversation = start_direct(owner, peer)
    settings = owner.client.app.state.settings
    settings.max_upload_bytes = 12
    settings.max_upload_files = 2
    assert owner.get(f"{ATTACHMENTS}/limits").json()["max_file_size"] == 12
    assert upload(owner, conversation, "too-big.txt", b"abcdefghijklm").status_code == 413
    content = [("files", (f"note{index}.txt", b"ok", "text/plain")) for index in range(3)]
    assert owner.post(f"{CONVERSATIONS}/{conversation}/attachments", files=content).status_code == 413
    boundary = "request-limit-5"
    chunked = iter([f"--{boundary}\r\nContent-Disposition: form-data; name=\"files\"; filename=\"x.txt\"\r\n"
                    "\r\n".encode() + b"x" * 70_000])
    response = owner.post(f"{CONVERSATIONS}/{conversation}/attachments", content=chunked)
    assert response.status_code == 415  # The request has no multipart content type.
    response = owner.client.post(
        f"{CONVERSATIONS}/{conversation}/attachments",
        headers={**owner.headers, "Content-Type": f"multipart/form-data; boundary={boundary}"},
        content=iter([b"x" * 70_000]),
    )
    assert response.status_code == 413
    assert physical_files(owner) == []


def test_interrupted_multipart_leaves_no_message_attachment_or_temporary_file(owner, peer):
    conversation = start_direct(owner, peer)
    boundary = "interrupted-boundary"
    begin = f"--{boundary}\r\nContent-Disposition: form-data; name=\"files\"; filename=\"partial.txt\"\r\n\r\n".encode()
    valid_part_without_final_end = begin + b"first file" + b"\r\n" + begin + b"second file is incomplete"
    response = owner.client.post(
        f"{CONVERSATIONS}/{conversation}/attachments",
        headers={**owner.headers, "Content-Type": f"multipart/form-data; boundary={boundary}"},
        content=valid_part_without_final_end,
    )
    assert response.status_code == 400

    async def receive_disconnect():
        frames = iter([
            {"type": "http.request", "body": begin + b"x" * 300_000, "more_body": True},
            {"type": "http.disconnect"},
        ])
        async def receive():
            return next(frames)
        request = Request({
            "type": "http", "headers": [(b"content-type", f"multipart/form-data; boundary={boundary}".encode())],
        }, receive)
        with pytest.raises(HTTPException, match="interrupted") as error:
            async with parse_upload(request, 500_000, 1):
                pytest.fail("Disconnected bytes were accepted")
        assert error.value.status_code == 400

    asyncio.run(receive_disconnect())
    assert not physical_files(owner)
    assert owner.get(messages_path(conversation)).json()["items"] == []


@pytest.mark.parametrize("name", ["../secret.pdf", r"..\secret.pdf", r"C:\secret.pdf", "CON.pdf"])
def test_filename_traversal_and_device_names_rejected(name, owner, peer):
    conversation = start_direct(owner, peer)
    assert upload(owner, conversation, name, pdf_bytes()).status_code == 422
    assert not physical_files(owner)


def test_storage_key_and_traversal_do_not_grant_http_access(owner, peer):
    path, file = sent_file(upload(owner, start_direct(owner, peer), "file.pdf", pdf_bytes()))
    storage = owner.client.app.state.storage
    with owner.client.app.state.session_factory() as db:
        key = db.get(Attachment, UUID(file["id"])).storage_key
    assert peer.get(f"/data/uploads/{key}").status_code == 404
    assert peer.get(f"{ATTACHMENTS}/{uuid4()}/download?path={key}").status_code == 404
    assert peer.get(f"{path}/download?path=..%2Fsecurechat.sqlite3").content == pdf_bytes()
    with pytest.raises(ValueError):
        storage.exists("../../data/securechat.sqlite3")


def test_retry_same_upload_key_reuses_message_but_changed_content_conflicts(owner, peer):
    conversation = start_direct(owner, peer)
    key = str(uuid4())
    first_upload = upload(owner, conversation, "document.pdf", pdf_bytes(), key=key)
    retry = upload(owner, conversation, "document.pdf", pdf_bytes(), key=key)
    assert first_upload.status_code == retry.status_code == 201
    assert first_upload.json() == retry.json()
    assert upload(owner, conversation, "renamed.pdf", pdf_bytes(), key=key).status_code == 409
    assert len(physical_files(owner)) == 1
    assert len(owner.get(messages_path(conversation)).json()["items"]) == 1


def test_backend_restart_can_download_existing_file(migration):
    config, settings = migration
    command.upgrade(config, "head")
    credentials = {"username": "durable-file", "password": secrets.token_urlsafe(24)}
    with TestClient(create_app(settings), base_url="http://127.0.0.1:8000") as before:
        with before.app.state.session_factory() as db:
            assert bootstrap_admin(db, credentials["username"], "File archive", credentials["password"])
        sender = sign_in(before, credentials)
        recipient = member(sender, "reader", "Người đọc")
        path, _ = sent_file(upload(sender, start_direct(sender, recipient), "durable.pdf", pdf_bytes()))
        headers = recipient.headers
    with TestClient(create_app(settings), base_url="http://127.0.0.1:8000") as after:
        result = after.get(f"{path}/download", headers=headers)
        assert result.status_code == 200
        assert result.content == pdf_bytes()


def test_metadata_error_cleans_physical_file_and_rolls_back_message(owner, peer, monkeypatch):
    conversation = start_direct(owner, peer)
    real_commit = Session.commit

    def fail_metadata(self):
        if any(isinstance(obj, Attachment) for obj in self.identity_map.values()):
            raise SQLAlchemyError("Simulated commit failure")
        real_commit(self)

    monkeypatch.setattr(Session, "commit", fail_metadata)
    assert upload(owner, conversation, "rollback.pdf", pdf_bytes()).status_code == 503
    assert not physical_files(owner)
    with owner.client.app.state.session_factory() as db:
        assert db.scalar(select(func.count()).select_from(Attachment)) == 0
        assert db.scalar(select(func.count()).select_from(Message)) == 0


def test_only_uploader_can_soft_delete_and_recipients_receive_update(owner, peer):
    bin_data = pdf_bytes()
    conversation = start_direct(owner, peer)
    upload_result = upload(owner, conversation, "to-delete.pdf", bin_data)
    path, _ = sent_file(upload_result)
    assert owner.client.delete(path, headers=peer.headers).status_code == 403
    with peer.socket() as receiver:
        assert owner.client.delete(path, headers=owner.headers).status_code == 204
        event = receiver.receive_json()
        assert event["type"] == "message.updated"
        assert event["message"]["id"] == upload_result.json()["id"]
        assert event["message"]["attachments"][0]["deleted_at"]
    assert peer.get(f"{path}/download").status_code == 410
    assert owner.get(messages_path(conversation)).json()["items"][0]["attachments"][0]["deleted_at"]
    physical, = physical_files(owner)
    assert bin_data not in physical.read_bytes()
    with owner.client.app.state.storage.open(physical.relative_to(owner.client.app.state.storage.root).as_posix()) as decoded:
        assert decoded.read() == bin_data


def test_missing_physical_file_returns_gone_for_authorized_recipient(owner, peer):
    path, public = sent_file(upload(owner, start_direct(owner, peer), "lost.pdf", pdf_bytes()))
    with owner.client.app.state.session_factory() as db:
        file = db.get(Attachment, UUID(public["id"]))
        owner.client.app.state.storage.delete(file.storage_key)
    assert peer.get(path + "/download").status_code == 410


def test_storage_does_not_overwrite_existing_key(owner):
    storage = owner.client.app.state.storage
    key = new_storage_key()
    storage.save(key, io.BytesIO(b"first"), content_type="text/plain")
    with pytest.raises(FileExistsError):
        storage.save(key, io.BytesIO(b"second"), content_type="text/plain")
    with storage.open(key) as physical:
        assert physical.read() == b"first"
    assert len(physical_files(owner)) == 1


def test_upgrade_from_day4_preserves_accounts_roles_direct_and_group_history(migration):
    config, settings = migration
    command.upgrade(config, "0004_group_chat")
    credentials = {"username": "existing-admin", "password": secrets.token_urlsafe(24)}
    with TestClient(create_app(settings), base_url="http://127.0.0.1:8000") as server:
        with server.app.state.session_factory() as db:
            seed_historical_user(db, credentials["username"], "Admin hiện có", credentials["password"])
        sender = historical_sign_in(server, credentials)
        member_credentials = {"username": "existing-member", "password": secrets.token_urlsafe(24)}
        with server.app.state.session_factory() as db:
            seed_historical_user(db, member_credentials["username"], "Member hiện có", member_credentials["password"], 'member')
        recipient = historical_sign_in(server, member_credentials)
        direct_id, group_id = str(uuid4()), str(uuid4())
        group_path = f'/api/groups/{group_id}'
        now = utc_now()
        with server.app.state.session_factory.begin() as db:
            actor, peer = sorted((UUID(sender.id), UUID(recipient.id)))
            db.execute(Conversation.__table__.insert(), {
                'id': UUID(direct_id), 'type': 'direct', 'first_user_id': actor, 'second_user_id': peer,
            })
            db.execute(Conversation.__table__.insert(), {'id': UUID(group_id), 'type': 'group'})
            db.execute(GroupInfo.__table__.insert(), {
                'conversation_id': UUID(group_id), 'name': 'Nhóm hiện có', 'created_by': UUID(sender.id),
            })
            db.execute(ConversationMember.__table__.insert(), [
                {'conversation_id': UUID(direct_id), 'user_id': UUID(sender.id), 'role': 'member', 'joined_at': now},
                {'conversation_id': UUID(direct_id), 'user_id': UUID(recipient.id), 'role': 'member', 'joined_at': now},
                {'conversation_id': UUID(group_id), 'user_id': UUID(sender.id), 'role': 'owner', 'joined_at': now},
                {'conversation_id': UUID(group_id), 'user_id': UUID(recipient.id), 'role': 'member', 'joined_at': now},
            ])
            db.execute(Message.__table__.insert(), [
                {"conversation_id": UUID(direct_id), "sender_id": UUID(sender.id),
                 "content": "Tin cá nhân đã lưu", "created_at": now},
                {"conversation_id": UUID(group_id), "sender_id": UUID(sender.id),
                 "content": "Tin nhóm đã lưu", "created_at": now},
            ])
        command.upgrade(config, "head")
        command.check(config)
    destination = settings.sqlite_path.parent / 'encrypted-day4'
    encrypt_legacy.migrate_legacy(settings, destination)
    migrated = settings.model_copy(update={'sqlite_path': destination / 'securechat.sqlite3', 'uploads_path': destination / 'uploads'})
    with TestClient(create_app(migrated), base_url="http://127.0.0.1:8000") as server:
        sender.client = server
        recipient.client = server
        assert sender.get("/api/auth/me").json()["role"] == "admin"
        assert recipient.get("/api/auth/me").json()["role"] == "member"
        assert sender.get(group_path).json()["my_role"] == "owner"
        for conversation_id, content in ((direct_id, "Tin cá nhân đã lưu"), (group_id, "Tin nhóm đã lưu")):
            message, = recipient.get(messages_path(conversation_id)).json()["items"]
            assert message["content"] == content and message["attachments"] == []


def save_browser_assets(directory: Path):
    directory.mkdir(parents=True, exist_ok=True)
    (directory / "Bàn giao công việc.pdf").write_bytes(pdf_bytes())
    (directory / "Biên bản nhóm.docx").write_bytes(office_bytes("docx"))
    (directory / "Tiến độ.xlsx").write_bytes(office_bytes("xlsx"))
