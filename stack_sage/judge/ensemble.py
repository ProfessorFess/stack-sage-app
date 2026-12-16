"""
Phase 3 of the accuracy plan: sample the cheap judge several times, vote, and send
hard or contested questions to a stronger model.

Everything here is pure (no model calls) so it can be unit-tested; the Judge wires
it in. It is off by default (JUDGE_SAMPLES=1, no JUDGE_ESCALATE_MODEL), so the
judge behaves exactly as before until a measured run turns it on.
"""
from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass, field

_NUMBER_WORDS = {
    "zero": "0", "no": "0", "none": "0", "one": "1", "two": "2", "three": "3", "four": "4", "five": "5",
    "six": "6", "seven": "7", "eight": "8", "nine": "9", "ten": "10",
}
_YES = {"yes", "yeah", "correct", "it can", "they can", "it does", "it will", "they do", "they will"}
_NO = {"no", "nope", "it can't", "it cannot", "they can't", "they cannot", "it doesn't", "it won't", "they don't", "they won't"}
_STOP = {"the", "a", "an", "it", "they", "will", "be", "is", "are", "and", "of", "to", "its", "their", "that"}


def verdict_key(out: dict) -> str:
    """Reduce a ruling to a comparable verdict: 'clarify', 'yes', 'no', 'n:<number>', or its key words.

    Two samples agree when their keys are equal. The key is deliberately coarse: it compares
    the conclusion the ruling leads with, not the explanation.
    """
    if out.get("needs_clarification"):
        return "clarify"
    ruling = (out.get("ruling") or "").strip().lower().replace("’", "'")
    first = re.split(r"(?<=[.!?])\s|;|\n", ruling, maxsplit=1)[0].strip(" .!")
    lead = re.split(r"[,.!:]", first, maxsplit=1)[0].strip()
    if lead in _YES or first.startswith("yes"):
        return "yes"
    if lead in _NO or re.match(r"no\b(?! (more|other|one|player|creature|card|damage|mana|life|counters?|tokens?)\b)", first):
        return "no"
    m = re.match(r"(-?\d+|" + "|".join(_NUMBER_WORDS) + r")\b", first)
    if m:
        return "n:" + _NUMBER_WORDS.get(m.group(1), m.group(1))
    words = [w for w in re.findall(r"[a-z0-9/+-]+", lead) if w not in _STOP]
    return "t:" + " ".join(words[:6])


@dataclass
class Vote:
    winner: int  # index of the chosen sample
    keys: list[str]
    counts: dict[str, int]
    split: bool  # samples disagreed


def vote(outs: list[dict]) -> Vote:
    """Majority vote on the verdict. Ties go to the earliest sample with the most confident answer."""
    keys = [verdict_key(o) for o in outs]
    counts = Counter(keys)
    top = max(counts.values())
    leaders = {k for k, c in counts.items() if c == top}
    rank = {"high": 2, "medium": 1, "low": 0}
    best = max(
        (i for i, k in enumerate(keys) if k in leaders),
        key=lambda i: (rank.get(outs[i].get("confidence"), 0), -i),
    )
    return Vote(winner=best, keys=keys, counts=dict(counts), split=len(counts) > 1)


@dataclass
class EscalationPolicy:
    """When a question goes to the stronger tier-2 model."""

    on_split: bool = True
    on_high_risk: bool = True
    min_cards: int = 4  # 0 disables
    max_context_chars: int = 18_000  # 0 disables
    on_low_confidence: bool = True

    def reasons(self, *, split: bool, high_risk: bool, n_cards: int, context_chars: int, confidence: str) -> list[str]:
        why: list[str] = []
        if self.on_split and split:
            why.append("split vote")
        if self.on_high_risk and high_risk:
            why.append("high risk")
        if self.min_cards and n_cards >= self.min_cards:
            why.append(f"{n_cards} cards")
        if self.max_context_chars and context_chars > self.max_context_chars:
            why.append("long context")
        if self.on_low_confidence and confidence == "low":
            why.append("low confidence")
        return why


@dataclass
class EnsembleTrace:
    samples: int = 1
    keys: list[str] = field(default_factory=list)
    split: bool = False
    escalated: list[str] = field(default_factory=list)
    tier2_model: str = ""
    tier2_agreed_with_vote: bool | None = None
