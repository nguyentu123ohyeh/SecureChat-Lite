import json
import math
import time
from datetime import timedelta
from uuid import UUID, uuid4

from sqlalchemy import event

from app.core.encryption import seal_message
from app.db.base import utc_now
from app.models.chat import Message
from test_chat import messages_path, send, start_direct
from test_day13 import participants  # noqa: F401
from test_groups import add, create, thread


def seed_history(client, conversation, author, *, replies):
    conversation, author = UUID(conversation), UUID(author)
    start = utc_now() - timedelta(minutes=3)
    with client.client.app.state.session_factory() as db:
        original_ids = []
        for index in range(40):
            identifier = uuid4()
            original_ids.append(identifier)
            db.add(Message(id=identifier, conversation_id=conversation, sender_id=author,
                           created_at=start + timedelta(seconds=index),
                           content=seal_message(db.info['data_keys'], identifier, conversation, f'Original {index}')))
        db.flush()
        for index in range(40):
            identifier = uuid4()
            db.add(Message(id=identifier, conversation_id=conversation, sender_id=author,
                           reply_to_id=original_ids[index] if replies else None,
                           created_at=start + timedelta(seconds=40 + index),
                           content=seal_message(db.info['data_keys'], identifier, conversation, f'Newest {index}')))
        db.commit()


def test_history_query_count_and_latency(participants):
    _, alice, bob = participants
    for replies in (False, True):
        # Use a different thread for each fixture so the 40 newest records are deterministic.
        if replies:
            group, _ = create(alice, bob)
            conversation = thread(group)
        else:
            conversation = start_direct(alice, bob)
        seed_history(alice, conversation, alice.id, replies=replies)
        query_count = 0

        def count(*_):
            nonlocal query_count
            query_count += 1

        with alice.client.app.state.session_factory() as db:
            engine = db.get_bind()
        path = messages_path(conversation)
        # Group ACL only allows messages inside its membership window.
        if replies:
            with alice.client.app.state.session_factory() as db:
                from app.models.chat import ConversationMember
                from sqlalchemy import update
                db.execute(update(ConversationMember).where(ConversationMember.conversation_id == UUID(conversation))
                           .values(joined_at=utc_now() - timedelta(minutes=5)))
                db.commit()
        for _ in range(5):
            assert bob.get(path).status_code == 200
        samples = []
        event.listen(engine, 'before_cursor_execute', count)
        try:
            for _ in range(60):
                measured_at = time.perf_counter()
                response = bob.get(path)
                samples.append((time.perf_counter() - measured_at) * 1000)
                assert response.status_code == 200
                items = response.json()['items']
                assert [item['content'] for item in items] == [f'Newest {i}' for i in range(40)]
                assert [item['reply']['content'] if item['reply'] else None for item in items] == [
                    f'Original {i}' if replies else None for i in range(40)]
        finally:
            event.remove(engine, 'before_cursor_execute', count)
        samples.sort()
        print(json.dumps({'replies': replies, 'samples': len(samples), 'sql_per_request': query_count / len(samples),
                          **{f'p{pct}_ms': round(samples[math.ceil(len(samples) * pct / 100) - 1], 2)
                             for pct in (50, 95, 99)}}))


def test_history_reply_preview_preserves_membership_and_hide(participants):
    admin, alice, bob = participants
    group, _ = create(alice, bob)
    conversation = thread(group)
    source = send(alice, conversation, 'Original fixture')
    assert add(alice, group, admin).status_code == 200
    path = messages_path(conversation)
    response = alice.post(path, json={'content': 'Reply fixture', 'reply_to_id': source['id']})
    assert response.status_code == 201
    identifier = response.json()['id']

    def item(viewer):
        page = viewer.get(path)
        assert page.status_code == 200
        return next(row for row in page.json()['items'] if row['id'] == identifier)

    assert item(bob)['reply']['id'] == source['id']
    assert item(admin)['has_reply'] and item(admin)['reply'] is None
    assert bob.client.delete(f"{path}/{source['id']}", headers=bob.headers).status_code == 204
    assert item(bob)['has_reply'] and item(bob)['reply'] is None
