"""Card name resolution: nicknames, faces, typos, ambiguous names. Fake Scryfall, no network."""
import json
from pathlib import Path

import httpx
import pytest

from stack_sage.judge import cards as cards_mod
from stack_sage.judge.cards import CardStore, name_similarity, named_in

ROOT = Path(__file__).resolve().parents[2]
CACHE = ROOT / "evals" / "data" / "cards.json"
BOLT = json.loads(CACHE.read_text())["cards"]["Lightning Bolt"]


def scryfall_json(name: str) -> dict:
    return {
        "id": "00000000-0000-0000-0000-000000000001",
        "name": name,
        "layout": "normal",
        "mana_cost": BOLT["mana_cost"],
        "cmc": 1,
        "type_line": BOLT["type_line"],
        "oracle_text": BOLT["oracle_text"],
    }


@pytest.fixture
def online_store(tmp_path, monkeypatch):
    """A store with an empty cache talking to a fake Scryfall."""

    def handler(request: httpx.Request) -> httpx.Response:
        p, q = request.url.path, dict(request.url.params)
        if p.endswith("/rulings"):
            return httpx.Response(200, json={"data": []})
        if p == "/cards/autocomplete":
            if q["q"].lower().startswith("thalia"):
                return httpx.Response(200, json={"data": ["Thalia, Guardian of Thraben", "Thalia, Heretic Cathar"]})
            return httpx.Response(200, json={"data": []})
        if p == "/cards/named":
            name = q.get("exact") or q.get("fuzzy")
            if q.get("exact") == "Lightning Bolt":
                return httpx.Response(200, json=scryfall_json("Lightning Bolt"))
            if q.get("fuzzy") == "Lightnig Bolt":
                return httpx.Response(200, json=scryfall_json("Lightning Bolt"))
            if q.get("fuzzy", "").lower() == "thalia":
                return httpx.Response(404, json={"object": "error", "type": "ambiguous"})
            if q.get("fuzzy") == "Bolt Lightningstrike Mage":
                return httpx.Response(200, json=scryfall_json("Lightning Bolt"))
            return httpx.Response(404, json={"object": "error", "type": "not_found", "details": name})
        return httpx.Response(404)

    real = httpx.AsyncClient
    monkeypatch.setattr(cards_mod.httpx, "AsyncClient", lambda *a, **k: real(transport=httpx.MockTransport(handler)))
    monkeypatch.setattr(cards_mod, "MIN_INTERVAL_S", 0)
    return CardStore(tmp_path / "cache.json")


async def test_nickname_resolves_offline():
    store = CardStore(CACHE, offline=True)
    r = await store.resolve("Bolt")
    assert r.match == "alias" and r.card.name == "Lightning Bolt"


async def test_face_and_short_names_offline():
    store = CardStore(CACHE, offline=True)
    assert (await store.resolve("Stomp")).card.name.startswith("Bonecrusher Giant")
    assert (await store.resolve("Teferi")).match in ("short", "not_found")  # only if exactly one cached


async def test_typo_is_accepted_as_fuzzy(online_store):
    r = await online_store.resolve("Lightnig Bolt")
    assert r.match == "fuzzy" and r.card.name == "Lightning Bolt" and r.confident


async def test_ambiguous_name_offers_options(online_store):
    r = await online_store.resolve("Thalia")
    assert r.match == "ambiguous" and not r.confident
    assert r.options == ["Thalia, Guardian of Thraben", "Thalia, Heretic Cathar"]


async def test_dissimilar_fuzzy_match_is_uncertain(online_store):
    r = await online_store.resolve("Bolt Lightningstrike Mage")
    assert r.match == "uncertain" and not r.confident
    assert r.options[0] == "Lightning Bolt"


def test_similarity_and_named_in():
    assert name_similarity("Urborg", "Urborg, Tomb of Yawgmoth") == 1.0
    assert name_similarity("Stomp", "Bonecrusher Giant // Stomp") == 1.0
    assert name_similarity("Lightnig Bolt", "Lightning Bolt") > 0.9
    assert named_in("Thalia", "Does Thalia tax my flashback spells?")
    assert not named_in("Polluted Delta", "Can I Stifle a fetch land?")


async def test_judge_asks_which_card(online_store):
    from types import SimpleNamespace

    from stack_sage.judge.cr import ComprehensiveRules
    from stack_sage.judge.pipeline import Judge

    plan = {"cards": ["Thalia"], "keywords": [], "concepts": [], "sections": [], "rules": [], "queries": []}
    calls = []

    async def create(**kw):
        calls.append(kw)
        return SimpleNamespace(
            model="t",
            usage=None,
            choices=[SimpleNamespace(finish_reason="stop", message=SimpleNamespace(content=json.dumps(plan)))],
        )

    client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=create)))
    judge = Judge(ComprehensiveRules(ROOT / "data" / "comprehensive_rules.txt"), online_store, client, use_embeddings=False)
    res = await judge.answer("Does Thalia make my flashback spells cost more?")
    assert res.needs_clarification
    assert "Thalia, Guardian of Thraben" in res.clarifying_question
    assert res.card_options[0]["query"] == "Thalia"
    assert len(calls) == 1  # only the planner ran; no reasoning call was spent
