"""
Bench question sets and fixed subsets.

Sets:
  rulesguru       1,409 approved RulesGuru questions (independent; measure-only)
  rulings         questions written from official Wizards rulings, targeting rules RulesGuru misses
  inhouse         Stack Sage's own sets: v1 (155) + hard-dev (57)
  inhouse-final   the frozen hard held-out set (53); scored once
  variants        RulesGuru questions re-fetched with different cards (card-swap consistency)
  stackexchange   ~750 Board & Card Games Stack Exchange questions since 2020 (CC BY-SA; tunable)
  se-dev / se-test  its stable 70/30 split: tune on se-dev only, report on se-test

Subsets (of rulesguru, fixed by seed so every run uses the same questions):
  smoke           ~250 questions that together touch every topic tag, cited rule and level
  repeat          200, stratified by level: rerun to measure run-to-run stability
  compare         300, stratified by level: comparison systems
  compare-medium  150 of compare, stratified by level
  speed           60, stratified by level: real-latency run on the standard tier
  rulings-250     250 official-rulings questions, round-robin across rule areas (set=rulings)
"""
from __future__ import annotations

import json
import random
import re
from collections import Counter, defaultdict

from evals.bench.common import RG_ITEMS, RULINGS_ITEMS, SUBSETS, read_jsonl

SEED = 20261110


def _inhouse(final: bool = False) -> list[dict]:
    from evals.dataset import load

    if final:
        rows = load("hard-heldout", final=True)
    else:
        rows = load("dev") + load("heldout") + load("hard-dev")
    for r in rows:
        r.setdefault("source", "inhouse")
        r.setdefault("level", "hard" if r["split"].startswith("hard") else "v1")
        r.setdefault("tags", [r["category"]])
    return rows


def load_set(name: str, subset: str | None = None) -> list[dict]:
    if name == "rulesguru":
        rows = read_jsonl(RG_ITEMS)
    elif name == "rulings":
        rows = read_jsonl(RULINGS_ITEMS)
    elif name == "inhouse":
        rows = _inhouse()
    elif name == "inhouse-final":
        rows = _inhouse(final=True)
    elif name in ("stackexchange", "se-dev", "se-test"):
        from evals.bench.stackexchange import SE_ITEMS

        rows = read_jsonl(SE_ITEMS)
        if name != "stackexchange":
            rows = [r for r in rows if r["split"] == name[3:]]
    elif name == "variants":
        from evals.bench.rulesguru import variant_items

        rows = variant_items()
    else:
        raise ValueError(f"unknown set {name}")
    if subset:
        ids = subsets()[subset]
        order = {i: n for n, i in enumerate(ids)}
        rows = sorted((r for r in rows if r["id"] in order), key=lambda r: order[r["id"]])
    return rows


def _stratified(rows: list[dict], n: int, rng: random.Random) -> list[str]:
    by: dict[str, list[dict]] = defaultdict(list)
    for r in rows:
        by[r["level"]].append(r)
    for v in by.values():
        rng.shuffle(v)
    total = len(rows)
    picked: list[str] = []
    for _lvl, v in sorted(by.items()):
        picked += [r["id"] for r in v[: round(n * len(v) / total)]]
    rest = [r["id"] for r in rows if r["id"] not in set(picked)]
    rng.shuffle(rest)
    return (picked + rest)[:n]


def _cover(rows: list[dict]) -> list[str]:
    """Greedy set cover: every tag, numbered rule and level that appears gets at least one question."""
    feats = {}
    for r in rows:
        f = {"tag:" + t for t in r["tags"]} | {"lvl:" + str(r["level"])}
        f |= {"rule:" + m.group(1) for x in r["refs"] if (m := re.match(r"(\d{3}\.\d+)", x))}
        feats[r["id"]] = f
    need = set().union(*feats.values())
    picked = []
    while need:
        best = max(feats, key=lambda i: len(feats[i] & need))
        if not feats[best] & need:
            break
        picked.append(best)
        need -= feats.pop(best)
    return picked


def build_subsets() -> dict:
    rows = [r for r in read_jsonl(RG_ITEMS) if r.get("gradable", True)]
    rng = random.Random(SEED)
    compare = _stratified(rows, 300, rng)
    sub = {
        "smoke": _cover(rows),
        "repeat": _stratified(rows, 200, random.Random(SEED + 1)),
        "compare": compare,
        "compare-medium": _stratified([r for r in rows if r["id"] in set(compare)], 150, random.Random(SEED + 3)),
        "speed": _stratified(rows, 60, random.Random(SEED + 2)),
    }
    # official-rulings questions: round-robin across rule areas so every area is represented
    by_area: dict[str, list[str]] = defaultdict(list)
    for r in read_jsonl(RULINGS_ITEMS):
        by_area[r["category"]].append(r["id"])
    pick: list[str] = []
    while len(pick) < 250 and any(by_area.values()):
        for area in sorted(by_area):
            if by_area[area] and len(pick) < 250:
                pick.append(by_area[area].pop(0))
    sub["rulings-250"] = pick
    SUBSETS.write_text(json.dumps(sub, indent=1))
    return sub


def subsets() -> dict:
    if not SUBSETS.exists():
        return build_subsets()
    return json.loads(SUBSETS.read_text())


if __name__ == "__main__":
    s = build_subsets()
    rows = {r["id"]: r for r in read_jsonl(RG_ITEMS) + read_jsonl(RULINGS_ITEMS)}
    for k, v in s.items():
        print(f"{k:15s} {len(v):4d}  levels {dict(sorted(Counter(rows[i]['level'] for i in v).items()))}")
