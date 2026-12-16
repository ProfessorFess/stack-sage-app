"""Shared paths, metered model calls and the bench spend cap."""
from __future__ import annotations

import asyncio
import json
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
# The bench keeps its own spend ledger and cap per work round (v3: $0 until the owner raises STACK_SAGE_CAP_USD).
os.environ.setdefault("STACK_SAGE_LEDGER", str(ROOT / ".overnight" / "spend-v3.json"))
os.environ.setdefault("STACK_SAGE_CAP_USD", "0")
# no SQL echo or dev-mode error detail during benchmark runs
os.environ["ENVIRONMENT"] = "test"

from openai import AsyncOpenAI  # noqa: E402

from stack_sage.config import get_settings  # noqa: E402
from stack_sage.judge import budget  # noqa: E402
from stack_sage.judge.usage import Ledger  # noqa: E402

EXTERNAL = ROOT / "evals" / "data" / "external"  # raw third-party data, not committed
BENCH_DATA = ROOT / "evals" / "data" / "bench"  # built question sets
RESULTS = ROOT / "evals" / "results" / "bench"
REPORTS = ROOT / "evals" / "reports"

RG_SNAPSHOT = EXTERNAL / "rulesguru_snapshot.json"
RG_ITEMS = EXTERNAL / "rulesguru_items.jsonl"  # derived from RulesGuru text, so also kept out of git
RG_VARIANTS = EXTERNAL / "rulesguru_variants.jsonl"
RULINGS_RAW = EXTERNAL / "scryfall_rulings.jsonl.gz"
ORACLE_RAW = EXTERNAL / "scryfall_oracle_cards.jsonl.gz"
RULINGS_ITEMS = BENCH_DATA / "rulings_questions.jsonl"
SUBSETS = BENCH_DATA / "subsets.json"

for d in (EXTERNAL, BENCH_DATA, RESULTS, REPORTS, ROOT / ".overnight"):
    d.mkdir(parents=True, exist_ok=True)


class Budget:
    """Meter model calls into the bench ledger and stop before the cap."""

    def __init__(self, label: str):
        self.label = label
        self.ledger = Ledger()
        self._recorded = 0
        self.lock = asyncio.Lock()

    async def flush(self) -> float:
        async with self.lock:
            new = self.ledger.calls[self._recorded :]
            self._recorded = len(self.ledger.calls)
            usd = sum(c.cost for c in new)
            if usd:
                budget.add(usd, self.label)
            return budget.spent()

    def check(self) -> None:
        if budget.spent() >= budget.CAP_USD - budget.SAFETY_MARGIN_USD:
            raise budget.BudgetExceeded(f"bench cap ${budget.CAP_USD:.2f} reached (spent ${budget.spent():.2f})")


def client(flex: bool = False) -> AsyncOpenAI:
    key = get_settings().OPENAI_API_KEY
    return AsyncOpenAI(api_key=key, timeout=900, max_retries=6) if flex else AsyncOpenAI(api_key=key)


async def structured(
    cl: AsyncOpenAI,
    meter: Budget,
    *,
    model: str,
    system: str,
    user: str,
    schema: dict,
    effort: str | None = None,
    flex: bool = False,
    max_tokens: int = 4000,
) -> dict:
    """One JSON-schema chat call, metered. Reasoning models get an effort; others temperature 0."""
    meter.check()
    kwargs: dict = {
        "model": model,
        "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
        "response_format": {"type": "json_schema", "json_schema": schema},
        "max_completion_tokens": max_tokens,
    }
    if model.startswith(("gpt-5", "o")):
        extra = {"reasoning_effort": effort or "low"}
        if flex:
            extra["service_tier"] = "flex"
        kwargs["extra_body"] = extra
    else:
        kwargs["temperature"] = 0
    r = await cl.chat.completions.create(**kwargs)
    meter.ledger.record_openai(r, meter.label)
    await meter.flush()
    return json.loads(r.choices[0].message.content)


def read_jsonl(path: Path) -> list[dict]:
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]


def read_results(path: Path) -> list[dict]:
    """Result rows, one per question: the latest attempt wins, and an attempt that crashed
    (rate limit, timeout) is dropped so the question counts as not yet answered."""
    latest: dict[str, dict] = {}
    for r in read_jsonl(path):
        latest[r["id"]] = r
    return [r for r in latest.values() if not r.get("error")]


def write_jsonl(path: Path, rows: list[dict]) -> None:
    path.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows))
