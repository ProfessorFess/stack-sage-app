"""
Phase 2: model and effort sweep. Ready to run, not yet run (the v3 spend cap is $0).

    python -m evals.bench.sweep plan                 # free: print each config's estimated cost
    STACK_SAGE_CAP_USD=12 python -m evals.bench.sweep run [only=name,name]

Each config answers the same 150 se-dev questions (tunable, CC BY-SA) and the
150-question RulesGuru compare-medium subset (measure-only), on the flex tier.
Results land in evals/results/bench/sweep-<config>-<set>.jsonl and are compared
with `python -m evals.bench.report`.

Cost estimates use the average judge tokens per question from the full RulesGuru
run (gpt-5.4-mini, low effort) and today's prices in stack_sage/judge/usage.py.
Output tokens are scaled for effort (medium x2.5, high x5): a rough guess, so the
real run is stopped by the cap, not by these numbers.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
from dataclasses import dataclass

from evals.bench.common import RESULTS
from stack_sage.judge.usage import price_for

PLANNER_EST_USD = 0.0004  # planner + embeddings per question, roughly constant across configs
EFFORT_OUT = {"low": 1.0, "medium": 2.5, "high": 5.0}
SETS = [("se-dev", None, 150), ("rulesguru", "compare-medium", 150)]


@dataclass(frozen=True)
class Config:
    name: str
    model: str
    effort: str


CONFIGS = [
    Config("54mini-low", "gpt-5.4-mini", "low"),  # today's judge: the baseline
    Config("54mini-med", "gpt-5.4-mini", "medium"),
    Config("6luna-low", "gpt-6-luna", "low"),
    Config("6luna-med", "gpt-6-luna", "medium"),
    Config("56luna-med", "gpt-5.6-luna", "medium"),
    Config("61terra-low", "gpt-6.1-terra", "low"),
    Config("61terra-med", "gpt-6.1-terra", "medium"),
    Config("61sol-low", "gpt-6.1-sol", "low"),
    Config("61sol-med", "gpt-6.1-sol", "medium"),  # the planned tier-2 candidate
]


def avg_tokens() -> dict:
    with open(RESULTS / "rg-full.jsonl") as fh:
        rows = [json.loads(line) for line in fh]
    rows = [r for r in rows if r.get("tokens")]
    n = len(rows)
    return {k: sum(r["tokens"][k] for r in rows) / n for k in ("input", "cached", "output")}


def est_per_question(cfg: Config, tok: dict, flex: bool = True) -> float:
    inp, cached, out = price_for(cfg.model)
    usd = ((tok["input"] - tok["cached"]) * inp + tok["cached"] * cached + tok["output"] * EFFORT_OUT[cfg.effort] * out) / 1e6
    return usd * (0.5 if flex else 1) + PLANNER_EST_USD


def plan() -> float:
    tok = avg_tokens()
    n = sum(k for *_, k in SETS)
    print(f"avg judge tokens/question: in {tok['input']:.0f} (cached {tok['cached']:.0f}), out {tok['output']:.0f}")
    print(f"{'config':14s} {'model':15s} {'effort':7s} {'$/q':>8s} {'$ for ' + str(n):>9s}")
    total = 0.0
    for c in CONFIGS:
        q = est_per_question(c, tok)
        total += q * n
        print(f"{c.name:14s} {c.model:15s} {c.effort:7s} {q:8.4f} {q * n:9.2f}")
    print(f"{'all configs':38s} {total:9.2f}")
    return total


def run(only: set[str] | None = None) -> None:
    for c in CONFIGS:
        if only and c.name not in only:
            continue
        for set_name, subset, limit in SETS:
            tag = f"sweep-{c.name}-{set_name}"
            args = [sys.executable, "-m", "evals.bench.run", f"set={set_name}", f"effort={c.effort}", f"limit={limit}", f"tag={tag}"]
            if subset:
                args.append(f"subset={subset}")
            env = {**os.environ, "STACK_SAGE_JUDGE_MODEL": c.model}
            print("→", " ".join(args[2:]), f"[{c.model}]", file=sys.stderr)
            subprocess.run(args, env=env, check=True)


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "plan"
    opts = dict(a.split("=", 1) for a in sys.argv[2:] if "=" in a)
    if cmd == "plan":
        plan()
    elif cmd == "run":
        run(set(opts["only"].split(",")) if "only" in opts else None)
    else:
        raise SystemExit("usage: python -m evals.bench.sweep [plan|run only=a,b]")
