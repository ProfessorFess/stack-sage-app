"""Judge pipeline with a fake OpenAI client and offline card data: no network, no database."""
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from stack_sage.judge.cards import CardStore
from stack_sage.judge.cr import ComprehensiveRules
from stack_sage.judge.pipeline import Judge, JudgeUnavailable, _concept_rules

ROOT = Path(__file__).resolve().parents[2]


def _completion(payload: dict | str, finish: str = "stop"):
    content = payload if isinstance(payload, str) else json.dumps(payload)
    return SimpleNamespace(
        model="gpt-test",
        usage=SimpleNamespace(prompt_tokens=10, completion_tokens=5, prompt_tokens_details=None),
        choices=[SimpleNamespace(finish_reason=finish, message=SimpleNamespace(content=content))],
    )


class FakeClient:
    """Returns queued responses for chat.completions.create and records the requests."""

    def __init__(self, responses):
        self.responses = list(responses)
        self.requests = []
        self.chat = SimpleNamespace(completions=SimpleNamespace(create=self._create))

    async def _create(self, **kwargs):
        self.requests.append(kwargs)
        return self.responses.pop(0)


PLAN = {
    "cards": ["Blood Moon", "Urborg, Tomb of Yawgmoth"],
    "keywords": [],
    "concepts": ["layers", "dependency"],
    "sections": ["305", "613"],
    "rules": ["613.8", "305.7"],
    "queries": ["effect sets land subtype loses abilities"],
}


def _ruling(**over):
    base = {
        "needs_clarification": False,
        "clarifying_question": "",
        "ruling": "No. Lands are not Swamps.",
        "explanation": "Blood Moon makes Urborg a Mountain (305.7), so its ability is gone.",
        "citations": [{"rule": "305.7", "why": "sets land type"}, {"rule": "613.8a", "why": "dependency"}],
        "assumptions": [],
        "confidence": "high",
    }
    base.update(over)
    return base


@pytest.fixture(scope="module")
def cr():
    return ComprehensiveRules(ROOT / "data" / "comprehensive_rules.txt")


@pytest.fixture
def cards():
    return CardStore(ROOT / "evals" / "data" / "cards.json", offline=True)


def make_judge(cr, cards, responses):
    client = FakeClient(responses)
    return Judge(cr, cards, client, model="gpt-5.4-mini", use_embeddings=False), client


async def test_answer_end_to_end(cr, cards):
    judge, client = make_judge(cr, cards, [_completion(PLAN), _completion(_ruling())])
    stages = []

    async def on_stage(name, data):
        stages.append(name)

    res = await judge.answer("Blood Moon and Urborg: are lands Swamps?", on_stage=on_stage)
    assert res.ruling.startswith("No.")
    assert [c.rule for c in res.citations] == ["305.7", "613.8a"]
    assert res.citations[0].text.startswith("If an effect sets a land")
    assert {c.name for c in res.cards} == {"Blood Moon", "Urborg, Tomb of Yawgmoth"}
    assert stages == ["reading", "gathering", "ruling"]

    # The reasoning call saw the Oracle text and the governing rules
    system = client.requests[1]["messages"][0]["content"]
    context = client.requests[1]["messages"][-1]["content"]
    assert "Nonbasic lands are Mountains." in context
    assert "305.7" in context
    assert "CORE RULES" in system and "613.8a" in system  # core block lives in the fixed prefix
    assert "613.8a " not in context  # and isn't repeated per question
    assert client.requests[1]["max_completion_tokens"] > 0


async def test_invented_citation_triggers_second_pass(cr, cards):
    bad = _ruling(citations=[{"rule": "999.1", "why": "made up"}], explanation="Per rule 999.1 it works.")
    judge, client = make_judge(cr, cards, [_completion(PLAN), _completion(bad), _completion(_ruling())])
    res = await judge.answer("Blood Moon and Urborg?")
    assert len(client.requests) == 3  # plan, first ruling, high-effort retry
    assert res.trace["passes"] == 2
    assert all(cr.exists(c.rule) for c in res.citations)


async def test_invented_numbers_are_stripped_if_retry_also_invents(cr, cards):
    bad = _ruling(citations=[{"rule": "999.1", "why": "x"}], explanation="See rule 999.1 for this.")
    judge, _ = make_judge(cr, cards, [_completion(PLAN), _completion(bad), _completion(bad)])
    res = await judge.answer("Blood Moon and Urborg?")
    assert "999.1" not in res.explanation
    assert res.citations == []
    assert res.trace["invented_citations"] == ["999.1"]


async def test_truncated_output_is_retried_then_reported(cr, cards):
    judge, _ = make_judge(
        cr, cards, [_completion(PLAN), _completion('{"ruling": "No', finish="length"), _completion("not json")]
    )
    with pytest.raises(JudgeUnavailable):
        await judge.answer("Blood Moon and Urborg?")


async def test_clarification_passthrough(cr, cards):
    plan = {**PLAN, "cards": [], "sections": [], "rules": []}
    ask = _ruling(needs_clarification=True, clarifying_question="Which creature?", citations=[])
    judge, _ = make_judge(cr, cards, [_completion(plan), _completion(ask)])
    res = await judge.answer("Does my creature die?")
    assert res.needs_clarification and res.clarifying_question == "Which creature?"


async def test_gather_pulls_keyword_blocks_and_sections(cr, cards):
    judge, _ = make_judge(cr, cards, [])
    plan = {"cards": [], "keywords": ["trample"], "concepts": ["declaring blockers"], "sections": ["509"],
            "rules": [], "queries": ["can a tapped creature block"]}
    _, rule_ids, trace = await judge.gather("Can a tapped creature block?", plan)
    assert "702.19b" in rule_ids  # trample block
    assert "509.1a" in rule_ids  # section 509 + concept anchor
    assert trace["retrieval_chars"] <= 24_000


def test_concept_matching_uses_stems():
    assert "509.1" in _concept_rules("declaring blockers")
    assert "613.1" in _concept_rules("Layers")
    assert "608.2g" in _concept_rules("casting during resolution")


async def test_wrong_quote_triggers_retry_with_feedback(cr, cards):
    wrong = _ruling(citations=[{"rule": "305.7", "quote": "lands can never be Mountains", "why": "x"}])
    right = _ruling(
        citations=[{"rule": "305.7", "quote": "the land no longer has its old land type", "why": "sets land type"}]
    )
    judge, client = make_judge(cr, cards, [_completion(PLAN), _completion(wrong), _completion(right)])
    res = await judge.answer("Blood Moon and Urborg?")
    assert len(client.requests) == 3
    feedback = client.requests[2]["messages"][-1]["content"]
    assert "does not appear in rule 305.7" in feedback
    assert [c.rule for c in res.citations] == ["305.7"]
    assert res.citations[0].quote.startswith("the land no longer")
    assert res.trace["citation_problems"] == []


async def test_citation_outside_context_is_dropped(cr, cards):
    # 903.8 (commander tax) is a real rule but isn't retrieved for a Blood Moon question
    off = _ruling(citations=[{"rule": "903.8", "quote": "costs an additional {2}", "why": "x"}])
    judge, _ = make_judge(cr, cards, [_completion(PLAN), _completion(off), _completion(off)])
    res = await judge.answer("Blood Moon and Urborg?")
    assert res.citations == []
    assert any("903.8 was not in the excerpts" in p for p in res.trace["citation_problems"])


def test_quote_matching_ignores_case_quotes_and_punctuation():
    from stack_sage.judge.pipeline import _quote_in

    text = "A creature or planeswalker “dies” if it is put into a graveyard from the battlefield."
    assert _quote_in('a creature or planeswalker "dies" if it is put into a graveyard', text)
    assert _quote_in("Put into a graveyard from the battlefield.", text)
    assert not _quote_in("is exiled from the battlefield", text)
    assert not _quote_in("", text)


async def test_tournament_question_is_declined_without_reasoning(cr, cards):
    plan = {**PLAN, "cards": [], "scope": "tournament", "risk": "low"}
    judge, client = make_judge(cr, cards, [_completion(plan)])
    res = await judge.answer("What's the penalty for drawing an extra card at Competitive REL?")
    assert res.scope == "tournament"
    assert "Infraction Procedure Guide" in res.ruling
    assert len(client.requests) == 1  # planner only


async def test_high_risk_question_uses_risk_effort(cr, cards):
    plan = {**PLAN, "scope": "rules", "risk": "high"}
    client = FakeClient([_completion(plan), _completion(_ruling())])
    judge = Judge(cr, cards, client, model="gpt-5.4-mini", use_embeddings=False, reasoning_effort="low", risk_effort="medium")
    res = await judge.answer("Blood Moon and Urborg?")
    assert client.requests[1]["extra_body"] == {"reasoning_effort": "medium"}
    assert res.trace["effort_used"] == "medium"


async def test_low_risk_question_keeps_default_effort(cr, cards):
    plan = {**PLAN, "scope": "rules", "risk": "low"}
    client = FakeClient([_completion(plan), _completion(_ruling())])
    judge = Judge(cr, cards, client, model="gpt-5.4-mini", use_embeddings=False, reasoning_effort="low", risk_effort="medium")
    await judge.answer("Blood Moon and Urborg?")
    assert client.requests[1]["extra_body"] == {"reasoning_effort": "low"}


async def test_review_disagreement_triggers_careful_pass(cr, cards):
    plan = {**PLAN, "scope": "rules", "risk": "high"}
    wrong = _ruling(ruling="Yes. All lands are Swamps.")
    review = {"own_analysis": "Blood Moon applies first.", "agree": False, "problem": "Urborg loses its ability."}
    client = FakeClient([_completion(plan), _completion(wrong), _completion(review), _completion(_ruling())])
    judge = Judge(cr, cards, client, model="gpt-5.4-mini", use_embeddings=False, reasoning_effort="low", self_check=True)
    res = await judge.answer("Blood Moon and Urborg: are lands Swamps?")
    assert res.ruling.startswith("No.")
    assert client.requests[3]["extra_body"] == {"reasoning_effort": "high"}
    assert "second judge" in client.requests[3]["messages"][-1]["content"]
    assert res.trace["review"]["agree"] is False


async def test_review_agreement_keeps_ruling(cr, cards):
    plan = {**PLAN, "scope": "rules", "risk": "high"}
    review = {"own_analysis": "", "agree": True, "problem": ""}
    client = FakeClient([_completion(plan), _completion(_ruling()), _completion(review)])
    judge = Judge(cr, cards, client, model="gpt-5.4-mini", use_embeddings=False, reasoning_effort="low", self_check=True)
    res = await judge.answer("Blood Moon and Urborg?")
    assert len(client.requests) == 3 and res.ruling.startswith("No.")


async def test_question_embedding_starts_before_planning_finishes(cr, cards):
    judge, client = make_judge(cr, cards, [_completion(PLAN), _completion(_ruling())])
    judge.use_embeddings = True
    calls = []

    async def fake_embed(texts, k=8):
        calls.append(list(texts))
        return [["305.7"] for _ in texts]

    judge._embed_search = fake_embed
    res = await judge.answer("Blood Moon and Urborg: are lands Swamps?")
    # the raw question is searched on its own (started before planning), then only the planner's queries
    assert calls == [["Blood Moon and Urborg: are lands Swamps?"], PLAN["queries"]]
    assert res.ruling.startswith("No.")
