"""
Phase 5: worked examples. Before answering, the judge sees the most similar solved
questions from a store built only from tunable data (Stack Exchange se-dev and Stack
Sage's own sets; never RulesGuru, whose license forbids it, and never a test split).

Turned on with JUDGE_EXEMPLARS_PATH pointing at a JSONL of
{"id", "question", "answer", "cards"?: [...], "source"?: "..."}. Matching is BM25 over
the question text, boosted when the two questions share card names. No model calls.
"""
from __future__ import annotations

import json
import math
import re
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

from stack_sage.judge.cr import _tokens

MAX_ANSWER_CHARS = 1200


@dataclass(frozen=True)
class Exemplar:
    id: str
    question: str
    answer: str
    cards: tuple[str, ...] = ()
    source: str = ""


def _norm(s: str) -> str:
    return re.sub(r"\W+", " ", s.lower()).strip()


class ExemplarStore:
    def __init__(self, exemplars: list[Exemplar], k1: float = 1.4, b: float = 0.7):
        self.items = exemplars
        self._tf = [Counter(_tokens(e.question)) for e in exemplars]
        self._len = [sum(tf.values()) for tf in self._tf]
        self._avg = sum(self._len) / max(len(self._len), 1)
        df: Counter = Counter()
        for tf in self._tf:
            df.update(tf.keys())
        n = len(exemplars)
        self._idf = {t: math.log(1 + (n - d + 0.5) / (d + 0.5)) for t, d in df.items()}
        self._k1, self._b = k1, b
        self._norm_q = [_norm(e.question) for e in exemplars]

    @classmethod
    def load(cls, path: str | Path) -> ExemplarStore:
        rows = []
        with open(path) as fh:
            for line in fh:
                r = json.loads(line)
                rows.append(Exemplar(r["id"], r["question"], r["answer"], tuple(r.get("cards", [])), r.get("source", "")))
        return cls(rows)

    def search(self, question: str, k: int = 2, min_score: float = 8.0, cards: list[str] | None = None) -> list[Exemplar]:
        """The k most similar exemplars, skipping the question itself (so a dev-set run can't see its own answer)."""
        q = set(_tokens(question))
        own = _norm(question)
        want = {c.lower() for c in (cards or [])}
        scored = []
        for i, tf in enumerate(self._tf):
            if self._norm_q[i] == own:
                continue
            s = 0.0
            for t in q:
                f = tf.get(t)
                if f:
                    s += self._idf[t] * f * (self._k1 + 1) / (f + self._k1 * (1 - self._b + self._b * self._len[i] / self._avg))
            shared = want & {c.lower() for c in self.items[i].cards}
            s += 5.0 * len(shared)
            if s >= min_score:
                scored.append((s, i))
        scored.sort(reverse=True)
        return [self.items[i] for _, i in scored[:k]]


def render(examples: list[Exemplar]) -> str:
    if not examples:
        return ""
    parts = ["WORKED EXAMPLES (similar questions answered by experienced judges; the rules excerpts are still the authority, and your question may differ in a way that changes the answer)"]
    for n, e in enumerate(examples, 1):
        ans = e.answer if len(e.answer) <= MAX_ANSWER_CHARS else e.answer[:MAX_ANSWER_CHARS].rsplit(" ", 1)[0] + " …"
        parts.append(f"Example {n}\nQ: {e.question.strip()}\nA: {ans.strip()}")
    return "\n\n".join(parts)


def build_from_items(items: list[dict], path: str | Path) -> int:
    """Write an exemplar store from bench items (question + gold). Callers pick tunable, non-test items."""
    n = 0
    with open(path, "w") as fh:
        for it in items:
            if it.get("source") == "rulesguru" or it.get("split") == "test":
                continue  # licence and leakage guards
            fh.write(json.dumps({"id": it["id"], "question": it["question"], "answer": it["gold"], "cards": it.get("cards", []), "source": it.get("source", "")}) + "\n")
            n += 1
    return n
