"""
Stack Exchange question set: the free, legally reusable dev set (Phase 1).

Board & Card Games Stack Exchange (boardgames.stackexchange.com) content is
CC BY-SA 4.0, so unlike RulesGuru we may tune on it, as long as every item
keeps its link and author (attribution). The raw download and the built items
still live in evals/data/external/ (not committed) so the repo's own license
is not affected by share-alike.

Build (free: the Stack Exchange API needs no key for a few hundred calls a day):

    python -m evals.bench.stackexchange fetch     # questions + accepted answers
    python -m evals.bench.stackexchange build     # filter, dedupe vs RulesGuru, split

Each item is the asker's question (title + body as plain text) and the accepted
answer as gold. No model call is made: the grader compares the judge's answer
with the accepted answer directly. An optional `tighten` step that rewrites
long posts into one crisp question is left as a paid step and is not run.
"""
from __future__ import annotations

import gzip
import hashlib
import html
import json
import re
import sys
import time
from pathlib import Path

import httpx

from evals.bench.common import EXTERNAL, RG_ITEMS, read_jsonl

API = "https://api.stackexchange.com/2.3"
SITE = "boardgames"
TAG = "magic-the-gathering"
FROM_DATE = 1577836800  # 2020-01-01: older answers are more often out of date
MIN_Q_SCORE = 2
MIN_A_SCORE = 2

SE_RAW = EXTERNAL / "stackexchange_raw.jsonl.gz"
SE_ITEMS = EXTERNAL / "stackexchange_items.jsonl"

# Questions with these tags are about deckbuilding, collecting or strategy, not rules.
OFF_TOPIC_TAGS = {
    "mtg-deck-building", "mtg-strategy", "collecting", "card-identification", "mtg-arena",
    "mtg-online", "magic-the-gathering-arena", "mtg-history", "mtg-lore", "mtg-sets", "mtg-card-value",
}
# ...and titles like these are almost never answerable from the rules.
OFF_TOPIC_TITLE = re.compile(
    r"\b(worth|price|value|lore|flavou?r|artist|art\b|print(ing|ed)|misprint|history|why (is|was|did|does) .* (banned|printed|designed)|"
    r"best (deck|card|way)|recommend|sleeve|storage|offensive|which set|reprint)\b",
    re.I,
)
CARD_REF = re.compile(r"\[mtg:([^\]]+)\]")
# rendered bodies link card names to Gatherer (mtg-autocard) or Scryfall
CARD_LINK = re.compile(r'<a [^>]*href="https?://(?:gatherer\.wizards\.com|scryfall\.com/card)[^"]*"[^>]*>([^<]+)</a>')


# ---------- download ----------

def _get(path: str, params: dict, client: httpx.Client) -> dict:
    params = {"site": SITE, **params}
    for attempt in range(5):
        r = client.get(f"{API}/{path}", params=params, timeout=60)
        if r.status_code == 200:
            data = r.json()
            if data.get("backoff"):
                time.sleep(int(data["backoff"]) + 1)
            return data
        time.sleep(2 ** attempt)
    r.raise_for_status()
    return {}


def fetch(max_pages: int = 60) -> int:
    """Download accepted-answer MTG questions since 2020 with their accepted answers."""
    rows: list[dict] = []
    with httpx.Client(headers={"Accept-Encoding": "gzip"}) as client:
        page = 1
        while page <= max_pages:
            data = _get("search/advanced", {
                "tagged": TAG, "accepted": "True", "fromdate": FROM_DATE, "min": MIN_Q_SCORE,
                "sort": "creation", "order": "desc", "pagesize": 100, "page": page, "filter": "withbody",
            }, client)
            rows += data.get("items", [])
            print(f"page {page}: {len(rows)} questions, quota left {data.get('quota_remaining')}", file=sys.stderr)
            if not data.get("has_more"):
                break
            page += 1
            time.sleep(0.2)
        ids = [q["accepted_answer_id"] for q in rows if q.get("accepted_answer_id")]
        answers: dict[int, dict] = {}
        for i in range(0, len(ids), 100):
            chunk = ";".join(map(str, ids[i : i + 100]))
            data = _get(f"answers/{chunk}", {"pagesize": 100, "filter": "withbody"}, client)
            for a in data.get("items", []):
                answers[a["answer_id"]] = a
            time.sleep(0.2)
    with gzip.open(SE_RAW, "wt") as fh:
        for q in rows:
            a = answers.get(q.get("accepted_answer_id"))
            if a:
                fh.write(json.dumps({"question": q, "answer": a}) + "\n")
    return len(answers)


# ---------- build ----------

def to_text(body: str) -> str:
    """Stack Exchange HTML to plain text that keeps card names and quotes readable."""
    s = CARD_REF.sub(r"\1", body)
    s = re.sub(r"<a [^>]*>(.*?)</a>", r"\1", s, flags=re.S)
    s = re.sub(r"<img[^>]*>", "[image]", s)
    s = re.sub(r"<(br|/p|/li|/blockquote|/h\d)\s*/?>", "\n", s)
    s = re.sub(r"<li>", "- ", s)
    s = re.sub(r"<[^>]+>", "", s)
    s = html.unescape(s)
    return re.sub(r"\n{3,}", "\n\n", s).strip()


def card_refs(body: str) -> list[str]:
    found = CARD_REF.findall(body) + CARD_LINK.findall(body)
    return sorted({html.unescape(m).strip() for m in found})


def _words(text: str) -> set[str]:
    return {w for w in re.findall(r"[a-z][a-z']+", text.lower()) if len(w) > 3}


def near_duplicate(item: dict, rg: list[dict], threshold: float = 0.5) -> str | None:
    """Return the RulesGuru id this item copies, if any: same cards and a lot of shared wording."""
    cards = {c.lower() for c in item.get("cards", [])}
    words = _words(item["question"])
    for r in rg:
        rq = r["question"].lower()
        if cards and not all(c in rq for c in cards):
            continue
        rw = _words(r["question"])
        if words and rw and len(words & rw) / len(words | rw) >= threshold:
            return r["id"]
    return None


def split_of(item_id: str) -> str:
    """Stable 70/30 dev/test split by id, so tuning never sees the test questions."""
    return "dev" if int(hashlib.sha1(item_id.encode()).hexdigest(), 16) % 10 < 7 else "test"


def keep(q: dict, a: dict) -> str | None:
    """Why a question is dropped, or None to keep it."""
    if set(q.get("tags", [])) & OFF_TOPIC_TAGS:
        return "off-topic tag"
    if OFF_TOPIC_TITLE.search(html.unescape(q["title"])):
        return "off-topic title"
    if a.get("score", 0) < MIN_A_SCORE:
        return "low answer score"
    if "<img" in q["body"]:
        return "needs an image"
    if len(to_text(q["body"])) > 2500 or len(to_text(a["body"])) > 4000:
        return "too long"
    return None


def build_items() -> list[dict]:
    rg = read_jsonl(RG_ITEMS) if RG_ITEMS.exists() else []
    out, dropped = [], {}
    with gzip.open(SE_RAW, "rt") as fh:
        for line in fh:
            d = json.loads(line)
            q, a = d["question"], d["answer"]
            why = keep(q, a)
            if why:
                dropped[why] = dropped.get(why, 0) + 1
                continue
            item = {
                "id": f"se-{q['question_id']}",
                "source": "stackexchange",
                "url": q["link"],
                "license": q.get("content_license", "CC BY-SA 4.0"),
                "attribution": {
                    "question_by": q.get("owner", {}).get("display_name"),
                    "answer_by": a.get("owner", {}).get("display_name"),
                    "answer_url": f"https://boardgames.stackexchange.com/a/{a['answer_id']}",
                },
                "created": time.strftime("%Y-%m-%d", time.gmtime(q["creation_date"])),
                "question": f"{html.unescape(q['title'])}\n\n{to_text(q['body'])}",
                "gold": to_text(a["body"]),
                "cards": card_refs(q["body"]),
                "tags": q.get("tags", []),
                "level": "se",
                "category": "stackexchange",
                "refs": re.findall(r"\b(\d{3}\.\d+[a-z]?)\b", a["body"]),
                "q_score": q.get("score", 0),
                "a_score": a.get("score", 0),
            }
            dup = near_duplicate(item, rg)
            if dup:
                dropped["near-duplicate of RulesGuru"] = dropped.get("near-duplicate of RulesGuru", 0) + 1
                continue
            item["split"] = split_of(item["id"])
            out.append(item)
    with SE_ITEMS.open("w") as fh:
        for r in out:
            fh.write(json.dumps(r) + "\n")
    print(f"kept {len(out)} ({sum(r['split'] == 'dev' for r in out)} dev / {sum(r['split'] == 'test' for r in out)} test); dropped {dropped}", file=sys.stderr)
    return out


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "build"
    if cmd == "fetch":
        print(fetch(), "answers downloaded")
    elif cmd == "build":
        build_items()
    else:
        raise SystemExit("usage: python -m evals.bench.stackexchange [fetch|build]")
