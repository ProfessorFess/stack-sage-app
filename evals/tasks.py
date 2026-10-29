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


def dbstate() -> None:
    """Report migration head and row counts for the tables the bot depends on."""
    import asyncio

    from sqlalchemy import text

    from stack_sage.db.session import get_session_factory

    async def go():
        async with get_session_factory()() as s:
            for sql in [
                "select version_num from alembic_version",
                "select count(*) from cr_embeddings",
                "select count(*) from cards",
                "select count(*) from card_embeddings",
                "select count(*) from users",
            ]:
                try:
                    r = (await s.execute(text(sql))).fetchall()
                    print(sql, "->", r)
                except Exception as exc:  # table may not exist yet
                    print(sql, "-> ERROR", type(exc).__name__, str(exc).splitlines()[0][:150])
                    await s.rollback()

    asyncio.run(go())


def api_smoke() -> None:
    """Exercise the judge API in-process: ask, follow up, reload the conversation, fetch a rule."""
    import asyncio
    import logging
    import time

    import httpx
    from sqlalchemy import select

    logging.getLogger("sqlalchemy.engine").setLevel(logging.WARNING)
    from stack_sage.api.app import app
    from stack_sage.core.security import create_access_token
    from stack_sage.db.models import User
    from stack_sage.db.session import get_session_factory

    def events(text: str) -> list[tuple[str, dict]]:
        out = []
        for frame in text.split("\n\n"):
            ev, data = None, None
            for line in frame.splitlines():
                if line.startswith("event: "):
                    ev = line[7:]
                elif line.startswith("data: "):
                    data = json.loads(line[6:])
            if ev:
                out.append((ev, data))
        return out

    async def go():
        async with get_session_factory()() as s:
            user = (await s.execute(select(User).limit(1))).scalar_one()
        headers = {"Authorization": f"Bearer {create_access_token(str(user.id))}"}
        async with app.router.lifespan_context(app):
            transport = httpx.ASGITransport(app=app)
            async with httpx.AsyncClient(transport=transport, base_url="http://test", timeout=120) as c:
                t0 = time.monotonic()
                r = await c.post("/judge/ask", json={"message": "Does Lightning Bolt kill a 3/3 that blocked my 2/2 this turn?"}, headers=headers)
                evs = events(r.text)
                print("status", r.status_code, "events", [e for e, _ in evs], f"{time.monotonic() - t0:.1f}s")
                ruling = dict(evs)["ruling"]
                print("RULING:", ruling["ruling"])
                print("CITES:", [x["rule"] for x in ruling["citations"]], "CARDS:", [x["name"] for x in ruling["cards"]])
                cid = dict(evs)["done"]["conversation_id"]
                r = await c.post("/judge/ask", json={"message": "What if the 3/3 had already been dealt 1 damage in combat?", "conversation_id": cid}, headers=headers)
                evs = events(r.text)
                print("FOLLOW-UP:", dict(evs).get("ruling", {}).get("ruling"), dict(evs).get("error"))
                r = await c.get(f"/judge/conversations/{cid}", headers=headers)
                convo = r.json()
                print("RELOAD:", r.status_code, convo["title"], [m["role"] for m in convo["messages"]])
                r = await c.get("/judge/conversations", headers=headers)
                print("LIST:", r.status_code, len(r.json()))
                r = await c.get("/judge/rules/702.19b")
                print("RULE:", r.status_code, r.json()["text"][:80])
                r = await c.get("/judge/rules/999.9")
                print("BAD RULE:", r.status_code)

    asyncio.run(go())


def scryfall_index() -> None:
    """Show Scryfall's bulk-data index response with and without the required headers."""
    import httpx

    from stack_sage.services.scryfall_seed import SCRYFALL_HEADERS

    url = "https://api.scryfall.com/bulk-data/oracle-cards"
    bare = httpx.get(url, timeout=20)
    print("without headers:", bare.status_code, bare.text[:300])
    ok = httpx.get(url, headers=SCRYFALL_HEADERS, timeout=20)
    data = ok.json()
    print("with headers:", ok.status_code)
    print(json.dumps(data, indent=1))


def fetch_cards(listfile: str = "evals/data/hard_cards.txt") -> None:
    """Fetch Oracle text + rulings for every card named in a list file into evals/data/cards.json."""
    from stack_sage.judge.cards import CardStore

    names = [l.strip() for l in (ROOT / listfile).read_text().splitlines() if l.strip()]
    store = CardStore(CARDS)
    got = asyncio.run(store.get_many(names))
    store.save()
    missing = [n for n, c in got.items() if c is None]
    print(f"{len(names) - len(missing)}/{len(names)} cards fetched; missing: {missing or 'none'}")


def feedback_export(out: str = "evals/data/feedback_drafts.jsonl") -> None:
    """Turn reported rulings into draft test questions (gold answers must be written and checked by hand)."""
    import asyncio
    import logging

    from sqlalchemy import select

    logging.getLogger("sqlalchemy.engine").setLevel(logging.WARNING)
    from stack_sage.db.models import JudgeFeedback
    from stack_sage.db.session import get_session_factory

    async def go():
        async with get_session_factory()() as s:
            return (await s.execute(select(JudgeFeedback).where(JudgeFeedback.status == "new").order_by(JudgeFeedback.created_at))).scalars().all()

    rows = asyncio.run(go())
    path = ROOT / out
    with path.open("w") as f:
        for r in rows:
            draft = {
                "source": f"feedback:{r.id}",
                "reported_at": r.created_at.isoformat(),
                "question": r.question,
                "bot_ruling": (r.ruling or {}).get("ruling") or (r.ruling or {}).get("clarifying_question", ""),
                "player_note": r.note,
                "category": "feedback",
                "kind": "ruling",
                "gold": "",
                "key_points": [],
                "refs": [],
                "cards": [c.get("name") for c in (r.ruling or {}).get("cards", [])],
            }
            f.write(json.dumps(draft, ensure_ascii=False) + "\n")
    print(f"{len(rows)} reported rulings written to {out}. Write and verify a gold answer for each before adding it to a test set.")


def credits() -> None:
    """Check whether the OpenAI account can make paid calls (one embedding of one word, ~$0.0000002)."""
    from openai import OpenAI

    from stack_sage.config import get_settings

    try:
        r = OpenAI(api_key=get_settings().OPENAI_API_KEY).embeddings.create(model="text-embedding-3-small", input="ok")
        print("OPENAI_OK tokens", r.usage.total_tokens)
    except Exception as exc:
        print("OPENAI_FAIL", str(exc)[:300])


if __name__ == "__main__":
    # The runner passes a single token, so arguments ride along as "task:arg1:arg2".
    token = sys.argv[1] if len(sys.argv) > 1 else "ping"
    name, *args = token.split(":")
    globals()[name](*args)
