"""Benchmark machinery: statistics, subset selection, cost accounting, and hiding the tested ruling."""
from types import SimpleNamespace

import pytest

from evals.bench import stats
from evals.bench.datasets import _cover, _stratified
from evals.bench.run import _rule_overlap
from stack_sage.judge.usage import Ledger
from tests.judge.test_pipeline import (  # noqa: F401
    PLAN,
    _completion,
    _ruling,
    cards,
    cr,
    make_judge,
)


# ── statistics ────────────────────────────────────────────────────────────────
def test_wilson_interval_contains_estimate_and_narrows_with_n():
    lo, hi = stats.wilson(95, 100)
    assert lo < 0.95 < hi
    lo2, hi2 = stats.wilson(950, 1000)
    assert (hi2 - lo2) < (hi - lo)
    assert stats.wilson(0, 0) == (0.0, 0.0)
    assert stats.wilson(10, 10)[1] == pytest.approx(1.0)


def test_wilson_matches_textbook_value():
    lo, hi = stats.wilson(81, 100)  # published example: 0.722 to 0.875
    assert abs(lo - 0.722) < 0.002 and abs(hi - 0.875) < 0.002


def test_percentile():
    xs = [1, 2, 3, 4, 5]
    assert stats.percentile(xs, 50) == 3
    assert stats.percentile(xs, 0) == 1 and stats.percentile(xs, 100) == 5
    assert stats.percentile([1, 2], 50) == 1.5


def test_mcnemar_counts_and_p_value():
    a = [True] * 10 + [False] * 0
    b = [False] * 10
    r = stats.mcnemar(a, b)
    assert r["only_first_correct"] == 10 and r["only_second_correct"] == 0
    assert r["p_value"] < 0.01
    same = stats.mcnemar([True, False], [True, False])
    assert same["p_value"] == 1.0


def test_agreement_and_kappa():
    a = [True, True, False, False]
    assert stats.agreement(a, a) == {"n": 4, "agreement": 1.0, "kappa": 1.0}
    flipped = stats.agreement(a, [not x for x in a])
    assert flipped["agreement"] == 0.0 and flipped["kappa"] < 0


def test_bootstrap_diff_brackets_true_difference():
    a = [True] * 90 + [False] * 10
    b = [True] * 80 + [False] * 20
    lo, hi = stats.bootstrap_diff(a, b, iters=2000)
    assert lo <= 0.10 <= hi


# ── subsets ───────────────────────────────────────────────────────────────────
def _rows():
    return [
        {"id": "a", "tags": ["Layers"], "level": "1", "refs": ["613.1a"]},
        {"id": "b", "tags": ["Layers", "Combat"], "level": "2", "refs": ["510.1", "613.1"]},
        {"id": "c", "tags": ["Combat"], "level": "1", "refs": ["510.1c"]},
        {"id": "d", "tags": ["Triggers"], "level": "3", "refs": []},
    ]


def test_cover_touches_every_tag_rule_and_level():
    rows = _rows()
    picked = {r["id"]: r for r in rows if r["id"] in set(_cover(rows))}
    assert {t for r in picked.values() for t in r["tags"]} == {"Layers", "Combat", "Triggers"}
    assert {r["level"] for r in picked.values()} == {"1", "2", "3"}
    assert len(picked) < len(rows) or len(rows) <= 3


def test_stratified_sample_size_and_spread():
    import random

    rows = [{"id": f"x{i}", "level": str(i % 4)} for i in range(400)]
    ids = _stratified(rows, 100, random.Random(1))
    assert len(ids) == 100 and len(set(ids)) == 100
    levels = {r["id"]: r["level"] for r in rows}
    counts = {lv: sum(1 for i in ids if levels[i] == lv) for lv in "0123"}
    assert all(20 <= c <= 30 for c in counts.values())


def test_rule_overlap_compares_numbered_rules():
    assert _rule_overlap(["702.19b", "613.1"], ["702.19c", "704.5g"]) == {"gold": 2, "cited": 2, "hit": 1}
    assert _rule_overlap(["702.19b"], []) == {}


# ── cost accounting ───────────────────────────────────────────────────────────
def _resp(tier):
    return SimpleNamespace(
        model="gpt-5.4-mini",
        service_tier=tier,
        usage=SimpleNamespace(prompt_tokens=1_000_000, completion_tokens=0, prompt_tokens_details=None),
    )


def test_flex_requests_are_billed_at_half_price():
    std, flex = Ledger(), Ledger()
    std.record_openai(_resp("default"))
    flex.record_openai(_resp("flex"))
    assert std.cost == pytest.approx(0.75)
    assert flex.cost == pytest.approx(0.375)


# ── hiding the ruling a question was written from ─────────────────────────────
async def test_hidden_ruling_is_removed_from_card_data(cr, cards):  # noqa: F811
    blood_moon = cards.cached("Blood Moon")
    assert blood_moon is not None and blood_moon.rulings, "fixture card needs official rulings"
    secret = blood_moon.rulings[0]["comment"]

    judge, client = make_judge(cr, cards, [_completion(PLAN), _completion(_ruling())])
    await judge.answer("Blood Moon and Urborg?", hide_rulings=[secret])
    context = client.requests[1]["messages"][-1]["content"]
    assert secret not in context
    assert "Nonbasic lands are Mountains." in context  # the card's own text is still there

    judge2, client2 = make_judge(cr, cards, [_completion(PLAN), _completion(_ruling())])
    await judge2.answer("Blood Moon and Urborg?")
    assert secret in client2.requests[1]["messages"][-1]["content"]


# ── spend ledger and result files ─────────────────────────────────────────────
def test_ledger_adds_up_across_processes(tmp_path, monkeypatch):
    """Several benchmark runs write one ledger; no write may be lost (this once reset the total)."""
    import multiprocessing as mp

    from stack_sage.judge import budget

    ledger = tmp_path / "spend.json"
    monkeypatch.setattr(budget, "LEDGER", ledger)
    procs = [mp.get_context("fork").Process(target=_add_many, args=(str(ledger),)) for _ in range(4)]
    for p in procs:
        p.start()
    for p in procs:
        p.join()
    assert budget.spent() == pytest.approx(4 * 50 * 0.01)


def _add_many(path: str) -> None:
    from pathlib import Path

    from stack_sage.judge import budget

    budget.LEDGER = Path(path)
    for _ in range(50):
        budget.add(0.01, "test")


def test_unreadable_ledger_is_never_reset_to_zero(tmp_path, monkeypatch):
    from stack_sage.judge import budget

    ledger = tmp_path / "spend.json"
    ledger.write_text("{not json")
    monkeypatch.setattr(budget, "LEDGER", ledger)
    with pytest.raises(ValueError):
        budget.add(0.5)
    assert ledger.read_text() == "{not json"


def test_crashed_answers_count_as_unanswered(tmp_path):
    import json

    from evals.bench.common import read_results

    p = tmp_path / "r.jsonl"
    rows = [
        {"id": "a", "correct": False, "error": "RateLimitError(429)"},
        {"id": "b", "correct": True, "error": None},
        {"id": "a", "correct": True, "error": None},  # the retry
        {"id": "c", "correct": False, "error": "Timeout"},
    ]
    p.write_text("".join(json.dumps(r) + "\n" for r in rows))
    got = {r["id"]: r["correct"] for r in read_results(p)}
    assert got == {"a": True, "b": True}


async def test_grader_panel_needs_every_grader(monkeypatch):
    """With STACK_SAGE_GRADER="a,b", an answer passes only if both graders pass it."""
    import json as _json
    from types import SimpleNamespace

    import evals.run as er

    verdict = {"gpt-6-luna": True, "gpt-4.1-mini": False}
    seen = []

    async def create(**kw):
        seen.append(kw)
        content = _json.dumps({"correct": verdict[kw["model"]], "reason": kw["model"]})
        return SimpleNamespace(model=kw["model"], usage=None, service_tier=None,
                               choices=[SimpleNamespace(message=SimpleNamespace(content=content))])

    client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=create)))
    item = {"kind": "rules", "question": "q", "gold": "g", "key_points": ["k"], "refs": []}
    monkeypatch.setattr(er, "GRADER_MODEL", "gpt-6-luna, gpt-4.1-mini")
    ok, why = await er.grade(client, item, er.BotAnswer(ruling="r"))
    assert not ok and "XX gpt-4.1-mini" in why
    # reasoning models get an effort, older chat models get temperature 0
    by_model = {k["model"]: k for k in seen}
    assert "extra_body" in by_model["gpt-6-luna"] and "temperature" not in by_model["gpt-6-luna"]
    assert by_model["gpt-4.1-mini"]["temperature"] == 0
