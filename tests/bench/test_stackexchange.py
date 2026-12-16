from evals.bench import stackexchange as se


def test_to_text_keeps_card_names_and_drops_markup():
    body = '<p>Does <a class="mtg-autocard" href="https://gatherer.wizards.com/x?name=Lure">Lure</a> work &amp; how?</p><ul><li>one</li></ul>'
    assert se.to_text(body) == "Does Lure work & how?\n- one"


def test_card_refs_from_links_and_tags():
    body = ('<a href="https://scryfall.com/card/a25/232/strionic-resonator">Strionic Resonator</a> '
            '[mtg:Black Vise] <a href="https://mtg.fandom.com/wiki/X">rule 510.2</a>')
    assert se.card_refs(body) == ["Black Vise", "Strionic Resonator"]


def test_split_is_stable_and_roughly_70_30():
    ids = [f"se-{i}" for i in range(2000)]
    splits = [se.split_of(i) for i in ids]
    assert splits == [se.split_of(i) for i in ids]
    assert 0.65 < splits.count("dev") / len(ids) < 0.75


def test_near_duplicate_needs_same_cards_and_wording():
    rg = [{"id": "rg-1", "question": "Ava controls Lure and attacks with Benalish Hero. Must every creature block it?"}]
    same = {"question": "Ava controls Lure and attacks with Benalish Hero. Must every creature block it?", "cards": ["Lure", "Benalish Hero"]}
    other = {"question": "How does Lure interact with menace when blocking?", "cards": ["Lure"]}
    assert se.near_duplicate(same, rg) == "rg-1"
    assert se.near_duplicate(other, rg) is None


def test_keep_filters_off_topic_and_images():
    q = {"tags": ["magic-the-gathering"], "title": "Does Lure force blocks?", "body": "<p>text</p>"}
    a = {"score": 5, "body": "<p>yes</p>"}
    assert se.keep(q, a) is None
    assert se.keep({**q, "title": "How much is my Black Lotus worth?"}, a) == "off-topic title"
    assert se.keep({**q, "body": '<img src="x">'}, a) == "needs an image"
    assert se.keep(q, {**a, "score": 0}) == "low answer score"
