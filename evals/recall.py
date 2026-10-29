"""
Retrieval check: does the judge's context contain the rules each gold answer depends on?

    python -m evals.recall                        # dev split, cached plans, keyword search only (free)
    python -m evals.recall split=all,tag=after-core-block
    python -m evals.recall split=dev,emb=1        # include embedding search (needs DB + OpenAI, ~$0.0001)
    python -m evals.recall plan=1                 # plan questions that have no cached plan (~$0.0003 each)

It runs only the judge's plan and gather stages. Planner outputs are cached in
evals/data/plan_cache.json (seeded from earlier eval runs), so rerunning after a
retrieval change costs nothing. A gold rule counts as retrieved if that rule or
one of its subrules is in the context ("702.19" is covered by "702.19b").

Use it as the gate for any retrieval change: recall must not drop.
"""
from __future__ import annotations

import asyncio
import hashlib
import json
import sys
import time
from collections import defaultdict
from pathlib import Path

from stack_sage.judge.cards import CardStore
from stack_sage.judge.cr import ComprehensiveRules
from stack_sage.judge.pipeline import PLAN_SYSTEM, PLANNER_MODEL, Judge

ROOT = Path(__file__).resolve().parent.parent
QUESTIONS = ROOT / "evals" / "data" / "questions.jsonl"
PLAN_CACHE = ROOT / "evals" / "data" / "plan_cache.json"
CARDS = ROOT / "evals" / "data" / "cards.json"
RESULTS = ROOT / "evals" / "results"


def planner_key(model: str = PLANNER_MODEL) -> str:
    """Cached plans are only valid for the planner prompt and model that produced them."""
    return hashlib.sha256(f"{model}\n{PLAN_SYSTEM}".encode()).hexdigest()[:12]


def load_cache() -> dict:
    try:
        return json.loads(PLAN_CACHE.read_text())
    except Exception:
        return {}


def save_cache(cache: dict) -> None:
    PLAN_CACHE.write_text(json.dumps(cache, indent=1, ensure_ascii=False, sort_keys=True) + "\n")


def seed_cache_from_results(files: list[str], key: str) -> int:
    """Import plans recorded in earlier eval results (only runs that used the current planner prompt)."""
    cache = load_cache()
    bucket = cache.setdefault(key, {})
    added = 0
    for name in files:
        data = json.loads((RESULTS / name).read_text())
        for r in data["results"]:
            plan = (r.get("answer") or {}).get("trace", {}).get("plan")
            if plan and "sections" in plan and r["question"] not in bucket:
                bucket[r["question"]] = plan
                added += 1
    save_cache(cache)
    return added


def covered(ref: str, retrieved: set[str]) -> bool:
    if ref in retrieved:
        return True
    return any(r.startswith(ref) and (r[len(ref)] == "." or (r[len(ref)].isalpha() and "." in ref)) for r in retrieved if len(r) > len(ref))


async def main(opts: dict) -> None:
    split = opts.get("split", "dev")
    use_emb = opts.get("emb", "0") == "1"
    allow_plan = opts.get("plan", "0") == "1"
    tag = opts.get("tag", f"recall-{split}-{time.strftime('%H%M%S')}")

    items = [json.loads(l) for l in QUESTIONS.read_text().splitlines() if l.strip()]
    if split != "all":
        items = [i for i in items if i["split"] == split]
    if "cats" in opts:
        cats = set(opts["cats"].split("/"))
        items = [i for i in items if i["category"] in cats]
    items = [i for i in items if i["refs"]]  # clarify questions have no gold rules

    cr = ComprehensiveRules(ROOT / "data" / "comprehensive_rules.txt")
    cards = CardStore(CARDS, offline=True)
    client = None
    if use_emb or allow_plan:
        from openai import AsyncOpenAI

        from stack_sage.config import get_settings

        client = AsyncOpenAI(api_key=get_settings().OPENAI_API_KEY)
    judge = Judge(cr, cards, client, use_embeddings=use_emb)

    key = planner_key(judge.planner_model)
    cache = load_cache()
    bucket = cache.setdefault(key, {})
    missing_plans = [i for i in items if i["question"] not in bucket]
    if missing_plans and allow_plan:
        from stack_sage.judge import budget
        from stack_sage.judge.usage import start_ledger

        budget.require(0.0005 * len(missing_plans), "Planning uncached questions")
        ledger = start_ledger()
        for i in missing_plans:
            bucket[i["question"]] = await judge.plan(i["question"], [])
        budget.add(ledger.cost, "recall:plans")
        save_cache(cache)
        missing_plans = []
    skipped = {i["id"] for i in missing_plans}
    if skipped:
        print(f"{len(skipped)} questions have no cached plan for this planner and were skipped (run with plan=1)")

    rows = []
    for i in items:
        if i["id"] in skipped:
            continue
        _, rule_ids, trace = await judge.gather(i["question"], bucket[i["question"]])
        got = set(rule_ids)
        hits = [r for r in i["refs"] if covered(r, got)]
        rows.append(
            {
                "id": i["id"],
                "category": i["category"],
                "refs": i["refs"],
                "missed": [r for r in i["refs"] if r not in hits],
                "recall": len(hits) / len(i["refs"]),
                "retrieved": len(rule_ids),
                "chars": trace["retrieval_chars"],
            }
        )

    total = sum(len(r["refs"]) for r in rows)
    hit = sum(len(r["refs"]) - len(r["missed"]) for r in rows)
    by_cat = defaultdict(lambda: [0, 0])
    for r in rows:
        by_cat[r["category"]][0] += len(r["refs"]) - len(r["missed"])
        by_cat[r["category"]][1] += len(r["refs"])
    summary = {
        "tag": tag,
        "split": split,
        "embeddings": use_emb,
        "questions": len(rows),
        "gold_rules": total,
        "recall": round(hit / total, 4) if total else 0,
        "questions_fully_covered": sum(1 for r in rows if not r["missed"]),
        "avg_rules_in_context": round(sum(r["retrieved"] for r in rows) / len(rows), 1) if rows else 0,
        "avg_context_chars": round(sum(r["chars"] for r in rows) / len(rows)) if rows else 0,
        "by_category": {k: f"{v[0]}/{v[1]}" for k, v in sorted(by_cat.items())},
        "misses": {r["id"]: r["missed"] for r in rows if r["missed"]},
    }
    RESULTS.mkdir(parents=True, exist_ok=True)
    (RESULTS / f"{tag}.json").write_text(json.dumps({"summary": summary, "rows": rows}, indent=1))
    print(json.dumps(summary, indent=1))


def parse_opts(token: str) -> dict:
    out = {}
    for part in filter(None, token.split(",")):
        k, _, v = part.partition("=")
        out[k.strip()] = v.strip()
    return out


if __name__ == "__main__":
    opts = parse_opts(sys.argv[1] if len(sys.argv) > 1 else "")
    if opts.get("seed"):
        n = seed_cache_from_results(opts["seed"].split("/"), planner_key())
        print(f"seeded {n} plans")
    else:
        asyncio.run(main(opts))
