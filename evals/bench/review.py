"""
Trust checks on graded results.

    python -m evals.bench.review misses rg-full [effort=low]     adjudicate every wrong answer
    python -m evals.bench.review regrade rg-full [n=300]         second, independent grader on a sample

Miss review: for each wrong answer, a reviewer model sees the question, the cards'
current Oracle text, the gold answer, the judge's answer, and the current
Comprehensive Rules text of every rule either one cites. It decides whether the
judge was wrong, the gold answer is outdated or wrong, the question is ambiguous,
or the grader was too strict. This separates the judge's real error rate from
noise in the test data. It is still a model's opinion, so a human spot-checks a
sample (see the report).

Second grader: re-grades a random sample with a different model (gpt-5.4-mini
instead of gpt-4.1-mini) and reports agreement and Cohen's kappa.
"""
from __future__ import annotations

import asyncio
import json
import random
import re
import sys

from evals.bench.common import RESULTS, Budget, client, read_jsonl, read_results, structured
from evals.bench.datasets import load_set
from evals.run import GRADE_SCHEMA, GRADER_SYSTEM, BotAnswer
from stack_sage.judge.cards import get_store
from stack_sage.judge.cr import get_cr

REVIEW_SYSTEM = """You are a Level 3 Magic: The Gathering judge auditing a rules benchmark. A judge bot's answer was graded wrong against a gold answer. Decide who is right under the CURRENT rules.

You get the current Oracle text of the cards, the current Comprehensive Rules text of every rule cited by either answer, the gold answer, the bot's answer, and the grader's reason. Work out the correct answer yourself first, step by step, from the card text and rules. Then classify:

- judge_wrong: the bot's answer is wrong (or misses a required conclusion) and the gold answer is right.
- grader_error: the bot's answer actually reaches the gold answer's conclusions; the grader misread it or was too strict about wording.
- gold_outdated: the gold answer was right under older rules or older Oracle text, but the current rules or card text change the outcome.
- gold_wrong: the gold answer is wrong under current rules for another reason.
- ambiguous: the question leaves out something that decides the outcome, and both answers are defensible readings.

bot_correct: true if the bot's answer is correct under current rules (true for grader_error, and for gold_outdated or gold_wrong when the bot got it right).
Be skeptical of the bot: most graded misses are real mistakes. Choose gold_outdated or gold_wrong only when you can name the specific rule or card text that makes the gold answer wrong today."""

REVIEW_SCHEMA = {
    "name": "review",
    "strict": True,
    "schema": {
        "type": "object",
        "additionalProperties": False,
        "properties": {
            "own_answer": {"type": "string", "description": "Your own short working and conclusion."},
            "verdict": {"type": "string", "enum": ["judge_wrong", "grader_error", "gold_outdated", "gold_wrong", "ambiguous"]},
            "bot_correct": {"type": "boolean"},
            "explanation": {"type": "string", "description": "One or two sentences a person can check."},
            "confidence": {"type": "string", "enum": ["high", "medium", "low"]},
        },
        "required": ["own_answer", "verdict", "bot_correct", "explanation", "confidence"],
    },
}

_NUM = re.compile(r"\b(\d{3}\.\d+[a-z]?)\b")


def _set_for(tag: str) -> str:
    meta = json.loads((RESULTS / f"{tag}.meta.json").read_text())
    return meta["set"]


def _rules_text(nums: list[str], limit: int = 14) -> str:
    cr = get_cr()
    out = []
    for n in list(dict.fromkeys(nums))[:limit]:
        n = cr.normalize(n)
        if cr.exists(n):
            out.append(cr.format(n))
    return "\n".join(out) or "(none)"


def _cards_text(names: list[str]) -> str:
    store = get_store()
    out = []
    for n in names[:6]:
        c = store.cached(n)
        out.append(c.to_prompt(max_rulings=0) if c else f"Card: {n} (text not available)")
    return "\n".join(out) or "(no cards)"


async def misses(tag: str, effort: str = "low", conc: int = 10) -> None:
    items = {i["id"]: i for i in load_set(_set_for(tag))}
    rows = [r for r in read_results(RESULTS / f"{tag}.jsonl") if not r["correct"] and not r.get("error")]
    out_path = RESULTS / f"review-{tag}.jsonl"
    done = {r["id"] for r in read_jsonl(out_path)}
    todo = [r for r in rows if r["id"] not in done]
    print(f"[review {tag}] {len(rows)} misses, {len(todo)} to review")
    meter = Budget(f"bench:review-{tag}")
    cl = client(flex=True)
    sem = asyncio.Semaphore(conc)
    fh = out_path.open("a")

    async def one(r: dict) -> None:
        async with sem:
            it = items[r["id"]]
            cited = list(r["answer"]["citations"]) + _NUM.findall(r["answer"]["ruling"] + " " + r["answer"]["explanation"])
            user = (
                f"CARDS (current Oracle text)\n{_cards_text(it.get('cards', []))}\n\n"
                f"RULES (current text)\n{_rules_text(list(it.get('refs', [])) + cited)}\n\n"
                f"QUESTION\n{it['question']}\n\nGOLD ANSWER\n{it['gold']}\n\n"
                f"REQUIRED CONCLUSIONS\n" + "\n".join("- " + k for k in it["key_points"] if not k.startswith("why:")) + "\n\n"
                f"BOT ANSWER\n{r['answer']['ruling']}\n{r['answer']['explanation']}\nCitations: {', '.join(r['answer']['citations'])}\n\n"
                f"GRADER'S REASON\n{r['reason']}"
            )
            try:
                v = await structured(cl, meter, model="gpt-5.4-mini", system=REVIEW_SYSTEM, user=user, schema=REVIEW_SCHEMA, effort=effort, flex=True, max_tokens=6000)
            except Exception as exc:
                if "cap" in str(exc):
                    raise
                print("review error", r["id"], repr(exc)[:120])
                return
            fh.write(json.dumps({"id": r["id"], **v}, ensure_ascii=False) + "\n")
            fh.flush()

    await asyncio.gather(*(one(r) for r in todo))
    fh.close()
    got = read_jsonl(out_path)
    from collections import Counter

    print(f"reviewed {len(got)}: {dict(Counter(g['verdict'] for g in got))}")


async def regrade(tag: str, n: int = 300, conc: int = 10) -> None:
    items = {i["id"]: i for i in load_set(_set_for(tag))}
    rows = [r for r in read_results(RESULTS / f"{tag}.jsonl") if not r.get("error")]
    random.Random(11).shuffle(rows)
    rows = rows[:n]
    out_path = RESULTS / f"regrade-{tag}.jsonl"
    done = {r["id"] for r in read_jsonl(out_path)}
    meter = Budget(f"bench:regrade-{tag}")
    cl = client(flex=True)
    sem = asyncio.Semaphore(conc)
    fh = out_path.open("a")

    async def one(r: dict) -> None:
        async with sem:
            it = items[r["id"]]
            ans = BotAnswer(ruling=r["answer"]["ruling"], explanation=r["answer"]["explanation"], citations=r["answer"]["citations"])
            user = json.dumps(
                {
                    "kind": it.get("kind", "ruling"),
                    "question": it["question"],
                    "gold_ruling": it["gold"],
                    "required_conclusions": [k for k in it["key_points"] if not k.startswith("why:")],
                    "background_reasoning": [k[4:].strip() for k in it["key_points"] if k.startswith("why:")],
                    "gold_refs": it.get("refs", []),
                    "bot_answer": ans.text(),
                },
                ensure_ascii=False,
            )
            try:
                g = await structured(cl, meter, model="gpt-5.4-mini", system=GRADER_SYSTEM, user=user, schema=GRADE_SCHEMA, effort="low", flex=True, max_tokens=3000)
            except Exception as exc:
                if "cap" in str(exc):
                    raise
                return
            fh.write(json.dumps({"id": r["id"], "first": r["correct"], "second": bool(g["correct"]), "reason": g["reason"]}, ensure_ascii=False) + "\n")
            fh.flush()

    await asyncio.gather(*(one(r) for r in rows if r["id"] not in done))
    fh.close()
    from evals.bench.stats import agreement

    got = read_jsonl(out_path)
    print(f"regraded {len(got)}:", agreement([g["first"] for g in got], [g["second"] for g in got]))


if __name__ == "__main__":
    cmd, tag = sys.argv[1], sys.argv[2]
    opts = dict(a.split("=", 1) for a in sys.argv[3:] if "=" in a)
    if cmd == "misses":
        asyncio.run(misses(tag, effort=opts.get("effort", "low")))
    elif cmd == "regrade":
        asyncio.run(regrade(tag, n=int(opts.get("n", 300))))
