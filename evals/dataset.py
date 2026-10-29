"""
Loading the eval questions.

Splits:
  dev, heldout             v1 set (155 questions; heldout has been partly seen, so it's a regression check)
  hard-dev                 v2 hard set, used for tuning
  hard-heldout             v2 hard set, frozen: only loaded with final=True
  all                      everything except hard-heldout
  final                    hard-heldout (requires final=True)
"""
from __future__ import annotations

import json
from pathlib import Path

DATA = Path(__file__).resolve().parent / "data"
FILES = [DATA / "questions.jsonl", DATA / "hard_questions.jsonl"]
FROZEN = "hard-heldout"


class FrozenSplitError(RuntimeError):
    pass


def load(split: str = "dev", final: bool = False) -> list[dict]:
    items = []
    for f in FILES:
        if f.exists():
            items += [json.loads(line) for line in f.read_text().splitlines() if line.strip()]
    if split in (FROZEN, "final"):
        if not final:
            raise FrozenSplitError(
                "hard-heldout is frozen until the final score. Pass final=1 only for the one scoring run."
            )
        return [i for i in items if i["split"] == FROZEN]
    if split == "all":
        return [i for i in items if i["split"] != FROZEN]
    return [i for i in items if i["split"] == split]
