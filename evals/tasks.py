"""
One-off tasks the overnight runner executes on the Mac: `python -m evals.tasks <name> [arg]`.

These exist because the Mac has the network access (OpenAI, Scryfall) and the
GitHub credentials; Claude writes the task, the runner executes it, and the
output lands in .overnight/out for review.
"""
import asyncio
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
QUESTIONS = ROOT / "evals" / "data" / "questions.jsonl"
CARDS = ROOT / "evals" / "data" / "cards.json"


def ping() -> None:
    from openai import OpenAI

    from stack_sage.config import get_settings

    client = OpenAI(api_key=get_settings().OPENAI_API_KEY)
    names = sorted(m.id for m in client.models.list().data)
    print("openai ok;", len(names), "models")


def _questions() -> list[dict]:
    return [json.loads(line) for line in QUESTIONS.read_text().splitlines() if line.strip()]


def verify_dataset() -> None:
    """Check every gold CR ref exists and fetch Oracle text + rulings for every card."""
    from stack_sage.judge.cards import CardStore
    from stack_sage.judge.cr import ComprehensiveRules

    cr = ComprehensiveRules(ROOT / "data" / "comprehensive_rules.txt")
    print(f"CR effective {cr.effective_date}: {len(cr.rules)} rules, {len(cr.glossary)} glossary terms, "
          f"{len(cr.keyword_titles())} keyword/action titles")
    items = _questions()
    missing = [(i["id"], r) for i in items for r in i["refs"] if not cr.exists(r)]
    print("missing refs:", missing or "none")

    store = CardStore(CARDS)
    names = sorted({c for i in items for c in i["cards"]})
    got = asyncio.run(store.get_many(names))
    store.save()
    for n in names:
        c = got[n]
        if c is None:
            print(f"!! NOT FOUND: {n}")
            continue
        print("----")
        print(c.to_prompt(max_rulings=0))
        print(f"  ({len(c.rulings)} rulings)")


def publish(arg: str = "") -> None:
    """Commit the given comma-separated paths (force-adding ignored files) and push the branch."""
    paths = [p for p in arg.split(",") if p]
    if not paths:
        print("no paths")
        return
    subprocess.run(["git", "add", "-f", *paths], cwd=ROOT, check=True)
    msg = f"Add {', '.join(paths)} from the Mac\n\nCo-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
    r = subprocess.run(["git", "commit", "-m", msg], cwd=ROOT, capture_output=True, text=True)
    print(r.stdout[-800:], r.stderr[-800:])
    r = subprocess.run(["git", "push", "origin", "HEAD"], cwd=ROOT, capture_output=True, text=True)
    print(r.stdout[-800:], r.stderr[-800:])


if __name__ == "__main__":
    # The runner passes a single token, so arguments ride along as "task:arg1:arg2".
    token = sys.argv[1] if len(sys.argv) > 1 else "ping"
    name, *args = token.split(":")
    globals()[name](*args)
