"""
Keep the Comprehensive Rules current.

    make update-rules                         # find, download, validate, diff, replace, re-embed
    make update-rules URL=<txt url>           # same, from a specific file
    make update-rules-check                   # report whether a newer version exists; change nothing
    python -m stack_sage.services.rules_update --no-embed   # file steps only (used by CI)

Steps:
  1. find     the newest TXT link on magic.wizards.com/en/rules
  2. download and decode it (UTF-8 with or without BOM, or cp1252)
  3. validate it parses like a real CR before touching anything
  4. diff    added / removed / renumbered / changed rules, and which test questions cite them
  5. replace data/comprehensive_rules.txt and record data/rules_version.json
  6. embed   only new or changed rules and glossary entries; delete ones that no longer exist
  7. check   every rule cited by the eval set still exists

Steps 1-5 need only network access, so CI can run them; step 6 needs the database
and an OpenAI key and is skipped (with a note) when either is missing. Running it
again when nothing changed does nothing.
"""
from __future__ import annotations

import argparse
import asyncio
import json
import os
import re
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import unquote

import httpx

from stack_sage.judge.cr import ComprehensiveRules, decode_rules

ROOT = Path(__file__).resolve().parents[2]
RULES_PAGE = "https://magic.wizards.com/en/rules"
HEADERS = {"User-Agent": "StackSage/0.2 (MTG rules judge; class project)"}
CR_FILE = ROOT / "data" / "comprehensive_rules.txt"
VERSION_FILE = ROOT / "data" / "rules_version.json"
CHANGES_DIR = ROOT / "data" / "rules_changes"
QUESTIONS = ROOT / "evals" / "data" / "questions.jsonl"

# Rules that every CR release has had for years; a file missing any of them is not a CR.
ANCHORS = ["100.1", "117.3a", "302.6", "400.7", "509.1a", "510.1c", "608.2b", "613.4b", "700.4", "702.19b", "704.5j"]
MIN_RULES, MIN_GLOSSARY = 2500, 400
MAX_SHRINK = 0.10  # a new release losing more than 10% of rules is a parsing problem, not an update

_LINK = re.compile(r"https://media\.wizards\.com/(\d{4})/downloads/MagicComp(?:%20|\s)?Rules(?:%20|\s)*(\d{8})\.txt", re.I)
EMBED_MODEL = "text-embedding-3-small"
EMBED_PRICE_PER_M = 0.02
META_KEY = "cr_embedded"


# ── 1-2. find and download ───────────────────────────────────────────────────
def find_latest_url(html: str) -> str | None:
    """Pick the TXT link with the latest yyyymmdd stamp from the rules page HTML."""
    links = {}
    for m in _LINK.finditer(html.replace("&amp;", "&")):
        links[m.group(2)] = m.group(0).replace(" ", "%20")
    if not links:
        return None
    return links[max(links)]


def fetch_text(url: str, client: httpx.Client) -> str:
    r = client.get(url, headers=HEADERS, timeout=60, follow_redirects=True)
    r.raise_for_status()
    return decode_rules(r.content)


# ── 3. validate ──────────────────────────────────────────────────────────────
def validate(new: ComprehensiveRules, old: ComprehensiveRules | None) -> list[str]:
    problems = []
    if not new.effective_iso:
        problems.append("couldn't find an 'effective as of <date>' line")
    if len(new.rules) < MIN_RULES:
        problems.append(f"only {len(new.rules)} rules parsed (expected at least {MIN_RULES})")
    if len(new.glossary) < MIN_GLOSSARY:
        problems.append(f"only {len(new.glossary)} glossary entries parsed (expected at least {MIN_GLOSSARY})")
    missing = [a for a in ANCHORS if a not in new.rules]
    if missing:
        problems.append(f"core rules missing: {', '.join(missing)}")
    if old is not None and len(new.rules) < len(old.rules) * (1 - MAX_SHRINK):
        problems.append(f"rule count dropped from {len(old.rules)} to {len(new.rules)}")
    return problems


# ── 4. diff ──────────────────────────────────────────────────────────────────
@dataclass
class Diff:
    added: list[str] = field(default_factory=list)
    removed: list[str] = field(default_factory=list)
    changed: list[str] = field(default_factory=list)
    renumbered: list[tuple[str, str]] = field(default_factory=list)
    glossary_added: list[str] = field(default_factory=list)
    glossary_removed: list[str] = field(default_factory=list)
    glossary_changed: list[str] = field(default_factory=list)

    @property
    def empty(self) -> bool:
        return not any(vars(self).values())


def _norm(s: str) -> str:
    return " ".join(s.split())


def diff(old: ComprehensiveRules, new: ComprehensiveRules) -> Diff:
    d = Diff()
    o, n = set(old.rules), set(new.rules)
    added, removed = sorted(n - o, key=_key), sorted(o - n, key=_key)
    d.changed = sorted((r for r in o & n if _norm(old.rules[r].full) != _norm(new.rules[r].full)), key=_key)
    # A removed rule whose exact text reappears under a new number was renumbered.
    by_text = {_norm(new.rules[r].full): r for r in added}
    for r in removed:
        hit = by_text.get(_norm(old.rules[r].full))
        if hit:
            d.renumbered.append((r, hit))
    moved_from = {a for a, _ in d.renumbered}
    moved_to = {b for _, b in d.renumbered}
    d.added = [r for r in added if r not in moved_to]
    d.removed = [r for r in removed if r not in moved_from]
    og, ng = set(old.glossary), set(new.glossary)
    d.glossary_added, d.glossary_removed = sorted(ng - og), sorted(og - ng)
    d.glossary_changed = sorted(t for t in og & ng if _norm(old.glossary[t]) != _norm(new.glossary[t]))
    return d


def _key(r: str) -> tuple:
    m = re.match(r"(\d{3})\.(\d+)([a-z]?)", r)
    return (int(m.group(1)), int(m.group(2)), m.group(3)) if m else (999, 0, "")


def affected_questions(d: Diff) -> list[tuple[str, list[str]]]:
    """Eval questions whose gold rules were changed, removed or renumbered."""
    if not QUESTIONS.exists():
        return []
    touched = set(d.changed) | set(d.removed) | {a for a, _ in d.renumbered}
    out = []
    for line in QUESTIONS.read_text().splitlines():
        if not line.strip():
            continue
        q = json.loads(line)
        hits = []
        for r in q.get("refs", []):
            via = sorted((x for x in touched if _covers(r, x)), key=_key)
            if via:
                hits.append(r if via == [r] else f"{r} (via {', '.join(via[:4])})")
        if hits:
            out.append((q["id"], hits))
    return out


def _covers(ref: str, rule: str) -> bool:
    """Does a cited ref cover a rule? '702.19' covers '702.19b'; '704' covers '704.5j'; '702.1' doesn't cover '702.19b'."""
    if rule == ref:
        return True
    if not rule.startswith(ref):
        return False
    nxt = rule[len(ref)]
    return nxt == "." or (nxt.isalpha() and "." in ref)


def changes_report(old: ComprehensiveRules | None, new: ComprehensiveRules, d: Diff | None, url: str) -> str:
    lines = [f"# Comprehensive Rules update: {new.effective_date}", ""]
    if old is not None:
        lines.append(f"Replaces the version effective {old.effective_date}. Source: {url}")
    else:
        lines.append(f"Source: {url}")
    lines.append(f"\n{len(new.rules)} rules and {len(new.glossary)} glossary entries.\n")
    if d is None:
        return "\n".join(lines)

    def block(title: str, items: list[str], fmt=lambda r: f"- {r}") -> None:
        if items:
            lines.append(f"## {title} ({len(items)})")
            lines.extend(fmt(i) for i in items[:200])
            if len(items) > 200:
                lines.append(f"- …and {len(items) - 200} more")
            lines.append("")

    block("New rules", d.added, lambda r: f"- **{r}** {new.rules[r].text[:160]}")
    block("Changed rules", d.changed, lambda r: f"- **{r}** {new.rules[r].text[:160]}")
    block("Renumbered rules", [f"{a} → {b}" for a, b in d.renumbered])
    block("Removed rules", d.removed, lambda r: f"- **{r}** (was: {old.rules[r].text[:120]})")
    block("New glossary entries", d.glossary_added)
    block("Changed glossary entries", d.glossary_changed)
    block("Removed glossary entries", d.glossary_removed)
    aff = affected_questions(d)
    if aff:
        lines.append(f"## Test questions to recheck ({len(aff)})")
        lines.append("Their gold answers cite rules that changed; confirm each answer still holds.")
        lines.extend(f"- {qid}: {', '.join(refs)}" for qid, refs in aff)
        lines.append("")
    return "\n".join(lines)


# ── 5. replace ───────────────────────────────────────────────────────────────
def write_version(cr: ComprehensiveRules, url: str) -> None:
    VERSION_FILE.write_text(
        json.dumps(
            {
                "effective_date": cr.effective_iso,
                "effective_date_text": cr.effective_date,
                "source_url": url,
                "sha256": cr.sha256,
                "rules": len(cr.rules),
                "glossary_entries": len(cr.glossary),
                "downloaded_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            },
            indent=1,
        )
        + "\n"
    )


def version_tag(cr: ComprehensiveRules) -> str:
    return f"{cr.effective_iso}:{cr.sha256[:16]}"


# ── 6. embeddings ────────────────────────────────────────────────────────────
async def embedded_version() -> str | None:
    from stack_sage.db.models import AppMeta
    from stack_sage.db.session import get_session_factory

    async with get_session_factory()() as s:
        row = await s.get(AppMeta, META_KEY)
        return row.value if row else None


async def sync_embeddings(cr: ComprehensiveRules, log=print) -> dict:
    """Make cr_embeddings match `cr`: embed new/changed entries, delete stale ones. Idempotent."""
    from openai import AsyncOpenAI
    from sqlalchemy import delete, select
    from sqlalchemy.dialects.postgresql import insert as pg_insert

    from stack_sage.config import get_settings
    from stack_sage.db.models import AppMeta, CRPassage
    from stack_sage.db.session import get_session_factory
    from stack_sage.judge import budget

    settings = get_settings()
    factory = get_session_factory()
    wanted = {doc_id: text[:6000] for doc_id, text in cr.all_rule_texts()}

    async with factory() as s:
        existing = {r: t for r, t in (await s.execute(select(CRPassage.rule_number, CRPassage.rule_text))).all()}
    to_embed = [k for k, v in wanted.items() if existing.get(k) != v]
    stale = [k for k in existing if k not in wanted]
    chars = sum(len(wanted[k]) for k in to_embed)
    est = chars / 4 / 1_000_000 * EMBED_PRICE_PER_M
    log(f"embeddings: {len(to_embed)} to embed, {len(stale)} stale to delete, {len(wanted) - len(to_embed)} unchanged (~${est:.4f})")

    if to_embed:
        if not settings.OPENAI_API_KEY:
            raise RuntimeError("OPENAI_API_KEY is not set, so changed rules can't be embedded")
        budget.require(est, "Re-embedding the rules")
        client = AsyncOpenAI(api_key=settings.OPENAI_API_KEY)
        tokens = 0
        for i in range(0, len(to_embed), 100):
            batch = to_embed[i : i + 100]
            resp = await client.embeddings.create(model=EMBED_MODEL, input=[wanted[k] for k in batch])
            tokens += resp.usage.total_tokens if resp.usage else 0
            rows = [{"rule_number": k, "rule_text": wanted[k], "embedding": e.embedding} for k, e in zip(batch, resp.data)]
            async with factory() as s:
                stmt = pg_insert(CRPassage).values(rows)
                stmt = stmt.on_conflict_do_update(
                    constraint="uq_cr_rule_number",
                    set_={"rule_text": stmt.excluded.rule_text, "embedding": stmt.excluded.embedding},
                )
                await s.execute(stmt)
                await s.commit()
            log(f"  embedded {min(i + 100, len(to_embed))}/{len(to_embed)}")
        cost = tokens / 1_000_000 * EMBED_PRICE_PER_M
        budget.add(cost, "rules re-embed")
        log(f"embeddings: done ({tokens} tokens, ${cost:.4f})")

    async with factory() as s:
        if stale:
            await s.execute(delete(CRPassage).where(CRPassage.rule_number.in_(stale)))
        meta = await s.get(AppMeta, META_KEY)
        if meta is None:
            s.add(AppMeta(key=META_KEY, value=version_tag(cr)))
        else:
            meta.value = version_tag(cr)
        await s.commit()
    return {"embedded": len(to_embed), "deleted": len(stale)}


# ── 7. check the eval set ────────────────────────────────────────────────────
def missing_eval_refs(cr: ComprehensiveRules) -> list[tuple[str, str]]:
    if not QUESTIONS.exists():
        return []
    out = []
    for line in QUESTIONS.read_text().splitlines():
        if line.strip():
            q = json.loads(line)
            out += [(q["id"], r) for r in q.get("refs", []) if not cr.exists(r)]
    return out


# ── main ─────────────────────────────────────────────────────────────────────
def _rel(p: Path) -> str:
    try:
        return str(p.relative_to(ROOT))
    except ValueError:
        return str(p)


def _set_output(**kv) -> None:
    """Expose results to GitHub Actions."""
    path = os.environ.get("GITHUB_OUTPUT")
    if path:
        with open(path, "a") as f:
            for k, v in kv.items():
                f.write(f"{k}={v}\n")


def run(url: str | None, check_only: bool, embed: bool, force: bool) -> int:
    old = ComprehensiveRules(CR_FILE) if CR_FILE.exists() else None

    with httpx.Client() as client:
        if url is None:
            page = client.get(RULES_PAGE, headers=HEADERS, timeout=30, follow_redirects=True)
            page.raise_for_status()
            url = find_latest_url(page.text)
            if url is None:
                print(
                    f"Couldn't find a rules TXT link on {RULES_PAGE}. The page layout may have changed.\n"
                    "Copy the TXT link from that page and run: make update-rules URL=<link>"
                )
                return 2
        print(f"latest rules file: {unquote(url)}")
        text = fetch_text(url, client)

    new = ComprehensiveRules(text=text)
    problems = validate(new, old)
    if problems:
        print("The downloaded file doesn't look like a valid Comprehensive Rules release, so nothing was changed:")
        for p in problems:
            print(f"  - {p}")
        return 3

    is_newer = old is None or new.effective_iso > old.effective_iso or (force and new.sha256 != old.sha256)
    same = old is not None and new.sha256 == old.sha256
    print(f"current: {old.effective_date if old else 'none'} | available: {new.effective_date}")
    _set_output(updated="false", effective_date=new.effective_iso)

    if check_only:
        print("A newer version is available." if is_newer and not same else "The rules are up to date.")
        return 0

    if is_newer and not same:
        d = diff(old, new) if old else None
        report = changes_report(old, new, d, unquote(url))
        CHANGES_DIR.mkdir(parents=True, exist_ok=True)
        report_path = CHANGES_DIR / f"{new.effective_iso}.md"
        report_path.write_text(report)
        tmp = CR_FILE.with_suffix(".tmp")
        tmp.write_text(text, encoding="utf-8")
        tmp.replace(CR_FILE)
        write_version(new, unquote(url))
        if d:
            print(
                f"updated to {new.effective_date}: {len(d.added)} new, {len(d.changed)} changed, "
                f"{len(d.renumbered)} renumbered, {len(d.removed)} removed rules"
            )
        shown = _rel(report_path)
        print(f"change report: {shown}")
        _set_output(updated="true", report=shown)
        current = new
    else:
        print("The rules file is already the latest version.")
        current = old
        if not VERSION_FILE.exists():
            write_version(current, unquote(url))

    missing = missing_eval_refs(current)
    if missing:
        print(f"!! {len(missing)} rule(s) cited by the test set no longer exist: {missing[:10]}")

    if embed:
        try:
            result = asyncio.run(sync_embeddings(current))
            print(f"search index is current ({result['embedded']} embedded, {result['deleted']} removed)")
        except Exception as exc:
            msg = str(exc)
            print(f"Search embeddings were not updated: {msg[:300]}")
            if "insufficient_quota" in msg or "credit" in msg.lower():
                hint = "Your OpenAI account is out of credits. Add credits, then run `make update-rules` again."
            elif "OPENAI_API_KEY" in msg:
                hint = "Set OPENAI_API_KEY in .env, then run `make update-rules` again."
            elif "connect" in msg.lower() or "refused" in msg.lower():
                hint = "Couldn't reach the database. Start it (docker compose up -d postgres) and run `make update-rules` again."
            else:
                hint = "Fix the error above and run `make update-rules` again."
            print("The rules file is updated and keyword search already uses it. " + hint)
            return 4
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Update the Comprehensive Rules used by the judge.")
    ap.add_argument("--url", help="TXT file to use instead of the newest one on the rules page")
    ap.add_argument("--check", action="store_true", help="only report whether a newer version exists")
    ap.add_argument("--no-embed", action="store_true", help="skip the database/embedding step (CI)")
    ap.add_argument("--force", action="store_true", help="replace even if the effective date isn't newer")
    a = ap.parse_args(argv)
    return run(a.url or None, a.check, not a.no_embed, a.force)


if __name__ == "__main__":
    sys.exit(main())
