"""The judge must not ask "which card?" about player names or card types."""
from pathlib import Path
from types import SimpleNamespace

from stack_sage.judge.cards import Resolution
from stack_sage.judge.cr import ComprehensiveRules
from stack_sage.judge.pipeline import Judge, _type_words

ROOT = Path(__file__).resolve().parents[2]
CR = ComprehensiveRules(ROOT / "data" / "comprehensive_rules.txt")


class FakeStore:
    def __init__(self, cards: dict[str, str]):
        self.cards = cards  # name -> match

    async def resolve(self, query: str) -> Resolution:
        if query in self.cards:
            return Resolution(query, SimpleNamespace(name=query), "exact")
        return Resolution(query, None, "not_found")


def judge(store) -> Judge:
    return Judge(CR, store, client=None, use_embeddings=False)


def test_type_words_cover_types_and_subtypes():
    words = _type_words(CR)
    for w in ("gate", "aura", "elf", "equipment", "legendary", "creature", "zombie", "urza's"):
        assert w in words


async def test_player_possessive_is_stripped():
    j = judge(FakeStore({"Sworn Guardian": "exact"}))
    resolved = {"Nico's Sworn Guardian": Resolution("Nico's Sworn Guardian", None, "uncertain", ["Sworn Guardian"])}
    out, dropped = await j._clean_resolutions(resolved)
    assert out["Nico's Sworn Guardian"].confident
    assert out["Nico's Sworn Guardian"].card.name == "Sworn Guardian"
    assert dropped == []


async def test_type_word_and_player_name_are_dropped():
    j = judge(FakeStore({}))
    resolved = {
        "Gate": Resolution("Gate", None, "ambiguous", ["Gate Hound", "Gates Ablaze"]),
        "Aviana": Resolution("Aviana", None, "not_found", []),
    }
    out, dropped = await j._clean_resolutions(resolved)
    assert out == {}
    assert sorted(dropped) == ["Aviana", "Gate"]


async def test_legendary_short_name_still_asks():
    j = judge(FakeStore({}))
    r = Resolution("Thalia", None, "ambiguous", ["Thalia, Guardian of Thraben", "Thalia, Heretic Cathar"])
    out, dropped = await j._clean_resolutions({"Thalia": r})
    assert "Thalia" in out and dropped == []


async def test_unclear_multiword_name_still_asks():
    j = judge(FakeStore({}))
    r = Resolution("Bolt Lightningstrike Mage", None, "uncertain", ["Lightning Bolt"])
    out, dropped = await j._clean_resolutions({"Bolt Lightningstrike Mage": r})
    assert "Bolt Lightningstrike Mage" in out and dropped == []
