"""Reporting a wrong ruling: stored with a snapshot, scoped to the reporting user."""
import uuid
from datetime import datetime, timedelta, timezone

from sqlalchemy import select

from stack_sage.db.models import Conversation, JudgeFeedback, JudgeMessage


async def _ruling(db_session, user):
    convo = Conversation(user_id=user.id, kind="judge", title="Bolt vs 3/3")
    db_session.add(convo)
    await db_session.flush()
    now = datetime.now(timezone.utc)
    db_session.add(JudgeMessage(conversation_id=convo.id, role="user", content="Does Bolt kill a 3/3?", created_at=now))
    msg = JudgeMessage(
        conversation_id=convo.id,
        role="assistant",
        content="Yes.",
        payload={"ruling": "Yes.", "citations": [], "cards": [{"name": "Lightning Bolt"}]},
        created_at=now + timedelta(seconds=1),
    )
    db_session.add(msg)
    await db_session.flush()
    return msg


async def test_report_ruling(async_client, db_session, test_user):
    msg = await _ruling(db_session, test_user)
    r = await async_client.post("/judge/feedback", json={"message_id": str(msg.id), "note": "It has 3 toughness."})
    assert r.status_code == 201
    fb = (await db_session.execute(select(JudgeFeedback).where(JudgeFeedback.id == uuid.UUID(r.json()["id"])))).scalar_one()
    assert fb.question == "Does Bolt kill a 3/3?"
    assert fb.ruling["ruling"] == "Yes."
    assert fb.note == "It has 3 toughness."


async def test_report_unknown_ruling_is_404(async_client):
    r = await async_client.post("/judge/feedback", json={"message_id": str(uuid.uuid4())})
    assert r.status_code == 404


async def test_conversation_messages_include_ids(async_client, db_session, test_user):
    msg = await _ruling(db_session, test_user)
    r = await async_client.get(f"/judge/conversations/{msg.conversation_id}")
    assert r.status_code == 200
    assistant = [m for m in r.json()["messages"] if m["role"] == "assistant"][0]
    assert assistant["ruling"]["message_id"] == str(msg.id)
