"""Plain-text deck list parsing (no network)."""
from stack_sage.db.models.deck import CardBoard
from stack_sage.services.deck_importer import _parse_decklist


def test_quantities_and_formats():
    rows = _parse_decklist("4 Lightning Bolt\n1x Black Lotus\nCounterspell\n2 Fatal Push (KLD) 68")
    assert rows == [
        (4, "Lightning Bolt", CardBoard.main),
        (1, "Black Lotus", CardBoard.main),
        (1, "Counterspell", CardBoard.main),
        (2, "Fatal Push", CardBoard.main),
    ]


def test_blank_line_starts_sideboard():
    rows = _parse_decklist("4 Lightning Bolt\n\n2 Pyroblast")
    assert rows[1] == (2, "Pyroblast", CardBoard.sideboard)


def test_explicit_headers():
    rows = _parse_decklist("Commander:\n1 Atraxa, Praetors' Voice\nSideboard\n1 Swords to Plowshares")
    assert rows == [
        (1, "Atraxa, Praetors' Voice", CardBoard.commander),
        (1, "Swords to Plowshares", CardBoard.sideboard),
    ]


def test_comments_and_leading_blanks_are_ignored():
    rows = _parse_decklist("\n// burn\n# notes\n4 Lava Spike")
    assert rows == [(4, "Lava Spike", CardBoard.main)]


def test_empty_list():
    assert _parse_decklist("") == []
