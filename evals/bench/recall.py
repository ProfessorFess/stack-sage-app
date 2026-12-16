"""
Phase 4: offline retrieval recall. Free: no model calls.

For questions whose gold answer cites rules (RulesGuru `refs`, Stack Exchange answers),
how many of those rules end up in what the judge is shown? Two measurements:

  - retrieval: run the judge's gather step with a model-free plan (the item's card names,
    no planner hints, BM25 only, no embeddings), so it is a lower bound on the real pipeline.
  - logged: for result files written since Phase 0, the rules the judge actually saw
    (`seen.rules`), which is the real number.

    python -m evals.bench.recall set=rulesguru [subset=smoke] [limit=300] [chars=24000]
    python -m evals.bench.recall logged=rg-full
"""
from __future__ import annotations

import asyncio
import json
import re
import sys
from collections import defaultdict

from evals.bench.common import RESULTS
from evals.bench.datasets import load_set

_NUM = re.compile(r"(\d{3}\.\d+)([a-z]?)")


def covered(gold: str, shown: set[str]) -> bool:
    """A gold rule counts as shown if it, or (for a lettered subrule) its numbered parent, was shown.

    Showing 702.19 covers 702.19b because the judge sees the parent's text; showing only
    702.19c does not cover 702.19b.
    """
    m = _NUM.match(gold)
    if not m:
        return False
    return gold in shown or m.group(1) in shown


def recall(rows: list[tuple[list[str], list[str]]]) -> dict:
    """rows: (gold rule refs, shown rule ids). Micro and per-question recall."""
    hit = tot = full = n = 0
    for gold, shown in rows:
        g = [x for x in gold if _NUM.match(x)]
        if not g:
            continue
        s = set(shown)
        h = sum(covered(x, s) for x in g)
        hit += h
        tot += len(g)
        full += h == len(g)
        n += 1
    return {"questions": n, "gold_rules": tot, "recall": round(hit / tot, 3) if tot else None, "all_found": round(full / n, 3) if n else None}


async def retrieval_recall(set_name: str, subset: str | None, limit: int, chars: int) -> dict:
    from stack_sage.judge.cards import get_store
    from stack_sage.judge.cr import get_cr
    from stack_sage.judge.pipeline import Judge

    store = get_store()
    store.offline = True  # cached cards only: no Scryfall calls
    judge = Judge(get_cr(), store, client=None, use_embeddings=False, context_chars=chars)
    items = [r for r in load_set(set_name, subset=subset) if r.get("refs")][:limit]
    rows, by_tag = [], defaultdict(list)
    for it in items:
        plan = {"cards": it.get("cards", []), "keywords": [], "concepts": [], "sections": [], "rules": [], "queries": []}
        _cards, rule_ids, _trace = await judge.gather(it["question"], plan)
        shown = rule_ids + judge.core_ids
        rows.append((it["refs"], shown))
        for t in it.get("tags", [])[:3]:
            by_tag[t].append((it["refs"], shown))
    out = recall(rows)
    out["by_tag"] = {t: recall(v)["recall"] for t, v in sorted(by_tag.items(), key=lambda kv: -len(kv[1])) if len(v) >= 10}
    return out


def logged_recall(tag: str) -> dict:
    items = {r["id"]: r for r in load_set("rulesguru")}
    rows = []
    with open(RESULTS / f"{tag}.jsonl") as fh:
        for line in fh:
            r = json.loads(line)
            seen = (r.get("seen") or {}).get("rules")
            if seen is not None and r["id"] in items:
                rows.append((items[r["id"]].get("refs", []), seen))
    if not rows:
        return {"note": f"{tag} has no logged `seen.rules` (runs from before Phase 0 didn't record them)"}
    return recall(rows)


if __name__ == "__main__":
    opts = dict(a.split("=", 1) for a in sys.argv[1:] if "=" in a)
    if "logged" in opts:
        print(json.dumps(logged_recall(opts["logged"]), indent=1))
    else:
        res = asyncio.run(
            retrieval_recall(opts.get("set", "rulesguru"), opts.get("subset"), int(opts.get("limit", 300)), int(opts.get("chars", 24000)))
        )
        print(json.dumps(res, indent=1))
