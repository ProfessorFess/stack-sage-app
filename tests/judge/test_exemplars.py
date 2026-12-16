"""Phase 5: worked-example retrieval. No network."""
import json

from stack_sage.judge.exemplars import Exemplar, ExemplarStore, build_from_items, render
from stack_sage.judge.pipeline import Judge
from tests.judge.test_pipeline import (  # noqa: F401
    PLAN,
    FakeClient,
    _completion,
    _ruling,
    cards,
    cr,
)

EX = [
    Exemplar("a", "Blood Moon with Urborg, Tomb of Yawgmoth: are all lands Swamps?", "No. Urborg loses its ability.", ("Blood Moon",)),
    Exemplar("b", "Does trample let a blocked creature deal excess damage to the player?", "Yes, after lethal damage to blockers."),
    Exemplar("c", "How does deathtouch interact with trample?", "One damage is lethal."),
]


def test_search_ranks_similar_and_skips_the_question_itself():
    s = ExemplarStore(EX)
    got = s.search("With Blood Moon out, is Urborg making lands Swamps?", k=1, min_score=1, cards=["Blood Moon"])
    assert [e.id for e in got] == ["a"]
    assert "a" not in [e.id for e in s.search(EX[0].question, k=3, min_score=0)]
    assert s.search("completely unrelated banana", min_score=1) == []


def test_render_truncates_long_answers():
    long = Exemplar("x", "Q?", "word " * 600)
    text = render([long])
    assert text.startswith("WORKED EXAMPLES") and text.endswith("…") and len(text) < 1500
    assert render([]) == ""


def test_builder_refuses_rulesguru_and_test_items(tmp_path):
    path = tmp_path / "ex.jsonl"
    n = build_from_items(
        [
            {"id": "se-1", "question": "q", "gold": "a", "split": "dev", "source": "stackexchange"},
            {"id": "se-2", "question": "q", "gold": "a", "split": "test", "source": "stackexchange"},
            {"id": "rg-1", "question": "q", "gold": "a", "source": "rulesguru"},
        ],
        path,
    )
    assert n == 1 and json.loads(path.read_text())["id"] == "se-1"


async def test_examples_appear_in_context(cr, cards):  # noqa: F811
    client = FakeClient([_completion(PLAN), _completion(_ruling())])
    judge = Judge(cr, cards, client, model="gpt-5.4-mini", use_embeddings=False, exemplars=ExemplarStore(EX))
    await judge.answer("Blood Moon and Urborg: are lands Swamps?")
    context = client.requests[1]["messages"][-1]["content"]
    assert "WORKED EXAMPLES" in context and "Urborg loses its ability" in context
