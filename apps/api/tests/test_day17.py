import pytest

from test_chat import messages_path, send
from test_day13 import participants  # noqa: F401
from test_groups import add, create, edit, remove, role, thread
from test_attachments import image_bytes


def test_identical_avatar_retry_records_one_activity(participants):
    _, owner, peer = participants
    route, _ = create(owner, peer)
    history = messages_path(thread(route)) + '?include_events=true'
    image = image_bytes('png')
    assert owner.post(route + '/avatar', content=image).status_code == 200
    assert owner.post(route + '/avatar', content=image).status_code == 200
    activities = peer.get(history).json()['items']
    assert sum('đổi ảnh đại diện' in item['content'] for item in activities if item['system']) == 1


@pytest.mark.parametrize(('action', 'phrase'), [
    ('create', 'đã tạo nhóm'),
    ('add', 'đã thêm'),
    ('leave', 'đã rời nhóm'),
    ('remove', 'khỏi nhóm'),
    ('rename', 'đã đổi tên nhóm'),
    ('pin', 'đã ghim'),
    ('unpin', 'đã bỏ ghim'),
    ('promote', 'đã cấp quyền quản trị nhóm'),
    ('demote', 'đã thu hồi quyền quản trị nhóm'),
])
def test_group_activity_persists_with_actor_and_visibility(participants, action, phrase):
    third, owner, peer = participants
    route, _ = create(owner, peer, *([] if action in ('create', 'add') else [third]))
    cid = thread(route)
    actions = {
        'add': lambda: add(owner, route, third),
        'leave': lambda: third.post(route + '/leave'),
        'remove': lambda: remove(owner, route, third),
        'rename': lambda: edit(owner, route, 'Nhóm thử Day 17'),
        'promote': lambda: role(owner, route, third, 'admin'),
        'demote': lambda: role(owner, route, third, 'member'),
    }
    if action in ('pin', 'unpin'):
        item = send(owner, cid, 'Tin ghim thử')
        pin = f'/api/conversations/{cid}/pins/{item["id"]}'
        assert owner.post(pin, json={'notify': False}).status_code == 204
        if action == 'unpin':
            assert owner.client.delete(pin, headers=owner.headers).status_code == 204
    elif action != 'create':
        if action == 'demote':
            assert role(owner, route, third, 'admin').status_code == 200
        assert actions[action]().status_code in (200, 204)
    path = messages_path(cid) + '?include_events=true'
    event, = [row for row in peer.get(path).json()['items'] if row['system'] and phrase in row['content']]
    assert event['sender']['id'] == (third.id if action == 'leave' else owner.id)
    assert event['created_at']
    assert event['id'] in {row['id'] for row in owner.get(path).json()['items']}
    if action in ('create', 'leave', 'remove'):
        history = third.get(path)
        assert history.status_code in (200, 404)
        if history.status_code == 200:
            assert event['id'] not in {row['id'] for row in history.json()['items']}
    if action == 'add':
        assert event['id'] in {row['id'] for row in third.get(path).json()['items']}
