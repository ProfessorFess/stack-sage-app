"""Comprehensive Rules index: parsing, lookup, expansion and search. Offline."""
from pathlib import Path

import pytest

from stack_sage.judge.cr import ComprehensiveRules

CR_PATH = Path(__file__).resolve().parents[2] / "data" / "comprehensive_rules.txt"


@pytest.fixture(scope="module")
def cr() -> ComprehensiveRules:
    return ComprehensiveRules(CR_PATH)


def test_parses_whole_document(cr):
    assert cr.effective_date
    assert len(cr.rules) > 2500
    assert len(cr.glossary) > 500
    assert cr.sections["509"] == "Declare Blockers Step"


def test_lookup_normalizes_numbers(cr):
    assert cr.get("702.19b").number == "702.19b"
    assert cr.get("CR 702.19b").number == "702.19b"
    assert cr.get("613.4.").number == "613.4"
    assert cr.exists("704") and not cr.exists("999.9")


def test_subrule_text_includes_examples(cr):
    rule = cr.get("613.4b")
    assert "Layer 7b" in rule.text


def test_children_and_parent(cr):
    kids = cr.children("702.19")
    assert kids[0] == "702.19a" and "702.19b" in kids
    assert cr.parent("702.19b") == "702.19"
    assert cr.parent("702.19") is None
    assert "704.5j" in cr.children("704.5")


def test_keyword_lookup(cr):
    assert cr.keyword_rule("trample") == "702.19"
    assert cr.keyword_rule("Deathtouch") == "702.2"
    assert cr.keyword_rule("protection from red") == cr.keyword_rule("protection")
    assert cr.keyword_rule("not a keyword") is None


def test_glossary(cr):
    assert "graveyard from the battlefield" in cr.glossary_lookup("dies")


def test_bm25_matches_negated_words(cr):
    # "Can a tapped creature block?" must find 509.1a, which says blockers must be "untapped"
    hits = [d for d, _ in cr.bm25("can a tapped creature block", k=5)]
    assert "509.1a" in hits


def test_section_restricted_search(cr):
    hits = cr.bm25_in("blocking creature must be untapped", cr.section_rules("509"), k=3)
    assert hits and all(h.startswith("509.") for h in hits)


def test_cross_references(cr):
    assert all(cr.exists(r) for r in cr.cross_refs("702.19a"))
