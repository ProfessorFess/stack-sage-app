"""Phase 3: verdict voting, escalation to a tier-2 model, and the scratchpad schema. No network."""
from stack_sage.judge.ensemble import EscalationPolicy, verdict_key, vote
from stack_sage.judge.pipeline import JUDGE_SCHEMA_SCRATCH, Judge
from tests.judge.test_pipeline import (  # noqa: F401
    PLAN,
    FakeClient,
    _completion,
    _ruling,
    cards,
    cr,
)


def test_verdict_key_normalizes_common_forms():
    assert verdict_key({"ruling": "Yes. It survives."}) == "yes"
    assert verdict_key({"ruling": "Yes, because the trigger still resolves."}) == "yes"
    assert verdict_key({"ruling": "No. Lands are not Swamps."}) == "no"
    assert verdict_key({"ruling": "It can’t. Protection stops it."}) == "no"
    assert verdict_key({"ruling": "3 damage. Torbran adds 2."}) == "n:3"
    assert verdict_key({"ruling": "Four +1/+1 counters."}) == "n:4"
    assert verdict_key({"ruling": "No damage is dealt."}) != "no"  # "no damage" is a quantity, not a no
    assert verdict_key({"needs_clarification": True, "ruling": ""}) == "clarify"
    assert verdict_key({"ruling": "Tapped. It isn't legendary."}) == verdict_key({"ruling": "Tapped, since you control no legend."})


def test_vote_majority_and_split():
    a, b = _ruling(ruling="Yes.", confidence="medium"), _ruling(ruling="No.", confidence="high")
    v = vote([a, b, dict(a)])
    assert v.keys == ["yes", "no", "yes"] and v.split and v.winner == 0
    v = vote([a, dict(a), dict(a)])
    assert not v.split
    # tie: the more confident answer wins
    assert vote([a, b]).winner == 1


def test_escalation_reasons():
    p = EscalationPolicy(min_cards=4, max_context_chars=1000)
    assert p.reasons(split=False, high_risk=False, n_cards=2, context_chars=10, confidence="high") == []
    why = p.reasons(split=True, high_risk=True, n_cards=5, context_chars=2000, confidence="low")
    assert why == ["split vote", "high risk", "5 cards", "long context", "low confidence"]
    assert EscalationPolicy(min_cards=0).reasons(split=False, high_risk=False, n_cards=9, context_chars=0, confidence="high") == []


def _judge(cr, cards, responses, **kw):  # noqa: F811
    client = FakeClient(responses)
    return Judge(cr, cards, client, model="gpt-5.4-mini", use_embeddings=False, **kw), client


async def test_three_samples_vote_without_escalation(cr, cards):  # noqa: F811
    yes, no = _ruling(ruling="Yes. A."), _ruling(ruling="No. B.")
    judge, client = _judge(cr, cards, [_completion(PLAN), _completion(no), _completion(yes), _completion(no)], samples=3)
    res = await judge.answer("Blood Moon and Urborg?")
    assert len(client.requests) == 4
    assert res.ruling.startswith("No.")
    ens = res.trace["ensemble"]
    assert ens["samples"] == 3 and ens["split"] and ens["escalated"] == []


async def test_split_vote_escalates_to_tier2(cr, cards):  # noqa: F811
    yes, no = _ruling(ruling="Yes. A."), _ruling(ruling="No. B.")
    responses = [_completion(PLAN), _completion(yes), _completion(no), _completion(yes), _completion(no)]
    judge, client = _judge(cr, cards, responses, samples=3, escalate_model="gpt-6.1-sol", escalate_effort="medium")
    res = await judge.answer("Blood Moon and Urborg?")
    assert client.requests[-1]["model"] == "gpt-6.1-sol"
    assert client.requests[-1]["extra_body"]["reasoning_effort"] == "medium"
    assert res.ruling.startswith("No.")  # tier 2 wins
    ens = res.trace["ensemble"]
    assert ens["escalated"] == ["split vote"] and ens["tier2_agreed_with_vote"] is False


async def test_unanimous_easy_question_stays_on_tier1(cr, cards):  # noqa: F811
    yes = _ruling(ruling="Yes. A.")
    responses = [_completion(PLAN)] + [_completion(yes)] * 3
    judge, client = _judge(cr, cards, responses, samples=3, escalate_model="gpt-6.1-sol")
    res = await judge.answer("Blood Moon and Urborg?")
    assert len(client.requests) == 4 and res.trace["ensemble"]["escalated"] == []


async def test_scratchpad_uses_extended_schema(cr, cards):  # noqa: F811
    out = {**_ruling(), "analysis": {"timeline": ["x"], "effects": [{"effect": "Blood Moon", "kind": "continuous"}], "alternatives": []}}
    judge, client = _judge(cr, cards, [_completion(PLAN), _completion(out)], scratchpad=True)
    res = await judge.answer("Blood Moon and Urborg?")
    sent = client.requests[1]
    assert sent["response_format"]["json_schema"] is JUDGE_SCHEMA_SCRATCH
    assert "alternatives" in sent["messages"][0]["content"]
    assert res.ruling.startswith("No.")
    props = JUDGE_SCHEMA_SCRATCH["schema"]["properties"]
    assert list(props)[0] == "analysis" and set(JUDGE_SCHEMA_SCRATCH["schema"]["required"]) == set(props)
