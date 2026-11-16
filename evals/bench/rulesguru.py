"""
RulesGuru (rulesguru.org) as an independent benchmark.

RulesGuru questions are written by the community and approved by its admins after
grammar, card-generator and rules review. Use: non-commercial, with attribution;
we only measure with it and never tune on it. The raw snapshot and everything
derived from its text stay in evals/data/external/ (gitignored).

    python -m evals.bench.rulesguru snapshot        download every approved question (1 request / 2.5 s)
    python -m evals.bench.rulesguru items           turn answers into gradable key points (gpt-4.1-mini)
    python -m evals.bench.rulesguru variants [N]    fetch card-swapped versions of N questions
"""
from __future__ import annotations

import asyncio
import json
import random
import re
import sys
import time
import urllib.parse

import httpx

from evals.bench.common import (
    RG_ITEMS,
    RG_SNAPSHOT,
    RG_VARIANTS,
    Budget,
    client,
    read_jsonl,
    structured,
    write_jsonl,
)

API = "https://rulesguru.org/api/questions/"
HEADERS = {"User-Agent": "StackSage/0.2 (non-commercial class project)"}
SPACING_S = 3.5  # RulesGuru asks for at most one request every 2 seconds; stay well under
ALL = {
    "level": ["0", "1", "2", "3", "Corner Case"],
    "complexity": ["Simple", "Intermediate", "Complicated"],
    "legality": "all",
    "tags": ["Unsupported answers"],  # RulesGuru's own flag for answers it can't back up
    "tagsConjunc": "NOT",
    "from": "StackSage",
}
_last = 0.0


def _get(params: dict) -> list[dict]:
    global _last
    q = urllib.parse.quote(json.dumps(params))
    for attempt in range(8):
        wait = SPACING_S - (time.monotonic() - _last)
        if wait > 0:
            time.sleep(wait)
        _last = time.monotonic()
        r = httpx.get(f"{API}?json={q}", headers=HEADERS, timeout=60)
        if r.status_code == 400 and "one request every" in r.text:
            time.sleep(5)
            continue
        if r.status_code == 429:  # a longer-window limit: back off politely
            retry = r.headers.get("retry-after", "")
            time.sleep(int(retry) if retry.isdigit() else 60 * (attempt + 1))
            continue
        r.raise_for_status()
        return r.json()
    raise RuntimeError("RulesGuru kept rate-limiting the request")


# ── snapshot ──────────────────────────────────────────────────────────────────
def snapshot() -> None:
    seen: dict[int, dict] = {}
    try:  # previousId must be >= 1, so question 1 is fetched on its own
        for q in _get({**ALL, "id": 1}):
            seen[q["id"]] = q
    except Exception:
        pass
    prev = 1
    while True:
        batch = _get({**ALL, "count": 100, "previousId": prev})
        wrapped = any(q["id"] <= prev for q in batch)
        for q in batch:
            if q["id"] > prev:
                seen.setdefault(q["id"], q)
        print(f"after id {prev}: {len(seen)} questions", flush=True)
        if not batch or wrapped or len(batch) < 100:
            break
        prev = max(q["id"] for q in batch)
    rows = sorted(seen.values(), key=lambda q: q["id"])
    RG_SNAPSHOT.write_text(json.dumps(rows))
    print(f"saved {len(rows)} questions to {RG_SNAPSHOT}")


# ── gradable items ────────────────────────────────────────────────────────────
KEYS_SYSTEM = """You turn an expert Magic: The Gathering rules answer into a grading key.

Given a question and the expert's answer, return:
- conclusions: 1 to 3 short statements that a correct answer MUST reach. Usually the verdict ("No, it doesn't return", "It's a 0/0 artifact creature with no abilities", "Aydan can block with it"), plus any number or outcome the question asks for. Use only what the expert answer says; never add facts.
- background: 0 to 3 short statements of the expert's reasoning (why). These help a grader but are not required.
- gradable: false only if the answer isn't a definite ruling a grader could check (for example trivia, a joke question, or "it depends" with no default).

Keep each statement under 25 words and self-contained (name the card or player instead of "it")."""

KEYS_SCHEMA = {
    "name": "key",
    "strict": True,
    "schema": {
        "type": "object",
        "additionalProperties": False,
        "properties": {
            "conclusions": {"type": "array", "items": {"type": "string"}},
            "background": {"type": "array", "items": {"type": "string"}},
            "gradable": {"type": "boolean"},
        },
        "required": ["conclusions", "background", "gradable"],
    },
}


def _strip_html(s: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", s or "")).strip()


def to_item(q: dict, key: dict, variant_of: int | None = None, n: int = 0) -> dict:
    qid = f"rg-{q['id']}" + (f"-v{n}" if variant_of else "")
    tags = q.get("tags", [])
    return {
        "id": qid,
        "source": "rulesguru",
        "rg_id": q["id"],
        "variant_of": f"rg-{variant_of}" if variant_of else None,
        "url": q.get("url") or f"https://rulesguru.org/question-{q['id']}",
        "category": tags[0] if tags else "Untagged",
        "tags": tags,
        "level": q.get("level"),
        "complexity": q.get("complexity"),
        "question": q["questionSimple"].strip(),
        "gold": (q.get("answerSimple") or "").strip(),
        "gold_cited": (q.get("answerSimpleCited") or "").strip(),
        "key_points": list(key["conclusions"]) + ["why: " + b for b in key["background"]],
        "gradable": bool(key["gradable"]) and bool(key["conclusions"]),
        "refs": sorted((q.get("citedRules") or {}).keys()),
        "cards": [c.get("name") for c in q.get("includedCards", []) if c.get("name")],
        "kind": "ruling",
        "split": "rulesguru",
    }


async def _keys(rows: list[dict], label: str) -> list[dict]:
    meter = Budget(label)
    cl = client()
    sem = asyncio.Semaphore(8)
    out: list[dict | None] = [None] * len(rows)

    async def one(i: int, q: dict) -> None:
        async with sem:
            user = json.dumps({"question": q["questionSimple"], "expert_answer": q.get("answerSimple", "")}, ensure_ascii=False)
            for attempt in range(3):
                try:
                    out[i] = await structured(cl, meter, model="gpt-4.1-mini", system=KEYS_SYSTEM, user=user, schema=KEYS_SCHEMA, max_tokens=600)
                    return
                except Exception as exc:
                    if "cap" in str(exc):
                        raise
                    await asyncio.sleep(2 + attempt * 3)

    await asyncio.gather(*(one(i, q) for i, q in enumerate(rows)))
    return out  # type: ignore[return-value]


def items() -> None:
    snap = json.loads(RG_SNAPSHOT.read_text())
    done = {r["rg_id"]: r for r in read_jsonl(RG_ITEMS)}
    todo = [q for q in snap if q["id"] not in done]
    print(f"{len(snap)} questions, {len(done)} already keyed, keying {len(todo)}")
    keys = asyncio.run(_keys(todo, "bench:rg-keys"))
    for q, k in zip(todo, keys, strict=False):
        if k is not None:
            done[q["id"]] = to_item(q, k)
    rows = [done[q["id"]] for q in snap if q["id"] in done]
    write_jsonl(RG_ITEMS, rows)
    print(f"wrote {len(rows)} items ({sum(not r['gradable'] for r in rows)} not gradable) to {RG_ITEMS}")


# ── card-swap variants ────────────────────────────────────────────────────────
def _cardset(q: dict) -> frozenset:
    return frozenset(c.get("name") for c in q.get("includedCards", []))


def variants(n: int = 100, per: int = 2, seed: int = 7) -> None:
    """Find questions whose card generators produce different cards, and keep `per` extra versions of each."""
    snap = {q["id"]: q for q in json.loads(RG_SNAPSHOT.read_text())}
    have = read_jsonl(RG_VARIANTS)
    groups: dict[int, list[dict]] = {}
    for v in have:
        groups.setdefault(v["rg_id"], []).append(v)
    ids = [i for i in snap if snap[i].get("includedCards")]
    random.Random(seed).shuffle(ids)
    tried = 0
    for qid in ids:
        if sum(1 for g in groups.values() if len(g) >= per) >= n:
            break
        if qid in groups and len(groups[qid]) >= per:
            continue
        base = _cardset(snap[qid])
        seen = {base} | {_cardset(v["raw"]) for v in groups.get(qid, [])}
        for _attempt in range(per + 2):
            tried += 1
            got = _get({"id": qid, "legality": "all", "from": "StackSage"})
            if not got:
                break
            cs = _cardset(got[0])
            if cs == base and _attempt == 0:
                break  # first refetch gave the same cards: probably no generator, move on
            if cs not in seen:
                seen.add(cs)
                groups.setdefault(qid, []).append({"rg_id": qid, "raw": got[0]})
            if len(groups.get(qid, [])) >= per:
                break
        done = sum(1 for g in groups.values() if len(g) >= per)
        if tried % 20 == 0:
            print(f"tried {tried} fetches, {done}/{n} questions with {per} variants", flush=True)
            write_jsonl(RG_VARIANTS, [v for g in groups.values() for v in g])
    write_jsonl(RG_VARIANTS, [v for g in groups.values() for v in g])
    print(f"saved variants for {sum(1 for g in groups.values() if len(g) >= per)} questions ({tried} fetches)")


def variant_items() -> list[dict]:
    """Keyed items for the saved variants (keys are made on first use and cached in the variants file)."""
    raw = read_jsonl(RG_VARIANTS)
    todo = [v for v in raw if "item" not in v]
    if todo:
        keys = asyncio.run(_keys([v["raw"] for v in todo], "bench:rg-variant-keys"))
        for v, k in zip(todo, keys, strict=False):
            if k is not None:
                v["item"] = None  # placeholder, numbered below
                v["key"] = k
        write_jsonl(RG_VARIANTS, raw)
    out, count = [], {}
    for v in raw:
        if "key" not in v:
            continue
        count[v["rg_id"]] = count.get(v["rg_id"], 0) + 1
        out.append(to_item(v["raw"], v["key"], variant_of=v["rg_id"], n=count[v["rg_id"]]))
    return out


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "items"
    if cmd == "snapshot":
        snapshot()
    elif cmd == "items":
        items()
    elif cmd == "variants":
        variants(int(sys.argv[2]) if len(sys.argv) > 2 else 100)
    elif cmd == "variant-items":
        print(len(variant_items()), "variant items")
