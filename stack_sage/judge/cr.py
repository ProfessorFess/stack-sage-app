"""
Comprehensive Rules index for the judge.

Loads the official CR text file once and keeps it in memory (~1 MB). Provides:
  - exact rule lookup by number ("702.19b", "613.4", "704.5")
  - parent / child expansion (a rule header pulls in its lettered subrules)
  - cross-reference extraction ("See rule 613") for one-hop expansion
  - glossary lookup
  - BM25 keyword search over rules and glossary entries
  - keyword-ability lookup ("trample" -> 702.19 and its subrules)

Everything here is local and deterministic; embedding search lives in
stack_sage.judge.retrieval so this module stays dependency-free and testable.
"""
from __future__ import annotations

import hashlib
import math
import re
from collections import Counter
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path

# "100.1." / "100.1a" / "702.19b" at line start. Section headers like "702. Keyword Abilities"
# use a 3-digit number followed by a period and a space.
_RULE_LINE = re.compile(r"^(\d{3}\.\d+[a-z]?)\.?\s+(.*)$")
_SECTION_LINE = re.compile(r"^(\d{3})\.\s+(\S.*)$")
_CHAPTER_LINE = re.compile(r"^[1-9]\.\s+[A-Z][A-Za-z ,-]+$")
_XREF = re.compile(r"\brules? (\d{3}(?:\.\d+[a-z]?)?)(?:[–-](\d{3}(?:\.\d+[a-z]?)?))?")
_RULE_TOKEN = re.compile(r"\b(\d{3}\.\d+[a-z]?)\b")
_WORD = re.compile(r"[a-z0-9]+(?:['’][a-z]+)?")

_STOP = set(
    """a an and are as at be by can for from has have if in into is it its of on or that the
    their them then there these this those to was were which while who will with without you your
    they each any all one """.split()
)


def _iso_date(human: str) -> str:
    """'September 25, 2026' -> '2026-09-25' ('' if unparseable)."""
    from datetime import datetime

    try:
        return datetime.strptime(human, "%B %d, %Y").date().isoformat()
    except ValueError:
        return ""


def _tokens(text: str) -> list[str]:
    out = []
    for w in _WORD.findall(text.lower().replace("’", "'")):
        w = w.replace("'s", "")
        if w in _STOP or len(w) < 2:
            continue
        # crude plural/verb stemming keeps BM25 robust ("blockers" ~ "blocker", "attacks" ~ "attack")
        for suf in ("ing", "es", "s", "ed"):
            if len(w) > 4 and w.endswith(suf):
                w = w[: -len(suf)]
                break
        out.append(w)
        if w.startswith("un") and len(w) > 5:
            out.append(w[2:])  # "untapped" also matches "tapped", "unblocked" matches "blocked"
    return out


@dataclass
class Rule:
    number: str
    text: str
    examples: list[str] = field(default_factory=list)

    @property
    def full(self) -> str:
        if not self.examples:
            return self.text
        return self.text + " " + " ".join(self.examples)


def decode_rules(data: bytes) -> str:
    """Decode a CR text file. Wizards has shipped UTF-8 (with and without BOM) and cp1252."""
    for enc in ("utf-8-sig", "cp1252"):
        try:
            text = data.decode(enc)
            break
        except UnicodeDecodeError:
            continue
    else:  # pragma: no cover - cp1252 only fails on 5 unused bytes
        text = data.decode("utf-8", errors="replace")
    return text.replace("\r\n", "\n").replace("\r", "\n")


class ComprehensiveRules:
    def __init__(self, path: str | Path | None = None, *, text: str | None = None):
        """Load from a file path, or from already-decoded `text` (used to validate a download)."""
        if text is None:
            if path is None:
                raise ValueError("pass a path or text")
            text = decode_rules(Path(path).read_bytes())
        self.path = Path(path) if path is not None else None
        raw = text
        self.sha256 = hashlib.sha256(raw.encode("utf-8")).hexdigest()
        self.effective_date = ""
        m = re.search(r"effective as of ([A-Z][a-z]+ \d{1,2}, \d{4})", raw)
        if m:
            self.effective_date = m.group(1)
        self.effective_iso = _iso_date(self.effective_date)
        self.rules: dict[str, Rule] = {}
        self.order: list[str] = []
        self.sections: dict[str, str] = {}  # "702" -> "Keyword Abilities"
        self.glossary: dict[str, str] = {}
        self._parse(raw)
        self._build_bm25()
        self._keyword_index = self._build_keyword_index()

    # ── parsing ───────────────────────────────────────────────────────────
    def _parse(self, raw: str) -> None:
        lines = raw.splitlines()
        # The table of contents and the body both contain "Glossary"; the body glossary
        # is the last occurrence and is followed by "Credits".
        gloss_starts = [i for i, l in enumerate(lines) if l.strip() == "Glossary"]
        credits = [i for i, l in enumerate(lines) if l.strip() == "Credits"]
        body_start = 0
        # Skip the table of contents: the body starts at the second "1. Game Concepts" heading.
        heads = [i for i, l in enumerate(lines) if l.strip() == "1. Game Concepts"]
        if len(heads) >= 2:
            body_start = heads[1]
        gloss_start = gloss_starts[-1] if gloss_starts else len(lines)
        gloss_end = credits[-1] if credits and credits[-1] > gloss_start else len(lines)

        current: Rule | None = None
        for line in lines[body_start:gloss_start]:
            s = line.strip()
            if not s:
                continue
            m = _RULE_LINE.match(s)
            if m:
                num, text = m.group(1), m.group(2).strip()
                current = Rule(num, text)
                self.rules[num] = current
                self.order.append(num)
                continue
            if _CHAPTER_LINE.match(s):  # "8. Multiplayer Rules" - not part of the previous rule
                current = None
                continue
            m = _SECTION_LINE.match(s)
            if m:
                self.sections[m.group(1)] = m.group(2).strip()
                current = None
                continue
            if current is not None and s.startswith("Example"):
                current.examples.append(s)
            elif current is not None:
                current.text += " " + s

        # Glossary: "Term" line, then one or more definition lines, blank line between entries.
        block: list[str] = []
        for line in lines[gloss_start + 1 : gloss_end] + [""]:
            if line.strip():
                block.append(line.strip())
            elif block:
                term, definition = block[0], " ".join(block[1:])
                if definition:
                    self.glossary[term] = definition
                block = []

    # ── lookup ────────────────────────────────────────────────────────────
    @staticmethod
    def normalize(number: str) -> str:
        n = number.strip().lower().removeprefix("cr").strip().rstrip(".")
        n = n.replace("rule", "").strip()
        return n

    def get(self, number: str) -> Rule | None:
        return self.rules.get(self.normalize(number))

    def exists(self, number: str) -> bool:
        n = self.normalize(number)
        return n in self.rules or n in self.sections

    def children(self, number: str) -> list[str]:
        """Direct subrules: 702.19 -> 702.19a..; 704 -> 704.1..; 704.5 -> 704.5a.."""
        n = self.normalize(number)
        if re.fullmatch(r"\d{3}", n):
            return [r for r in self.order if r.startswith(n + ".") and re.fullmatch(r"\d{3}\.\d+", r)]
        if re.fullmatch(r"\d{3}\.\d+", n):
            return [r for r in self.order if re.fullmatch(re.escape(n) + r"[a-z]", r)]
        return []

    def parent(self, number: str) -> str | None:
        n = self.normalize(number)
        m = re.fullmatch(r"(\d{3}\.\d+)[a-z]", n)
        return m.group(1) if m else None

    def cross_refs(self, number: str) -> list[str]:
        rule = self.get(number)
        if not rule:
            return []
        refs: list[str] = []
        for a, _b in _XREF.findall(rule.full):
            if a != self.normalize(number) and self.exists(a):
                refs.append(a)
        return refs

    def title(self, number: str) -> str:
        """Short title for a rule like '702.19' ('Trample') or section ('702' -> 'Keyword Abilities')."""
        n = self.normalize(number)
        if n in self.sections:
            return self.sections[n]
        base = self.parent(n) or n
        r = self.rules.get(base)
        if r and len(r.text) < 60 and not r.text.endswith("."):
            return r.text
        return self.sections.get(n[:3], "")

    def format(self, number: str, with_examples: bool = True) -> str:
        n = self.normalize(number)
        r = self.rules.get(n)
        if r is None:
            if n in self.sections:
                return f"{n}. {self.sections[n]}"
            return ""
        return f"{r.number} {r.full if with_examples else r.text}"

    def glossary_lookup(self, term: str) -> str | None:
        t = term.strip().lower()
        for k, v in self.glossary.items():
            if k.lower() == t:
                return v
        return None

    # ── keyword abilities / actions ──────────────────────────────────────
    def _build_keyword_index(self) -> dict[str, str]:
        """Map 'trample' -> '702.19', 'fight' -> '701.14' using the short title rules."""
        idx: dict[str, str] = {}
        for num in self.order:
            if not re.fullmatch(r"70[12]\.\d+", num):
                continue
            title = self.rules[num].text.strip()
            if len(title) < 50 and not title.endswith("."):
                idx[title.lower()] = num
        return idx

    def keyword_rule(self, keyword: str) -> str | None:
        k = keyword.strip().lower()
        if k in self._keyword_index:
            return self._keyword_index[k]
        # "first strike" / "First Strike"; "protection from red" -> "protection"
        for title, num in self._keyword_index.items():
            if k.startswith(title + " ") or k == title + "s":
                return num
        return None

    # ── terms mentioned in free text ─────────────────────────────────────
    _GENERIC = set(
        """card player game turn spell ability creature permanent land damage life mana color colorless target
        object cost effect owner controller opponent token counter library hand graveyard battlefield stack exile
        zone draw attack block play cast source text name type value power toughness copy choose deck lose win
        artifact enchantment instant sorcery planeswalker battle tribal kindred legendary basic snow world""".split()
    )
    _COMMON_ACTIONS = set("destroy exile sacrifice tap untap reveal discard counter create attach double triple".split())

    def _term_index(self):
        if getattr(self, "_terms", None) is None:
            terms: dict[str, tuple[str, str]] = {}  # lowercase phrase -> (kind, value)
            for title, num in self._keyword_index.items():
                if num.startswith("701.") and title in self._COMMON_ACTIONS:
                    continue
                terms[title] = ("keyword", num)
            for g in self.glossary:
                key = re.sub(r"\s*\(.*?\)", "", g).strip().lower()
                if not key or key in self._GENERIC or len(key) < 4:
                    continue
                terms.setdefault(key, ("glossary", g))
                if key.endswith("s") and not key.endswith("ss") and len(key) >= 4:
                    terms.setdefault(key[:-1], ("glossary", g))  # "dies" also matches "die"
            phrases = sorted(terms, key=len, reverse=True)
            pattern = r"\b(" + "|".join(re.escape(p) for p in phrases) + r")(?:s|es|ed|ing|d)?\b"
            self._terms = (terms, re.compile(pattern, re.I))
        return self._terms

    def find_terms(self, text: str) -> tuple[list[str], list[str]]:
        """Keyword rules ('702.19') and glossary terms named in free text."""
        terms, rx = self._term_index()
        kw, gl = [], []
        for m in rx.finditer(text.replace("’", "'")):
            kind, value = terms[m.group(1).lower()]
            (kw if kind == "keyword" else gl).append(value)
        return list(dict.fromkeys(kw)), list(dict.fromkeys(gl))

    def glossary_rules(self, term: str) -> list[str]:
        """Specific rules a glossary entry points to ('See rule 700.4')."""
        out = []
        for a, _b in _XREF.findall(self.glossary.get(term, "")):
            if "." in a and self.exists(a):
                out.append(a)
            elif a in self.sections:  # "See rule 606" -> that section's first few rules
                out += [r for r in self.section_rules(a) if re.fullmatch(r"\d{3}\.\d+", r)][:4]
        return out

    def keyword_titles(self) -> dict[str, str]:
        return dict(self._keyword_index)

    # ── BM25 ─────────────────────────────────────────────────────────────
    def _docs(self) -> list[tuple[str, str]]:
        docs = []
        for num in self.order:
            r = self.rules[num]
            # A subrule is easier to match with its parent's title in it ("Trample ... assigns")
            title = self.title(num)
            docs.append((num, f"{title} {r.full}"))
        for term, definition in self.glossary.items():
            docs.append((f"glossary:{term}", f"{term} {term} {definition}"))
        return docs

    def _build_bm25(self, k1: float = 1.4, b: float = 0.7) -> None:
        self._doc_ids: list[str] = []
        self._doc_tf: list[Counter] = []
        self._doc_len: list[int] = []
        df: Counter = Counter()
        for doc_id, text in self._docs():
            toks = _tokens(text)
            tf = Counter(toks)
            self._doc_ids.append(doc_id)
            self._doc_tf.append(tf)
            self._doc_len.append(len(toks))
            df.update(tf.keys())
        n = len(self._doc_ids)
        self._avgdl = sum(self._doc_len) / max(n, 1)
        self._idf = {t: math.log(1 + (n - d + 0.5) / (d + 0.5)) for t, d in df.items()}
        self._k1, self._b = k1, b
        self._postings: dict[str, list[int]] = {}
        for i, tf in enumerate(self._doc_tf):
            for t in tf:
                self._postings.setdefault(t, []).append(i)

    def bm25(self, query: str, k: int = 10) -> list[tuple[str, float]]:
        q = _tokens(query)
        if not q:
            return []
        scores: dict[int, float] = {}
        for t in set(q):
            idf = self._idf.get(t)
            if idf is None:
                continue
            for i in self._postings[t]:
                tf = self._doc_tf[i][t]
                dl = self._doc_len[i]
                s = idf * tf * (self._k1 + 1) / (tf + self._k1 * (1 - self._b + self._b * dl / self._avgdl))
                scores[i] = scores.get(i, 0.0) + s
        best = sorted(scores.items(), key=lambda x: -x[1])[:k]
        return [(self._doc_ids[i], s) for i, s in best]

    def section_rules(self, section: str) -> list[str]:
        """All rule numbers in a section, e.g. '509' -> ['509.1', '509.1a', ...]."""
        s = self.normalize(section)[:3]
        return [r for r in self.order if r.startswith(s + ".")]

    def bm25_in(self, query: str, rule_ids: list[str], k: int = 8) -> list[str]:
        """BM25 restricted to a set of rules (used to pick the relevant rules within a section)."""
        allowed = set(rule_ids)
        q = _tokens(query)
        scores: dict[int, float] = {}
        for t in set(q):
            idf = self._idf.get(t)
            if idf is None:
                continue
            for i in self._postings[t]:
                if self._doc_ids[i] not in allowed:
                    continue
                tf = self._doc_tf[i][t]
                dl = self._doc_len[i]
                s = idf * tf * (self._k1 + 1) / (tf + self._k1 * (1 - self._b + self._b * dl / self._avgdl))
                scores[i] = scores.get(i, 0.0) + s
        best = sorted(scores.items(), key=lambda x: -x[1])[:k]
        return [self._doc_ids[i] for i, _ in best]

    def table_of_contents(self) -> str:
        """Compact list of every section ("509 Declare Blockers Step") for the planner."""
        return "\n".join(f"{n} {title}" for n, title in sorted(self.sections.items()))

    def doc_text(self, doc_id: str) -> str:
        if doc_id.startswith("glossary:"):
            term = doc_id.split(":", 1)[1]
            return f"Glossary — {term}: {self.glossary.get(term, '')}"
        return self.format(doc_id)

    def all_rule_texts(self) -> list[tuple[str, str]]:
        """(id, text) pairs used for embedding: every rule plus every glossary entry."""
        out = [(n, f"{self.title(n)}: {self.rules[n].full}") for n in self.order]
        out += [(f"glossary:{t}", f"{t}: {d}") for t, d in self.glossary.items()]
        return out

    def rule_numbers_in(self, text: str) -> list[str]:
        return [n for n in dict.fromkeys(_RULE_TOKEN.findall(text))]


@lru_cache(maxsize=4)
def load_cr(path: str) -> ComprehensiveRules:
    return ComprehensiveRules(path)


def get_cr() -> ComprehensiveRules:
    from stack_sage.config import get_settings

    return load_cr(str(Path(get_settings().CR_TXT_PATH).resolve()))
