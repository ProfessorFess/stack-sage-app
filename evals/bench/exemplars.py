"""
Phase 5: build the worked-example store from tunable data only (free, no model calls).

    python -m evals.bench.exemplars          # writes evals/data/external/exemplars.jsonl

Sources: Stack Exchange se-dev (CC BY-SA, kept out of git) and Stack Sage's own `dev`
split. Never RulesGuru (license) and never a test or held-out split (leakage). To use it:
JUDGE_EXEMPLARS_PATH=evals/data/external/exemplars.jsonl, then evaluate on se-test,
RulesGuru, or the in-house held-out sets.
"""
from __future__ import annotations

from evals.bench.common import EXTERNAL
from evals.bench.datasets import load_set
from stack_sage.judge.exemplars import build_from_items

STORE = EXTERNAL / "exemplars.jsonl"


def build() -> int:
    from evals.dataset import load

    items = load_set("se-dev")
    for r in load("dev"):
        items.append({**r, "source": "inhouse"})
    return build_from_items([i for i in items if i.get("gold")], STORE)


if __name__ == "__main__":
    print(build(), "exemplars written to", STORE)
