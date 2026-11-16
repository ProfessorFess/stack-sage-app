"""
Gap set built from official Wizards of the Coast rulings (Scryfall bulk data).

RulesGuru exercises 401 of the CR's 1,175 numbered rules. This set targets the
rules and mechanics it misses: keyword abilities and actions with no RulesGuru
question, and card types and game concepts in uncovered CR sections (Class, Case,
prototype, day/night, the monarch, dungeons, emblems, and so on).

Each question is written from one official ruling, so the ruling is the gold
answer. When the judge is tested on it, that ruling is hidden from the card
data it sees (Judge.answer(hide_rulings=...)), otherwise it could copy it.

    python -m evals.bench.rulings select [N]    pick N candidate rulings (free)
    python -m evals.bench.rulings build [N]     write and verify questions until N are kept
"""
from __future__ import annotations

import asyncio
import gzip
import json
import re
import sys
from collections import defaultdict

from evals.bench.common import (
    BENCH_DATA,
    ORACLE_RAW,
    RG_ITEMS,
    RULINGS_ITEMS,
    RULINGS_RAW,
    Budget,
    client,
    read_jsonl,
    structured,
    write_jsonl,
)
from stack_sage.judge.cr import get_cr

CANDIDATES = BENCH_DATA / "rulings_candidates.jsonl"
SKIP_LAYOUTS = {"token", "double_faced_token", "emblem", "art_series", "planar", "scheme", "vanguard", "augment", "host"}
SKIP_TEXT = re.compile(
    r"\b(arena|mtg online|magic online|digital|alchemy|perpetual|seek|conjure|reprint|printed|previously|oracle text|"
    r"errata|was changed|has been updated|playtest|un-set|acorn|sticker|attraction)\b",
    re.I,
)
SITUATION = re.compile(r"\b(if|when|whenever|while|can't|can|cannot|doesn't|won't|still|even|only|instead|before|after)\b", re.I)

# Uncovered CR areas worth testing: (section, name, pattern in the ruling, optional check on the card)
GAP_AREAS: list[tuple] = [
    ("114", "Emblems", re.compile(r"\bemblem\b", re.I)),
    ("308", "Kindred", re.compile(r"\b(kindred|tribal)\b", re.I), lambda c: "Kindred" in c["type_line"]),
    ("309", "Dungeons", re.compile(r"\b(venture into the dungeon|the initiative|dungeon)\b", re.I)),
    ("501/507/513", "Beginning of combat and end step", re.compile(r"\bbeginning of (combat|the end step|your end step)\b", re.I)),
    ("706", "Rolling a die", re.compile(r"\broll (a|one or more|two) d\d+|\broll a (four|six|twenty)-sided die\b", re.I)),
    ("710", "Flip cards", re.compile(r"\bflip", re.I), lambda c: c["layout"] == "flip"),
    ("711", "Leveler cards", re.compile(r"\blevel", re.I), lambda c: c["layout"] == "leveler"),
    ("716", "Class cards", re.compile(r"\b(class|level)\b", re.I), lambda c: "Class" in c["type_line"]),
    ("718", "Prototype", re.compile(r"\bprototype", re.I), lambda c: c["layout"] == "prototype" or "prototype" in c["keywords"]),
    ("719", "Case cards", re.compile(r"\b(solve|solved|case)\b", re.I), lambda c: "Case" in c["type_line"]),
    ("720", "Omen cards", re.compile(r"\bomen\b", re.I), lambda c: "Omen" in c["type_line"]),
    ("721", "Station", re.compile(r"\bstation", re.I), lambda c: "station" in c["keywords"] or "Spacecraft" in c["type_line"]),
    ("723", "Controlling another player", re.compile(r"\bcontrol (target|that) player during\b|\bcontrol(s)? another player\b", re.I)),
    ("724", "Ending the turn", re.compile(r"\bend the turn\b", re.I)),
    ("725", "The monarch", re.compile(r"\bmonarch\b", re.I)),
    ("728", "Rad counters", re.compile(r"\brad counters?\b", re.I)),
    ("730", "Merging (mutate)", re.compile(r"\bmutat(e|es|ed|ing)\b|\bmerged\b", re.I)),
    ("731", "Day and night", re.compile(r"\b(daybound|nightbound|becomes? (day|night)|it's (day|night))\b", re.I)),
    ("802", "Attacking multiple players", re.compile(r"\battacks? (a|each|any) (player|opponent)s? (or|and) planeswalker|\battacking different players\b", re.I)),
]


def _cards() -> dict[str, dict]:
    out = {}
    with gzip.open(ORACLE_RAW, "rt") as f:
        for line in f:
            if not line.strip():
                continue
            c = json.loads(line)
            if c.get("layout") in SKIP_LAYOUTS or c.get("set_type") in ("funny", "memorabilia", "token", "minigame"):
                continue
            if "paper" not in (c.get("games") or []) or c.get("name", "").startswith("A-"):
                continue
            text = c.get("oracle_text") or " / ".join(f.get("oracle_text", "") for f in c.get("card_faces", []))
            out[c["oracle_id"]] = {
                "name": c["name"],
                "type_line": c.get("type_line", ""),
                "layout": c.get("layout", ""),
                "mana_cost": c.get("mana_cost") or " // ".join(f.get("mana_cost", "") for f in c.get("card_faces", [])),
                "oracle_text": text,
                "keywords": [k.lower() for k in c.get("keywords", [])],
                "rank": c.get("edhrec_rank") or 10**6,
                "released": c.get("released_at", ""),
            }
    return out


def _rg_coverage() -> set[str]:
    """Numbered rules (702.19, 613.1, ...) that RulesGuru questions cite."""
    out = set()
    for it in read_jsonl(RG_ITEMS):
        for r in it.get("refs", []):
            m = re.match(r"(\d{3}\.\d+)", r)
            if m:
                out.add(m.group(1))
    return out


def select(n: int = 650) -> list[dict]:
    cr = get_cr()
    cards = _cards()
    covered = _rg_coverage()
    titles = cr.keyword_titles()  # "trample" -> "702.19"
    gap_kw = {t: num for t, num in titles.items() if num not in covered and num not in ("701.1", "702.1")}

    rulings = defaultdict(list)  # text -> [(oracle_id, date)]
    with gzip.open(RULINGS_RAW, "rt") as f:
        for line in f:
            if line.strip():
                r = json.loads(line)
                if r.get("source") == "wotc":
                    rulings[r["comment"].strip()].append((r["oracle_id"], r.get("published_at", "")))

    by_area: dict[str, list[dict]] = defaultdict(list)
    for text, refs in rulings.items():
        if not (70 <= len(text) <= 360) or SKIP_TEXT.search(text) or not SITUATION.search(text):
            continue
        owners = [cards[o] | {"oracle_id": o} for o, _ in refs if o in cards]
        if not owners:
            continue
        low = text.lower()
        # the most-played card that carries this ruling (players ask about cards they play)
        card = min(owners, key=lambda c: c["rank"])
        ctext = card["oracle_text"].lower()
        areas = []
        for title, num in gap_kw.items():
            # the card itself must use the keyword: a ruling that merely names another card
            # ("Warp World") is not about that keyword
            has = title in card["keywords"] or re.search(rf"\b{re.escape(title)}\b", ctext)
            if len(title) > 3 and has and re.search(rf"\b{re.escape(title)}\b", low):
                areas.append((f"{num} {title}", num))
        for sec, name, rx, *check in GAP_AREAS:
            if rx.search(text) and (not check or check[0](card)) and (check or rx.search(ctext)):
                areas.append((f"{sec} {name}", sec))
        if not areas:
            continue
        date = max(d for _, d in refs)
        for area, rule in areas[:1]:
            by_area[area].append({"ruling": text, "date": date, "area": area, "rule": rule, "card": card, "n_cards": len(owners)})

    # breadth first: round-robin across areas, newest and most-played rulings first
    for v in by_area.values():
        v.sort(key=lambda x: (-int(x["date"][:4] or 0), x["card"]["rank"]))
    picked, seen = [], set()
    while len(picked) < n and any(by_area.values()):
        for area in sorted(by_area):
            if by_area[area] and len(picked) < n:
                c = by_area[area].pop(0)
                if c["ruling"] not in seen:
                    seen.add(c["ruling"])
                    picked.append(c)
    write_jsonl(CANDIDATES, picked)
    print(f"{len(gap_kw)} keyword rules with no RulesGuru question; {len(by_area)} gap areas with rulings; picked {len(picked)} candidates")
    return picked


WRITE_SYSTEM = """You write test questions for a Magic: The Gathering rules judge from official Wizards of the Coast rulings.

You get one official ruling and the card it belongs to. Write the question a real player might ask whose answer is decided by that ruling.

- Name the card exactly. Describe the game situation the ruling covers concretely (who controls what, what happens), as a player would. Generic stand-ins like "a 2/2 creature" are fine.
- Don't put the answer, or the ruling's reasoning, in the question.
- gold: the correct answer in one to three sentences, verdict first, based only on the ruling.
- conclusions: 1 to 2 short statements a correct answer must reach (the verdict, any number).
- background: 0 to 2 short statements of why, from the ruling.
- usable: false if the ruling can't be turned into a clear yes/no or what-happens question (for example it only defines a term, or only restates the card's text)."""

WRITE_SCHEMA = {
    "name": "q",
    "strict": True,
    "schema": {
        "type": "object",
        "additionalProperties": False,
        "properties": {
            "usable": {"type": "boolean"},
            "question": {"type": "string"},
            "gold": {"type": "string"},
            "conclusions": {"type": "array", "items": {"type": "string"}},
            "background": {"type": "array", "items": {"type": "string"}},
        },
        "required": ["usable", "question", "gold", "conclusions", "background"],
    },
}

CHECK_SYSTEM = """You check a test question written from an official Magic: The Gathering ruling.

Answer three things:
- faithful: does the official ruling, applied to the situation in the question, give exactly the gold answer? (false if the gold adds claims the ruling doesn't support, or the ruling doesn't actually decide the question)
- self_contained: can the question be answered from the card's text plus the Comprehensive Rules, without guessing unstated game details?
- answer_in_card_text: is the answer stated outright by the card's own rules text (so no rules knowledge is needed)?"""

CHECK_SCHEMA = {
    "name": "check",
    "strict": True,
    "schema": {
        "type": "object",
        "additionalProperties": False,
        "properties": {
            "faithful": {"type": "boolean"},
            "self_contained": {"type": "boolean"},
            "answer_in_card_text": {"type": "boolean"},
            "note": {"type": "string"},
        },
        "required": ["faithful", "self_contained", "answer_in_card_text", "note"],
    },
}


def _card_block(c: dict) -> str:
    return f"Card: {c['name']}  {c['mana_cost']}\nType: {c['type_line']}\nOracle text: {c['oracle_text']}"


async def _build(cands: list[dict], keep: int) -> list[dict]:
    meter = Budget("bench:rulings-build")
    cl = client(flex=True)
    sem = asyncio.Semaphore(8)
    kept: list[dict] = []
    stats = defaultdict(int)

    async def one(i: int, c: dict) -> None:
        async with sem:
            if len(kept) >= keep:
                return
            user = f"{_card_block(c['card'])}\n\nOfficial ruling ({c['date']}): {c['ruling']}"
            try:
                q = await structured(cl, meter, model="gpt-5.4-mini", system=WRITE_SYSTEM, user=user, schema=WRITE_SCHEMA, effort="low", flex=True, max_tokens=3000)
                if not q["usable"] or not q["conclusions"]:
                    stats["not usable"] += 1
                    return
                chk_user = json.dumps({"card": _card_block(c["card"]), "official_ruling": c["ruling"], "question": q["question"], "gold": q["gold"]}, ensure_ascii=False)
                chk = await structured(cl, meter, model="gpt-5.4-mini", system=CHECK_SYSTEM, user=chk_user, schema=CHECK_SCHEMA, effort="low", flex=True, max_tokens=3000)
            except Exception as exc:
                if "cap" in str(exc):
                    raise
                stats["error"] += 1
                return
            if not (chk["faithful"] and chk["self_contained"]):
                stats["failed check"] += 1
                return
            stats["kept"] += 1
            kept.append(
                {
                    "id": f"or-{i:04d}",
                    "source": "official_rulings",
                    "category": c["area"],
                    "gap_rule": c["rule"],
                    "tags": [c["area"]],
                    "level": "easy" if chk["answer_in_card_text"] else "rules",
                    "question": q["question"].strip(),
                    "gold": q["gold"].strip(),
                    "key_points": q["conclusions"] + ["why: " + b for b in q["background"]],
                    "refs": [c["rule"]] if "." in c["rule"] else [],
                    "cards": [c["card"]["name"]],
                    "hide_rulings": [c["ruling"]],
                    "ruling": c["ruling"],
                    "ruling_date": c["date"],
                    "kind": "ruling",
                    "split": "rulings",
                    "gradable": True,
                }
            )

    await asyncio.gather(*(one(i, c) for i, c in enumerate(cands)))
    print("build:", dict(stats))
    return sorted(kept, key=lambda r: r["id"])[:keep]


def build(keep: int = 500) -> None:
    cands = read_jsonl(CANDIDATES) or select()
    rows = asyncio.run(_build(cands, keep))
    write_jsonl(RULINGS_ITEMS, rows)
    areas = defaultdict(int)
    for r in rows:
        areas[r["category"]] += 1
    print(f"wrote {len(rows)} questions across {len(areas)} areas to {RULINGS_ITEMS}")


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "build"
    if cmd == "select":
        select(int(sys.argv[2]) if len(sys.argv) > 2 else 650)
    elif cmd == "build":
        build(int(sys.argv[2]) if len(sys.argv) > 2 else 500)
