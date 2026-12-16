"""
Run the judge (or a comparison system) over a bench question set and grade every answer.

    python -m evals.bench.run set=rulesguru tag=rg-full
    python -m evals.bench.run set=rulesguru subset=compare system=bare tag=cmp-bare
    python -m evals.bench.run set=rulings tag=rulings-full
    python -m evals.bench.run set=rulesguru subset=speed tier=default conc=1 tag=speed

Options (key=value, space separated):
  set      rulesguru | rulings | inhouse | inhouse-final | variants
  subset   smoke | repeat | compare | compare-medium | speed   (see evals/data/bench/subsets.json)
  system   judge (default) | bare (same model, no card data or rules lookup)
  effort   reasoning effort for the judge (default: the app's setting, "low")
  tier     flex (default: half price, slower) | default (real latency)
  conc     concurrent questions (default 10)
  limit    first N questions
  suffix   only ids ending with this (variants: -v1 for one card-swapped version per question)
  tag      results go to evals/results/bench/<tag>.jsonl (resumable: finished ids are skipped)

Grading is the same as evals.run: a grader model checks the answer against the
gold answer's required conclusions, and any cited rule number that doesn't exist
in the Comprehensive Rules fails the answer.
"""
from __future__ import annotations

import asyncio
import json
import os
import re
import sys
import time

from evals.bench.common import RESULTS, client, read_results  # sets the bench ledger first
from evals.bench.datasets import load_set
from evals.run import BotAnswer, bad_citations, grade
from stack_sage.judge import budget
from stack_sage.judge.cr import get_cr
from stack_sage.judge.usage import start_ledger

JUDGE_MODEL = os.environ.get("STACK_SAGE_JUDGE_MODEL", "gpt-5.4-mini")  # the sweep sets this
EST_COST = {"judge": 0.0055, "bare": 0.0015}  # per question incl. grading, at flex prices

BARE_SYSTEM = """You are a Magic: The Gathering rules judge. Answer the player's rules question.
Give a definite ruling, verdict first, then a short explanation, and cite the Comprehensive Rules numbers that decide it. Never invent rule numbers."""
BARE_SCHEMA = {
    "name": "ruling",
    "strict": True,
    "schema": {
        "type": "object",
        "additionalProperties": False,
        "properties": {
            "ruling": {"type": "string"},
            "explanation": {"type": "string"},
            "citations": {"type": "array", "items": {"type": "string"}},
        },
        "required": ["ruling", "explanation", "citations"],
    },
}

_judges: dict = {}


def _judge(effort: str, tier: str):
    from stack_sage.config import get_settings
    from stack_sage.judge.cards import get_store
    from stack_sage.judge.pipeline import PLANNER_MODEL, Judge, ensemble_kwargs

    key = (effort, tier)
    if key not in _judges:
        s = get_settings()
        _judges[key] = Judge(
            get_cr(),
            get_store(),
            client(flex=tier == "flex"),
            model=JUDGE_MODEL,
            planner_model=s.JUDGE_PLANNER_MODEL or PLANNER_MODEL,
            reasoning_effort=effort,
            service_tier="flex" if tier == "flex" else "",
            planner_effort=s.JUDGE_PLANNER_EFFORT,
            **ensemble_kwargs(s),
        )
    return _judges[key]


async def answer_judge(item: dict, effort: str, tier: str) -> BotAnswer:
    j = _judge(effort, tier)
    res = await j.answer(item["question"], hide_rulings=item.get("hide_rulings"))
    return BotAnswer(
        ruling=res.ruling if not res.needs_clarification else (res.clarifying_question or res.ruling),
        explanation=res.explanation,
        citations=[c.rule for c in res.citations],
        needs_clarification=res.needs_clarification,
        trace={**res.trace, "scope": res.scope, "confidence": res.confidence, "cards_seen": [c.name for c in res.cards]},
    )


async def answer_bare(item: dict, effort: str, tier: str) -> BotAnswer:
    cl = client(flex=tier == "flex")
    extra = {"reasoning_effort": effort}
    if tier == "flex":
        extra["service_tier"] = "flex"
    t0 = time.monotonic()
    r = await cl.chat.completions.create(
        model=JUDGE_MODEL,
        messages=[{"role": "system", "content": BARE_SYSTEM}, {"role": "user", "content": item["question"]}],
        response_format={"type": "json_schema", "json_schema": BARE_SCHEMA},
        max_completion_tokens=8000,
        extra_body=extra,
    )
    from stack_sage.judge.usage import record_openai

    record_openai(r, "bare")
    out = json.loads(r.choices[0].message.content)
    return BotAnswer(
        ruling=out["ruling"],
        explanation=out["explanation"],
        citations=out["citations"],
        trace={"timing_s": {"reason": round(time.monotonic() - t0, 2)}},
    )


_NUM = re.compile(r"(\d{3}\.\d+)")


def _rule_overlap(cited: list[str], gold: list[str]) -> dict:
    """Compare cited and gold rules at numbered-rule level (702.19b and 702.19c both count as 702.19)."""
    c = {m.group(1) for x in cited if (m := _NUM.search(x))}
    g = {m.group(1) for x in gold if (m := _NUM.search(x))}
    if not g:
        return {}
    hit = len(c & g)
    return {"gold": len(g), "cited": len(c), "hit": hit}


async def main(opts: dict) -> None:
    set_name = opts.get("set", "rulesguru")
    system = opts.get("system", "judge")
    effort = opts.get("effort", "low")
    tier = opts.get("tier", "flex")
    conc = int(opts.get("conc", 10))
    tag = opts.get("tag") or f"{set_name}-{opts.get('subset', 'all')}-{system}-{effort}"
    items = load_set(set_name, subset=opts.get("subset"))
    items = [i for i in items if i.get("gradable", True)]
    if "suffix" in opts:  # e.g. suffix=-v1: only the first card-swapped version of each question
        items = [i for i in items if i["id"].endswith(opts["suffix"])]
    if "limit" in opts:
        items = items[: int(opts["limit"])]

    out_path = RESULTS / f"{tag}.jsonl"
    done = {r["id"] for r in read_results(out_path)}
    todo = [i for i in items if i["id"] not in done]
    est = EST_COST[system] * len(todo) * (2 if effort == "medium" else 1) * (2 if tier != "flex" else 1)
    print(f"[{tag}] {len(items)} questions ({len(done)} done), est ${est:.2f}; bench spent ${budget.spent():.2f} of ${budget.CAP_USD:.2f}", flush=True)
    budget.require(est, f"run {tag}")
    meta = {"tag": tag, "set": set_name, "subset": opts.get("subset"), "system": system, "effort": effort, "tier": tier, "model": JUDGE_MODEL}
    (RESULTS / f"{tag}.meta.json").write_text(json.dumps(meta, indent=1))

    cr = get_cr()
    grader = client()
    sem = asyncio.Semaphore(conc)
    lock = asyncio.Lock()
    stop = asyncio.Event()
    counts = {"n": 0, "ok": 0}
    fh = out_path.open("a")

    async def one(item: dict) -> None:
        async with sem:
            if stop.is_set():
                return
            ledger = start_ledger()
            t0 = time.monotonic()
            err = None
            try:
                fn = answer_judge if system == "judge" else answer_bare
                ans = await fn(item, effort, tier)
            except Exception as exc:  # a crash is a wrong answer, not a crashed run
                ans, err = BotAnswer(ruling=f"[error] {type(exc).__name__}: {exc}"), repr(exc)[:300]
            latency = time.monotonic() - t0
            bot_cost = ledger.cost
            try:
                ok, why = await grade(grader, item, ans) if err is None else (False, "bot raised an error")
            except Exception as exc:
                ok, why = False, f"grader error: {exc!r}"[:300]
            bad = bad_citations(cr, ans)
            if bad and ok:
                ok, why = False, f"invented rule number(s) {bad}; {why}"
            trace = ans.trace or {}
            row = {
                "id": item["id"],
                "source": item.get("source"),
                "variant_of": item.get("variant_of"),
                "category": item.get("category"),
                "tags": item.get("tags", []),
                "level": item.get("level"),
                "complexity": item.get("complexity"),
                "correct": ok,
                "reason": why,
                "bad_citations": bad,
                "error": err,
                "latency_s": round(latency, 2),
                "timing_s": trace.get("timing_s"),
                "passes": trace.get("passes"),
                "risk": trace.get("risk"),
                "scope": trace.get("scope"),
                "clarified": ans.needs_clarification,
                "bot_cost_usd": round(bot_cost, 6),
                "total_cost_usd": round(ledger.cost, 6),
                "tokens": ledger.tokens,
                "rule_overlap": _rule_overlap(ans.citations, item.get("refs", [])),
                # what the judge was shown, so retrieval misses can be told apart from reasoning misses
                "seen": {
                    "rules": trace.get("rules"),
                    "cards": trace.get("cards_seen"),
                    "card_matches": trace.get("card_matches"),
                    "names_dropped": trace.get("names_dropped"),
                    "plan_rules": (trace.get("plan") or {}).get("rules"),
                },
                "confidence": trace.get("confidence"),
                "answer": {"ruling": ans.ruling, "explanation": ans.explanation, "citations": ans.citations},
            }
            async with lock:
                budget.add(ledger.cost, f"bench:{tag}")
                fh.write(json.dumps(row, ensure_ascii=False) + "\n")
                fh.flush()
                counts["n"] += 1
                counts["ok"] += ok
                if counts["n"] % 25 == 0 or not ok:
                    mark = "ok" if ok else "XX"
                    print(f"{mark} {item['id']:<14} {latency:5.1f}s  [{counts['ok']}/{counts['n']}] ${budget.spent():.2f}  {'' if ok else why[:110]}", flush=True)
                if budget.spent() >= budget.CAP_USD - budget.SAFETY_MARGIN_USD:
                    print(f"!! bench cap reached (${budget.spent():.2f}); stopping", flush=True)
                    stop.set()

    await asyncio.gather(*(one(i) for i in todo))
    fh.close()
    rows = read_results(out_path)
    k = sum(r["correct"] for r in rows)
    print(f"DONE {tag}: {k}/{len(rows)} = {k / max(len(rows), 1):.1%}; bench spent ${budget.spent():.2f}", flush=True)


def parse(argv: list[str]) -> dict:
    return dict(a.split("=", 1) for a in argv if "=" in a)


if __name__ == "__main__":
    asyncio.run(main(parse(sys.argv[1:])))
