"""Phase 4: playbooks, section headings, and the tier-2 rule-lookup tool. No network."""
import json
from types import SimpleNamespace

from stack_sage.judge import playbooks as pb
from stack_sage.judge.lookup import run_tool
from stack_sage.judge.pipeline import Judge
from tests.judge.test_pipeline import (  # noqa: F401
    PLAN,
    FakeClient,
    _completion,
    _ruling,
    cards,
    cr,
)


def test_every_playbook_rule_exists(cr):  # noqa: F811
    for p in pb.PLAYBOOKS:
        assert p.rules(), p.key
        missing = [n for n in p.rules() if not cr.exists(n)]
        assert not missing, (p.key, missing)


def test_select_prefers_rule_sections_then_words():
    got = pb.select("Does the creature die?", ["613.8a", "613.7"])
    assert got[0].key == "layers"
    assert "sba" in [p.key for p in got]  # "die" matches the SBA words
    assert pb.select("hello", []) == []
    assert pb.render([]) == ""


def test_run_tool_get_rule_and_search(cr):  # noqa: F811
    text, shown = run_tool(cr, "get_rule", {"number": "613.8"})
    assert shown[0] == "613.8" and "613.8a" in shown and "depend" in text
    assert run_tool(cr, "get_rule", {"number": "999.9"})[1] == []
    text, shown = run_tool(cr, "search_rules", {"query": "trample lethal damage blocking creature"})
    assert any(s.startswith("702.19") for s in shown)


async def test_context_gets_headings_and_playbooks(cr, cards):  # noqa: F811
    client = FakeClient([_completion(PLAN), _completion(_ruling())])
    judge = Judge(cr, cards, client, model="gpt-5.4-mini", use_embeddings=False, playbooks=True, section_headings=True)
    await judge.answer("Blood Moon and Urborg: are lands Swamps?")
    context = client.requests[1]["messages"][-1]["content"]
    assert "— 613. Interaction of Continuous Effects —" in context
    assert "PLAYBOOKS" in context and "Continuous effects and layers:" in context


def _tool_call_completion(name, args, call_id="c1"):
    tc = SimpleNamespace(id=call_id, function=SimpleNamespace(name=name, arguments=json.dumps(args)))
    return SimpleNamespace(
        model="gpt-test",
        usage=SimpleNamespace(prompt_tokens=10, completion_tokens=5, prompt_tokens_details=None),
        choices=[SimpleNamespace(finish_reason="tool_calls", message=SimpleNamespace(content=None, tool_calls=[tc]))],
    )


async def test_tier2_can_look_up_and_cite_a_rule_it_was_not_given(cr, cards):  # noqa: F811
    # tier 2 looks up 702.19b (not retrieved for this question) and cites it
    tier2 = _ruling(
        ruling="Yes. A.",
        citations=[{"rule": "702.19b", "quote": "first assigns damage to the creature(s) blocking it", "why": "trample"}],
    )
    responses = [
        _completion(PLAN),
        _completion(_ruling(ruling="Yes. A.")),
        _completion(_ruling(ruling="No. B.")),
        _completion(_ruling(ruling="Yes. A.")),
        _tool_call_completion("get_rule", {"number": "702.19b"}),
        _completion(tier2),
    ]
    client = FakeClient(responses)
    judge = Judge(
        cr, cards, client, model="gpt-5.4-mini", use_embeddings=False,
        samples=3, escalate_model="gpt-6.1-sol", lookup_tool=True,
    )
    res = await judge.answer("Blood Moon and Urborg?")
    assert "tools" in client.requests[4] and client.requests[5]["messages"][-1]["role"] == "tool"
    assert res.trace["looked_up"] == ["702.19b"]
    assert [c.rule for c in res.citations] == ["702.19b"]
    assert res.trace["citation_problems"] == []
