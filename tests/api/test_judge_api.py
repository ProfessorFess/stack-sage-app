"""The judge API end to end with a stand-in judge: streaming events, stored history, errors, rule text."""
import json

import pytest

from stack_sage.judge import pipeline
from stack_sage.judge.pipeline import Citation, JudgeResult, JudgeUnavailable


def _events(body: str) -> list[tuple[str, dict]]:
    out = []
    for block in body.strip().split("\n\n"):
        lines = dict(line.split(": ", 1) for line in block.splitlines() if ": " in line)
        out.append((lines["event"], json.loads(lines["data"])))
    return out


class StubJudge:
    def __init__(self, result=None, exc=None):
        self.result, self.exc, self.calls = result, exc, []

    async def answer(self, question, history=None, on_stage=None, **_):
        self.calls.append((question, history))
        if on_stage:
            await on_stage("reading", {})
            await on_stage("ruling", {"rules": 3})
        if self.exc:
            raise self.exc
        return self.result


@pytest.fixture
def stub(monkeypatch):
    holder = {}

    async def shared(cls=None, **_):
        return holder["judge"]

    monkeypatch.setattr(pipeline.Judge, "shared", classmethod(lambda cls, **kw: shared()))
    return holder


RESULT = JudgeResult(
    ruling="Yes. It dies.",
    explanation="3 damage is lethal to a 3/3.",
    citations=[Citation(rule="704.5g", text="A creature with lethal damage is destroyed.", why="lethal damage")],
    trace={"model": "stub", "timing_s": {"plan": 0.1}, "retrieved": 3},
)


async def test_ask_streams_ruling_and_stores_conversation(async_client, stub):
    stub["judge"] = StubJudge(RESULT)
    r = await async_client.post("/judge/ask", json={"message": "Does Lightning Bolt kill a 3/3?"})
    assert r.status_code == 200
    ev = _events(r.text)
    names = [e for e, _ in ev]
    assert names[0] == "meta" and names[-2:] == ["ruling", "done"]
    assert "stage" in names
    ruling = dict(ev)["ruling"]
    assert ruling["ruling"] == "Yes. It dies."
    assert ruling["citations"][0]["rule"] == "704.5g"
    assert "trace" not in ruling and ruling["meta"]["model"] == "stub"
    convo_id = dict(ev)["meta"]["conversation_id"]

    # the conversation and both messages were stored
    listed = (await async_client.get("/judge/conversations")).json()
    assert any(c["id"] == convo_id for c in listed)
    convo = (await async_client.get(f"/judge/conversations/{convo_id}")).json()
    assert [m["role"] for m in convo["messages"]] == ["user", "assistant"]
    assert convo["messages"][1]["ruling"]["message_id"] == ruling["message_id"]


async def test_follow_up_passes_history(async_client, stub):
    stub["judge"] = j = StubJudge(RESULT)
    first = _events((await async_client.post("/judge/ask", json={"message": "Does Bolt kill a 3/3?"})).text)
    convo_id = dict(first)["meta"]["conversation_id"]
    await async_client.post("/judge/ask", json={"message": "What about a 4/4?", "conversation_id": convo_id})
    _, history = j.calls[-1]
    assert [m["role"] for m in history] == ["user", "assistant"]
    assert history[0]["content"] == "Does Bolt kill a 3/3?"


async def test_judge_failure_becomes_retryable_error_event(async_client, stub):
    stub["judge"] = StubJudge(exc=JudgeUnavailable("bad json"))
    ev = _events((await async_client.post("/judge/ask", json={"message": "Anything?"})).text)
    assert ev[-1][0] == "error"
    assert "try asking again" in ev[-1][1]["message"]


async def test_unknown_conversation_is_an_error_event(async_client, stub):
    stub["judge"] = StubJudge(RESULT)
    ev = _events(
        (await async_client.post("/judge/ask", json={"message": "Hi", "conversation_id": "00000000-0000-0000-0000-000000000000"})).text
    )
    assert ev == [("error", {"message": "Conversation not found."})]


async def test_empty_message_is_rejected(async_client):
    r = await async_client.post("/judge/ask", json={"message": ""})
    assert r.status_code == 422


async def test_rule_lookup(async_client):
    r = await async_client.get("/judge/rules/702.19")
    assert r.status_code == 200
    body = r.json()
    assert body["rule"] == "702.19" and body["title"]
    assert any(s["rule"] == "702.19b" for s in body["subrules"])


async def test_rule_lookup_normalizes_and_404s(async_client):
    assert (await async_client.get("/judge/rules/702.19b.")).status_code == 200
    assert (await async_client.get("/judge/rules/999.9")).status_code == 404
