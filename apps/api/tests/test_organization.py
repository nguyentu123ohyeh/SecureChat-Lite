import secrets
import sqlite3
from uuid import uuid4

from alembic import command

from app.db.session import build_engine
from sqlalchemy import event
from sqlalchemy.orm import Session
from test_chat import chat_admin, member, seed_historical_user, sign_in  # noqa: F401


ADMIN = '/api/admin/departments'
CATALOG = '/api/organization'


def change(actor, method, path, **kwargs):
    return actor.client.request(method, path, headers=actor.headers, **kwargs)


def test_department_roles_and_links_never_grant_group_access(chat_admin):
    manager = member(chat_admin, 'dept-manager', 'Quản lý mẫu')
    employee = member(chat_admin, 'dept-employee', 'Nhân viên mẫu')
    outside = member(chat_admin, 'dept-outside', 'Ngoài phòng')
    group = outside.post('/api/groups', json={'name': 'Nhóm tổng hợp', 'member_ids': [employee.id]}).json()['id']
    outside.post(f'/api/conversations/{group}/messages', json={'content': 'Dữ liệu tổng hợp'})
    created = chat_admin.post(ADMIN, json={'name': '  Kỹ thuật ', 'description': 'Phòng ban tổng hợp'})
    assert created.status_code == 201
    department = created.json()['id']
    path = f'{ADMIN}/{department}'
    assert change(chat_admin, 'PUT', f'{path}/members/{manager.id}', json={'role': 'manager'}).status_code == 204
    assert change(chat_admin, 'PUT', f'{path}/members/{employee.id}', json={'role': 'member'}).status_code == 204
    assert change(chat_admin, 'PUT', f'{path}/groups/{group}').status_code == 204
    assert outside.get(CATALOG).json()['departments'] == []
    assert employee.get(CATALOG).json()['departments'][0]['conversation_ids'] == [group]
    assert manager.get(CATALOG).json()['departments'][0]['conversation_ids'] == []
    assert manager.get(f'/api/conversations/{group}/messages').status_code == 404
    assert chat_admin.get(f'/api/conversations/{group}/messages').status_code == 404
    roster = f'{CATALOG}/departments/{department}/members'
    assert {item['id'] for item in manager.get(roster).json()} == {manager.id, employee.id}
    assert employee.get(roster).status_code == 404
    assert change(manager, 'PUT', f'{path}/members/{outside.id}', json={'role': 'manager'}).status_code == 403
    assert change(chat_admin, 'PUT', path, json={'name': 'Kỹ thuật', 'archived': True}).status_code == 204
    assert manager.get(roster).status_code == 404
    assert employee.get(CATALOG).json()['departments'] == []
    assert employee.get(f'/api/conversations/{group}/messages').status_code == 200
    assert chat_admin.get(path).json()['groups'][0]['id'] == group


def test_folders_are_private_realtime_and_survive_reconnect(chat_admin):
    owner = member(chat_admin, 'folder-owner', 'Chủ thư mục')
    peer = member(chat_admin, 'folder-peer', 'Thành viên chat')
    direct = owner.post('/api/conversations/direct', json={'user_id': peer.id}).json()['id']
    first = owner.post('/api/folders', json={'name': 'Khẩn'}).json()['id']
    second = owner.post('/api/folders', json={'name': 'Dự án'}).json()['id']
    with owner.socket() as socket:
        assert change(owner, 'PUT', f'/api/folders/{first}/conversations/{direct}').status_code == 204
        assert socket.receive_json() == {'type': 'conversations.invalidated'}
    assert change(owner, 'PUT', f'/api/folders/{second}/conversations/{direct}').status_code == 204
    assert change(owner, 'PUT', '/api/folders/order', json={'ids': [second, first]}).status_code == 204
    assert change(owner, 'PUT', '/api/folders/order', json={'ids': [first, first]}).status_code == 409
    assert change(owner, 'PATCH', f'/api/folders/{second}', json={'name': 'Dự án mới'}).status_code == 204
    assert change(peer, 'PATCH', f'/api/folders/{first}', json={'name': 'Khác'}).status_code == 404
    assert peer.get(CATALOG).json()['folders'] == []
    stranger_group = chat_admin.post('/api/groups', json={'name': 'Nhóm riêng', 'member_ids': [peer.id]}).json()['id']
    assert change(owner, 'PUT', f'/api/folders/{first}/conversations/{stranger_group}').status_code == 404
    other_device = sign_in(owner.client, owner.credentials)
    ordered = other_device.get(CATALOG).json()['folders']
    assert [(item['id'], item['conversation_ids']) for item in ordered] == [(second, [direct]), (first, [direct])]
    assert ordered[0]['name'] == 'Dự án mới'
    assert change(owner, 'DELETE', f'/api/folders/{first}').status_code == 204
    assert owner.get(f'/api/conversations/{direct}/messages').status_code == 200
    assert owner.get(CATALOG).json()['folders'][0]['conversation_ids'] == [direct]


def test_staging_schema_upgrade_preserves_existing_rows(migration):
    config, settings = migration
    command.upgrade(config, '0011_notification_controls')
    engine = build_engine(settings)
    try:
        with Session(engine) as db:
            seed_historical_user(db, 'previous-admin', 'Admin mẫu', secrets.token_urlsafe(24))
    finally:
        engine.dispose()
    with sqlite3.connect(settings.sqlite_path) as db:
        query = 'SELECT id, username, password_hash, display_name, role, is_active, created_at, updated_at FROM users'
        before = db.execute(query).fetchall()
    command.upgrade(config, 'head')
    command.check(config)
    with sqlite3.connect(settings.sqlite_path) as db:
        assert db.execute(query).fetchall() == before
        assert db.execute('PRAGMA integrity_check').fetchall() == [('ok',)]
        assert db.execute('PRAGMA foreign_key_check').fetchall() == []


def test_batch_folder_membership_is_atomic_private_and_idempotent(chat_admin):
    owner = member(chat_admin, 'batch-owner', 'Folder owner')
    peer = member(chat_admin, 'batch-peer', 'Folder peer')
    direct = owner.post('/api/conversations/direct', json={'user_id': peer.id}).json()['id']
    group = owner.post('/api/groups', json={'name': 'Fixture group', 'member_ids': [peer.id]}).json()['id']
    missing = str(uuid4())
    assert owner.post('/api/folders', json={'name': 'Invalid', 'conversation_ids': [direct, missing]}).status_code == 404
    assert owner.get(CATALOG).json()['folders'] == []
    with owner.socket() as socket:
        created = owner.post('/api/folders', json={'name': 'Priority', 'icon': 'star', 'conversation_ids': [direct, direct]})
        assert created.status_code == 201
        folder = created.json()
        assert folder['icon'] == 'star'
        assert folder['conversation_ids'] == [direct]
        assert socket.receive_json() == {'type': 'conversations.invalidated'}
    path = f"/api/folders/{folder['id']}/memberships"
    assert change(peer, 'PATCH', path, json={'add': [group]}).status_code == 404
    assert change(owner, 'PATCH', path, json={'add': [group, missing], 'remove': [direct]}).status_code == 404
    assert owner.get(CATALOG).json()['folders'][0]['conversation_ids'] == [direct]
    assert change(owner, 'PATCH', path, json={'add': [group], 'remove': [group]}).status_code == 422
    for _ in range(2):
        assert change(owner, 'PATCH', path, json={'add': [group], 'remove': [direct]}).status_code == 204
    assert owner.get(CATALOG).json()['folders'][0]['conversation_ids'] == [group]
    assert owner.get(f'/api/conversations/{direct}/messages').status_code == 200


def test_folder_icons_migrate_with_existing_links(migration):
    config, settings = migration
    command.upgrade(config, '0013_chat_organization')
    engine = build_engine(settings)
    try:
        with Session(engine) as db:
            seed_historical_user(db, 'folder-migration', 'Migration fixture', secrets.token_urlsafe(24))
    finally:
        engine.dispose()
    folder = uuid4().hex
    with sqlite3.connect(settings.sqlite_path) as db:
        db.execute("INSERT INTO personal_folders (id, user_id, name, position) SELECT ?, id, 'Existing', 4 FROM users", (folder,))
        db.commit()
    command.upgrade(config, 'head')
    with sqlite3.connect(settings.sqlite_path) as db:
        assert db.execute('SELECT id, name, position, icon FROM personal_folders').fetchone() == (folder, 'Existing', 4, 'folder')
        assert db.execute('PRAGMA foreign_key_check').fetchall() == []


def test_directory_batches_unread_mentions(chat_admin):
    actor = member(chat_admin, 'directory-viewer', 'Người đọc mẫu')
    engine = actor.client.app.state.session_factory.kw['bind']
    statements = []

    def track_sql(_conn, _cursor, statement, _parameters, _context, _many):
        if statement.lstrip().upper().startswith('SELECT'):
            statements.append(statement)

    def directory():
        event.listen(engine, 'before_cursor_execute', track_sql)
        try:
            response = actor.get('/api/conversations')
            assert response.status_code == 200
            return response.json(), len(statements)
        finally:
            event.remove(engine, 'before_cursor_execute', track_sql)
            statements.clear()

    def add_group(index):
        group = chat_admin.post('/api/groups', json={'name': f'Nhóm tổng hợp {index}', 'member_ids': [actor.id]}).json()['id']
        message = chat_admin.post(f'/api/conversations/{group}/messages', json={'content': '@directory-viewer Tin tổng hợp'})
        assert message.status_code == 201
        return group, message.json()['id']

    expected = dict([add_group(0)])
    _, initial_queries = directory()
    for index in range(1, 12):
        group, mention = add_group(index)
        expected[group] = mention
    rows, many_queries = directory()
    assert many_queries == initial_queries
    assert {item['id']: item['unread_mention_id'] for item in rows} == expected
