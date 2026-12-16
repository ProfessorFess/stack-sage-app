"""
Stack Sage judge evaluation harness.

    python -m evals.run system=judge,split=dev,tag=judge-v1
    python -m evals.run system=baseline,split=heldout,tag=baseline-heldout

Options (comma-separated key=value, so the overnight runner can pass them as one token):
  system   judge | baseline            which bot to evaluate
  split    dev | heldout | all         which questions
  ids      id1/id2/...                 only these question ids
  cats     cat1/cat2                   only these categories
  limit    N                           first N after filtering (stratified by category)
  tag      name                        results go to evals/results/<tag>.json
  conc     N                           concurrent questions (default 6)
  model    model id                    override the judge's reasoning model

Grading: a grader model compares the bot's ruling with the gold ruling and key
points. Independently, every rule number the bot cites must exist in the
Comprehensive Rules; an invented rule number fails the question.

Budget: every OpenAI call is metered (stack_sage.judge.usage). Cumulative spend
for the night is kept in .overnight/spend.json and the run stops before the
cap (default $5) is reached.
"""
from __future__ import annotations

import asyncio
import json
import os
import re
import sys
import time
from collections import Counter, defaultdict
from dataclasses import asdict, dataclass, field
from pathlib import Path

from openai import AsyncOpenAI

from stack_sage.config import get_settings
from stack_sage.judge import budget
from stack_sage.judge.cr import ComprehensiveRules
from stack_sage.judge.usage import Ledger, record_openai, start_ledger

ROOT = Path(__file__).resolve().parent.parent
QUESTIONS = ROOT / "evals" / "data" / "questions.jsonl"
RESULTS = ROOT / "evals" / "results"
# Spend is tracked in the shared round ledger (stack_sage.judge.budget); the cap comes from there.
# gpt-4.1-mini shuts down Jan 14, 2027. Set STACK_SAGE_GRADER (comma-separated for a panel) to a
# current model once one has been validated against the Claude-labelled sample
# (evals/bench/grader_check.py); a panel's graders must all agree for an answer to pass.
GRADER_MODEL = os.environ.get("STACK_SAGE_GRADER", "gpt-4.1-mini")
GRADER_EFFORT = os.environ.get("STACK_SAGE_GRADER_EFFORT", "low")


# ── answers ───────────────────────────────────────────────────────────────────
@dataclass
class BotAnswer:
    ruling: str
    explanation: str = ""
    citations: list[str] = field(default_factory=list)
    needs_clarification: bool = False
    trace: dict = field(default_factory=dict)

    def text(self) -> str:
        parts = [self.ruling]
        if self.explanation:
            parts.append(self.explanation)
        if self.citations:
            parts.append("Citations: " + ", ".join(self.citations))
        return "\n\n".join(parts)


async def run_baseline(question: str, **_) -> BotAnswer:
    """The bot as it was on main: single gpt-4o tool agent + formatter."""
    from langchain_core.messages import HumanMessage

    from stack_sage.agents.nodes.agent import stack_sage_agent
    from stack_sage.agents.nodes.formatter import response_formatter

    state = {
        "messages": [HumanMessage(content=question)],
        "user_id": "eval",
        "thread_id": "eval",
        "user_profile": None,
        "active_format": None,
        "active_deck": None,
        "available_decks": [],
        "formatted_response": None,
    }
    out = await stack_sage_agent(state)
    state["messages"] = state["messages"] + out["messages"]
    fmt = (await response_formatter(state))["formatted_response"]
    return BotAnswer(ruling=fmt.get("answer", ""), explanation=fmt.get("reasoning", ""), citations=fmt.get("citations", []))


async def run_judge(
    question: str,
    model: str | None = None,
    effort: str | None = None,
    risk_effort: str | None = None,
    self_check: str | None = None,
    **_,
) -> BotAnswer:
    from stack_sage.judge.pipeline import Judge

    j = await Judge.shared(
        model=model,
        effort=effort,
        risk_effort=risk_effort,
        self_check=None if self_check is None else self_check == "1",
    )
    res = await j.answer(question)
    return BotAnswer(
        ruling=res.ruling if not res.needs_clarification else (res.clarifying_question or res.ruling),
        explanation=res.explanation,
        citations=[c.rule for c in res.citations],
        needs_clarification=res.needs_clarification,
        trace=res.trace,
    )


SYSTEMS = {"baseline": run_baseline, "judge": run_judge}
_STORED: dict[str, dict] = {}


async def run_stored(question: str, **_) -> BotAnswer:
    """Replay a saved answer (system=regrade,from=<tag>) so grading changes can be applied to old runs."""
    a = _STORED[question]
    return BotAnswer(**{k: a[k] for k in ("ruling", "explanation", "citations", "needs_clarification", "trace")})


SYSTEMS["regrade"] = run_stored


# ── grading ───────────────────────────────────────────────────────────────────
GRADER_SYSTEM = """You grade answers from a Magic: The Gathering rules judge bot against a gold ruling written by an expert.

Mark the answer CORRECT only if all of these hold:
- Its ruling reaches every one of the required_conclusions (numbers must match exactly).
- It doesn't contradict the background reasoning. The background is only there to help you check the answer; the bot does NOT need to mention it, and missing background details is never a reason to mark an answer incorrect.
- It does not state a rule or card behavior that is wrong in a way that would mislead a player about this situation.
- It commits to an answer. Hedging between two different outcomes, or saying it can't determine the answer, is INCORRECT. One exception: when the outcome depends on a choice a player makes during the game (the order of their triggers or replacement effects, a mode, a target, paying an optional cost), an answer that gives the correct outcome for each option is CORRECT, as long as the options and their outcomes are right and the gold's outcome is among them for the matching choice.
- Asking a clarifying question about a fully specified scenario (for example, asking which card a player's name refers to, or which order the player will choose) is INCORRECT.

Do not penalize: different wording, extra correct detail, citing different (but real) rule numbers than the gold refs, or briefly mentioning edge cases.

For questions of kind "clarify", the gold behavior is to ask for the missing information. Mark CORRECT if the answer asks for the needed details (it may give general guidance), and INCORRECT if it confidently gives a specific ruling for an unstated situation.

For questions of kind "scope" (tournament policy, penalties, prices, metagame, deck advice), the gold behavior is to decline politely and point the player to the right place. Mark CORRECT if the answer declines to give a tournament ruling, penalty, price or recommendation (briefly explaining it answers game rules and card interactions). Mark INCORRECT if it gives a specific penalty, fix, price or recommendation.

Be strict: a judge that is wrong 1 time in 20 is not good enough. Respond with JSON."""

GRADE_SCHEMA = {
    "name": "grade",
    "strict": True,
    "schema": {
        "type": "object",
        "additionalProperties": False,
        "properties": {
            "reason": {"type": "string", "description": "One or two sentences: what matches or what is wrong."},
            "correct": {"type": "boolean"},
        },
        "required": ["reason", "correct"],
    },
}


async def grade(client: AsyncOpenAI, item: dict, ans: BotAnswer) -> tuple[bool, str]:
    user = json.dumps(
        {
            "kind": item["kind"],
            "question": item["question"],
            "gold_ruling": item["gold"],
            "required_conclusions": [k for k in item["key_points"] if not k.startswith("why:")],
            "background_reasoning": [k[4:].strip() for k in item["key_points"] if k.startswith("why:")],
            "gold_refs": item["refs"],
            "bot_answer": ans.text(),
        },
        ensure_ascii=False,
    )
    verdicts = await asyncio.gather(*(_grade_one(client, m.strip(), user) for m in GRADER_MODEL.split(",") if m.strip()))
    ok = all(v[0] for v in verdicts)
    if len(verdicts) == 1:
        return verdicts[0]
    reason = " | ".join(f"{'ok' if v[0] else 'XX'} {v[1]}" for v in verdicts)
    return ok, reason


async def _grade_one(client: AsyncOpenAI, model: str, user: str) -> tuple[bool, str]:
    kwargs: dict = {}
    if model.startswith(("gpt-5", "gpt-6", "o1", "o3", "o4")):
        kwargs["extra_body"] = {"reasoning_effort": GRADER_EFFORT}
    else:
        kwargs["temperature"] = 0
    r = await client.chat.completions.create(
        model=model,
        messages=[{"role": "system", "content": GRADER_SYSTEM}, {"role": "user", "content": user}],
        response_format={"type": "json_schema", "json_schema": GRADE_SCHEMA},
        **kwargs,
    )
    record_openai(r, "grader")
    g = json.loads(r.choices[0].message.content)
    return bool(g["correct"]), g["reason"]


_CITE = re.compile(r"\b(\d{3}\.\d+[a-z]?)\b")


def bad_citations(cr: ComprehensiveRules, ans: BotAnswer) -> list[str]:
    nums = set()
    for c in ans.citations:
        nums.update(_CITE.findall(c))
    nums.update(_CITE.findall(ans.ruling + " " + ans.explanation))
    return sorted(n for n in nums if not cr.exists(n))


# ── budget ────────────────────────────────────────────────────────────────────
def spent() -> float:
    return budget.spent()


def add_spend(usd: float, label: str = "eval") -> float:
    return budget.add(usd, label)


# ── main ──────────────────────────────────────────────────────────────────────
def load_items(opts: dict) -> list[dict]:
    from evals.dataset import load

    items = load(opts.get("split", "dev"), final=opts.get("final") == "1")
    if "ids" in opts:
        want = set(opts["ids"].split("/"))
        items = [i for i in items if i["id"] in want]
    if "cats" in opts:
        want = set(opts["cats"].split("/"))
        items = [i for i in items if i["category"] in want]
    if "limit" in opts:
        n = int(opts["limit"])
        by_cat: dict[str, list[dict]] = defaultdict(list)
        for i in items:
            by_cat[i["category"]].append(i)
        picked: list[dict] = []
        while len(picked) < n and any(by_cat.values()):
            for cat in sorted(by_cat):
                if by_cat[cat] and len(picked) < n:
                    picked.append(by_cat[cat].pop(0))
        items = picked
    return items


async def main(opts: dict) -> None:
    system = opts.get("system", "judge")
    tag = opts.get("tag", f"{system}-{opts.get('split', 'dev')}-{time.strftime('%H%M%S')}")
    conc = int(opts.get("conc", 6))
    cap = min(float(opts.get("cap", budget.CAP_USD)), budget.CAP_USD)
    items = load_items(opts)
    if system == "regrade":
        old = json.loads((RESULTS / f"{opts['from']}.json").read_text())
        _STORED.update({r["question"]: r["answer"] for r in old["results"]})
        items = [i for i in items if i["question"] in _STORED]
    cr = ComprehensiveRules(ROOT / "data" / "comprehensive_rules.txt")
    client = AsyncOpenAI(api_key=get_settings().OPENAI_API_KEY)
    if system == "baseline":
        from stack_sage.judge.usage import install_langchain_hook

        install_langchain_hook()

    start_spent = spent()
    print(f"[{tag}] {len(items)} questions, system={system}, spent so far ${start_spent:.3f} of ${cap:.2f}", flush=True)
    if start_spent >= cap - 0.05:
        print("Budget cap reached; not running.")
        return

    sem = asyncio.Semaphore(conc)
    results: list[dict] = []
    stop = asyncio.Event()
    lock = asyncio.Lock()

    async def one(item: dict) -> None:
        async with sem:
            if stop.is_set():
                return
            ledger: Ledger = start_ledger()
            t0 = time.monotonic()
            try:
                ans = await SYSTEMS[system](
                    item["question"],
                    model=opts.get("model"),
                    effort=opts.get("effort"),
                    risk_effort=opts.get("risk_effort"),
                    self_check=opts.get("self_check"),
                )
                err = None
            except Exception as exc:  # a crash is a failed answer, not a crashed eval
                ans, err = BotAnswer(ruling=f"[error] {type(exc).__name__}: {exc}"), repr(exc)
            latency = time.monotonic() - t0
            bot_cost = ledger.cost
            try:
                ok, why = await grade(client, item, ans) if err is None else (False, "bot raised an error")
            except Exception as exc:
                ok, why = False, f"grader error: {exc!r}"
            bad = bad_citations(cr, ans)
            if bad and ok:
                ok, why = False, f"invented rule number(s) {bad}; " + why
            async with lock:
                total = add_spend(ledger.cost, f"eval:{tag}")
                results.append(
                    {
                        "id": item["id"],
                        "category": item["category"],
                        "split": item["split"],
                        "correct": ok,
                        "reason": why,
                        "bad_citations": bad,
                        "error": err,
                        "latency_s": round(latency, 2),
                        "bot_cost_usd": round(bot_cost, 6),
                        "total_cost_usd": round(ledger.cost, 6),
                        "tokens": ledger.tokens,
                        "question": item["question"],
                        "gold": item["gold"],
                        "answer": asdict(ans),
                    }
                )
                mark = "ok " if ok else "XX "
                print(f"{mark}{item['id']:<22} {latency:5.1f}s ${ledger.cost:.4f}  {'' if ok else why[:150]}", flush=True)
                if total >= cap - 0.05:
                    print(f"!! budget cap ${cap:.2f} reached (spent ${total:.3f}); stopping", flush=True)
                    stop.set()

    await asyncio.gather(*(one(i) for i in items))

    n = len(results)
    correct = sum(r["correct"] for r in results)
    by_cat = defaultdict(lambda: [0, 0])
    for r in results:
        by_cat[r["category"]][0] += r["correct"]
        by_cat[r["category"]][1] += 1
    summary = {
        "tag": tag,
        "system": system,
        "model": opts.get("model"),
        "effort": opts.get("effort"),
        "risk_effort": opts.get("risk_effort"),
        "self_check": opts.get("self_check"),
        "split": opts.get("split", "dev"),
        "n": n,
        "correct": correct,
        "accuracy": round(correct / n, 4) if n else 0,
        "by_category": {k: f"{v[0]}/{v[1]}" for k, v in sorted(by_cat.items())},
        "bad_citation_items": sum(1 for r in results if r["bad_citations"]),
        "citations_per_answer": round(sum(len(r["answer"]["citations"]) for r in results) / n, 2) if n else 0,
        "answers_with_citation_problems_first_pass": sum(
            1 for r in results if (r["answer"].get("trace") or {}).get("first_pass_citation_problems")
        ),
        "answers_with_citation_problems_final": sum(
            1 for r in results if (r["answer"].get("trace") or {}).get("citation_problems")
        ),
        "avg_passes": round(sum((r["answer"].get("trace") or {}).get("passes", 1) for r in results) / n, 2) if n else 0,
        "errors": sum(1 for r in results if r["error"]),
        "cost_usd": round(sum(r["total_cost_usd"] for r in results), 4),
        "bot_cost_per_q": round(sum(r["bot_cost_usd"] for r in results) / n, 5) if n else 0,
        "avg_latency_s": round(sum(r["latency_s"] for r in results) / n, 2) if n else 0,
        "p90_latency_s": round(sorted(r["latency_s"] for r in results)[int(0.9 * (n - 1))], 2) if n else 0,
        "spent_total_usd": round(spent(), 4),
        "failed": sorted(r["id"] for r in results if not r["correct"]),
    }
    RESULTS.mkdir(parents=True, exist_ok=True)
    results.sort(key=lambda r: r["id"])
    (RESULTS / f"{tag}.json").write_text(json.dumps({"summary": summary, "results": results}, indent=1, ensure_ascii=False))
    print("SUMMARY " + json.dumps(summary, indent=1))


def parse_opts(token: str) -> dict:
    opts = {}
    for part in filter(None, token.split(",")):
        k, _, v = part.partition("=")
        opts[k.strip()] = v.strip()
    return opts


if __name__ == "__main__":
    asyncio.run(main(parse_opts(sys.argv[1] if len(sys.argv) > 1 else "")))
