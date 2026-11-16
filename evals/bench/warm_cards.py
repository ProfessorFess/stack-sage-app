"""
Pre-load the judge's card cache from Scryfall's bulk files, for every card the bench sets use.

Without this, each benchmark question looks its cards up live (two Scryfall requests per
card, spaced for Scryfall's rate limit), which made card lookup take ~60 s per question at
12 questions in flight. The bulk files hold the same Oracle text and official rulings.

    python -m evals.bench.warm_cards
"""
from __future__ import annotations

import gzip
import json
import time
from collections import defaultdict

from evals.bench.common import (
    ORACLE_RAW,
    RG_ITEMS,
    RG_VARIANTS,
    RULINGS_ITEMS,
    RULINGS_RAW,
    read_jsonl,
)
from stack_sage.judge.cards import _parse, get_store

SKIP_LAYOUTS = {"art_series", "token", "double_faced_token", "emblem"}


def main() -> None:
    names: set[str] = set()
    for path in (RG_ITEMS, RULINGS_ITEMS):
        for r in read_jsonl(path):
            names.update(r.get("cards", []))
    for v in read_jsonl(RG_VARIANTS):
        names.update(c.get("name") for c in v["raw"].get("includedCards", []) if c.get("name"))
    from evals.bench.datasets import _inhouse

    for r in _inhouse() + _inhouse(final=True):
        names.update(r.get("cards", []))

    by_name: dict[str, dict] = {}
    with gzip.open(ORACLE_RAW, "rt") as f:
        for line in f:
            if not line.strip():
                continue
            c = json.loads(line)
            if c.get("layout") in SKIP_LAYOUTS:
                continue
            keys = {c["name"].lower()} | {fc.get("name", "").lower() for fc in c.get("card_faces") or []}
            for k in keys:
                # prefer the paper card over digital-only rebalanced versions with the same name
                if k and (k not in by_name or "paper" in (c.get("games") or [])):
                    by_name[k] = c
    rulings: dict[str, list[dict]] = defaultdict(list)
    with gzip.open(RULINGS_RAW, "rt") as f:
        for line in f:
            if line.strip():
                r = json.loads(line)
                rulings[r["oracle_id"]].append(
                    {"published_at": r.get("published_at", ""), "comment": r.get("comment", ""), "source": r.get("source", "")}
                )

    store = get_store()
    now = time.time()
    found, missing = 0, []
    for n in sorted(names):
        c = by_name.get(n.lower())
        if c is None:
            missing.append(n)
            continue
        info = _parse(c)
        info.rulings = sorted(rulings.get(c["oracle_id"], []), key=lambda r: r["published_at"])
        info.fetched_at = now
        store._mem[info.name] = info
        store._aliases[n.lower()] = info.name
        found += 1
    store.save()
    print(f"cached {found} of {len(names)} cards from bulk data; not found: {len(missing)} {missing[:15]}")


if __name__ == "__main__":
    main()
