"""
Stack Sage rules judge.

A fixed four-stage pipeline instead of a free-roaming tool agent, because rules
accuracy depends on the model always seeing (1) the exact Oracle text and
official rulings of every card involved and (2) the actual Comprehensive Rules
text for every rule that governs the situation.

  1. plan     cheap model reads the question (and recent turns) and extracts card
              names, rules concepts, rule numbers it expects to matter, and search
              queries
  2. gather   deterministic retrieval: Oracle text + rulings (Scryfall), keyword
              ability rule blocks, the expected rules with their subrules and one
              hop of cross-references, BM25 + embedding search over the CR and glossary
  3. reason   reasoning model answers from that context only, with a structured
              ruling / explanation / citations / confidence
  4. verify   every cited rule must exist; invented or uncited numbers are removed;
              a low-confidence answer gets a second, higher-effort pass
"""
from __future__ import annotations

import asyncio
import json
import re
import time
from collections.abc import Awaitable, Callable
from dataclasses import asdict, dataclass, field, replace

from openai import AsyncOpenAI

from stack_sage.config import get_settings
from stack_sage.core.logging import get_logger
from stack_sage.judge import playbooks as pb
from stack_sage.judge.cards import CardInfo, CardStore, Resolution, get_store, named_in
from stack_sage.judge.cr import ComprehensiveRules, get_cr
from stack_sage.judge.ensemble import EnsembleTrace, EscalationPolicy, verdict_key, vote
from stack_sage.judge.exemplars import ExemplarStore
from stack_sage.judge.exemplars import render as render_examples
from stack_sage.judge.lookup import complete_with_tools
from stack_sage.judge.usage import record_openai

logger = get_logger(__name__)

PLANNER_MODEL = "gpt-4.1-mini"
JUDGE_MODEL = "gpt-5.4-mini"
JUDGE_EFFORT = "low"
EMBED_MODEL = "text-embedding-3-small"
CONTEXT_CHAR_BUDGET = 24_000


MAX_OUTPUT_TOKENS = 8000


class JudgeUnavailable(RuntimeError):
    """The model failed to produce a usable ruling (shown to the user as a retryable error)."""


# ── result types ──────────────────────────────────────────────────────────────
@dataclass
class Citation:
    rule: str
    text: str
    why: str = ""
    quote: str = ""


@dataclass
class CardRef:
    name: str
    mana_cost: str
    type_line: str
    oracle_text: str
    image: str | None
    scryfall_uri: str | None


@dataclass
class JudgeResult:
    ruling: str
    explanation: str
    citations: list[Citation] = field(default_factory=list)
    cards: list[CardRef] = field(default_factory=list)
    needs_clarification: bool = False
    clarifying_question: str = ""
    assumptions: list[str] = field(default_factory=list)
    confidence: str = "high"
    card_options: list[dict] = field(default_factory=list)  # [{query, options}] when a card name is unclear
    scope: str = "rules"  # rules | tournament | other (the last two are declined)
    trace: dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        return asdict(self)


# ── prompts ───────────────────────────────────────────────────────────────────
PLAN_SYSTEM = """You prepare a Magic: The Gathering rules question for a judge by extracting what must be looked up.

Return JSON with:
- cards: every specific Magic card named or clearly referenced, using the full official English name (expand nicknames, e.g. "Bolt" -> "Lightning Bolt", "Goyf" -> "Tarmogoyf"). If the player names a well-known group of cards ("fetch lands", "shock lands", "evoke elementals"), include one representative real card (e.g. "Polluted Delta"). Do not include generic things like "a 2/2 creature" or tokens.
- keywords: keyword abilities and keyword actions involved (e.g. "trample", "deathtouch", "first strike", "ward", "flashback", "fight", "mill").
- concepts: other rules concepts involved (e.g. "layers", "state-based actions", "the stack", "priority", "replacement effects", "commander damage", "summoning sickness", "copy effects", "split cards", "mana value", "last known information").
- sections: the 2 to 6 Comprehensive Rules sections (3-digit numbers from the table of contents below) that govern this question. Think about which step, object type, ability type or keyword is involved.
- rules: specific Comprehensive Rules numbers you believe govern this (e.g. "613.4", "704.5j", "510.1c"). Up to 10. These will be verified, so only list ones you're fairly sure of.
- queries: 2 to 4 short search queries phrased like rules text, covering different aspects of the question.
- scope: "rules" for game rules, card interactions, card text, deck construction rules and whether a card is legal in a format; "tournament" for tournament policy (penalties, infractions, fixes for errors at an event, REL procedures, slow play, shuffling procedure, intentional draws, judge calls); "other" for prices, metagame, deck advice, strategy, lore, or anything not about Magic. If a question mixes a rules question with tournament policy, use "rules".
- risk: "high" if getting it right takes several interacting steps: layers or dependency, combat damage math involving first strike, double strike, trample, deathtouch or multiple blockers, several triggers or replacement effects whose order matters, copy effects, effects that change types or abilities, calculations with numbers, or mechanics added recently. Otherwise "low".

Use the conversation so far to resolve references like "it" or "that card".

COMPREHENSIVE RULES TABLE OF CONTENTS
{toc}"""

PLAN_SCHEMA = {
    "name": "plan",
    "strict": True,
    "schema": {
        "type": "object",
        "additionalProperties": False,
        "properties": {
            "cards": {"type": "array", "items": {"type": "string"}},
            "keywords": {"type": "array", "items": {"type": "string"}},
            "concepts": {"type": "array", "items": {"type": "string"}},
            "sections": {"type": "array", "items": {"type": "string"}},
            "rules": {"type": "array", "items": {"type": "string"}},
            "queries": {"type": "array", "items": {"type": "string"}},
            "scope": {"type": "string", "enum": ["rules", "tournament", "other"]},
            "risk": {"type": "string", "enum": ["low", "high"]},
        },
        "required": ["cards", "keywords", "concepts", "sections", "rules", "queries", "scope", "risk"],
    },
}

JUDGE_SYSTEM = """You are Stack Sage, a Magic: The Gathering rules judge with the knowledge of a Level 3 judge. Players ask you rules and card-interaction questions and rely on you being right.

Sources, in order of authority:
1. The CARD DATA section: current Oracle text and official rulings. Oracle text refers to the card itself as "this creature", "this artifact", etc. Always use this text, not your memory of printed text.
2. The COMPREHENSIVE RULES section: excerpts from the current Comprehensive Rules (effective {cr_date}). If your memory of a rule conflicts with these excerpts, the excerpts are correct; rules change over time (for example, damage assignment order no longer exists, the planeswalker uniqueness rule is gone, and a commander that dies goes to the graveyard before its owner may move it to the command zone).
3. Your own rules knowledge, for anything the excerpts don't cover.

Method:
- Identify every object involved, its characteristics, controller and zone.
- Walk through the events in order: casting/activation, costs, the stack and priority, resolution, state-based actions, triggered abilities, replacement effects, continuous effects and layers, combat damage steps.
- Check timing and targeting restrictions, and "can't" versus "can" (can't wins).
- Separate costs from effects: costs (tapping, sacrificing, paying life, discarding, exiling) are paid while casting or activating, so countering or fizzling the spell or ability never undoes them.
- Use last known information when an object has left its zone.
- For a card not on the stack, use the mana value given in CARD DATA (X counts as 0 there; every colored or hybrid symbol still counts).
- Compute any numbers exactly.

Answer rules:
- Give a definite ruling. Lead with the verdict in plain words ("Yes.", "No.", "4 damage.", "It survives.").
- Make sure the verdict answers the question exactly as the player phrased it. "Does X stop Y?" is answered "Yes" if Y is stopped. Re-read the question before committing, and make sure the ruling and explanation agree.
- If something can't happen by default but there's a standard, legal way a player can make it happen (responding to a trigger, flickering, holding priority, a specific card type), give the default answer and then name that way.
- If the outcome depends on a choice a player makes during the game (the order of triggers or replacement effects, a mode, a target, whether to pay an optional cost), don't ask which one: answer for each option, e.g. "If Ashley puts X's trigger on the stack last, ...; if she puts Y's last, ...". Never collapse several legal outcomes into one.
- Names like "Nico" or "Alex" are players. A player's name before a card ("Nico's Sworn Guardian") just says who controls the card.
- Only if the outcome genuinely depends on a fact the player didn't give (which card, what the board looks like) and no reasonable default reading exists, set needs_clarification and ask one short, specific question. Otherwise answer and state the assumption.
- Cite the specific rules that decide the question, using only rule numbers that appear in the COMPREHENSIVE RULES or CORE RULES excerpts. For each, copy a short exact quote from that rule's text that supports your point. Never invent rule numbers or rule text.
- Keep the explanation short and concrete: the steps that decide the outcome, in order.
- confidence: "high" if the rules clearly decide it, "medium" if it relies on rules not shown or an interpretation, "low" if you are unsure."""

JUDGE_SCHEMA = {
    "name": "ruling",
    "strict": True,
    "schema": {
        "type": "object",
        "additionalProperties": False,
        "properties": {
            "needs_clarification": {"type": "boolean"},
            "clarifying_question": {"type": "string", "description": "Empty unless needs_clarification."},
            "ruling": {"type": "string", "description": "The direct answer in one to three sentences, verdict first."},
            "explanation": {"type": "string", "description": "Short step-by-step reasoning that decides the outcome."},
            "citations": {
                "type": "array",
                "items": {
                    "type": "object",
                    "additionalProperties": False,
                    "properties": {
                        "rule": {"type": "string", "description": "A rule number from the provided excerpts, e.g. 702.19b"},
                        "quote": {
                            "type": "string",
                            "description": "5 to 25 consecutive words copied exactly from that rule's text in the excerpts, supporting the point. No ellipses.",
                        },
                        "why": {"type": "string", "description": "What this rule establishes, in a few words."},
                    },
                    "required": ["rule", "quote", "why"],
                },
            },
            "assumptions": {"type": "array", "items": {"type": "string"}},
            "confidence": {"type": "string", "enum": ["high", "medium", "low"]},
        },
        "required": [
            "needs_clarification",
            "clarifying_question",
            "ruling",
            "explanation",
            "citations",
            "assumptions",
            "confidence",
        ],
    },
}

# Optional structured scratchpad (JUDGE_SCRATCHPAD): written before the ruling so the model
# lays out the timeline, classifies each effect, and names the other readings it rejected.
SCRATCH_NOTE = """

Before the ruling, fill in analysis:
- timeline: the events in the order they happen (casting, costs, triggers, resolution, state-based actions), one short line each.
- effects: each effect that matters and what kind it is (cost, one-shot, continuous, replacement, prevention, triggered, state-based action, rule). Getting the kind right decides most questions.
- alternatives: other answers a player might expect, each with the reason it is wrong (or right). If one of them is actually right, change your ruling."""

_ANALYSIS = {
    "type": "object",
    "additionalProperties": False,
    "properties": {
        "timeline": {"type": "array", "items": {"type": "string"}},
        "effects": {
            "type": "array",
            "items": {
                "type": "object",
                "additionalProperties": False,
                "properties": {
                    "effect": {"type": "string"},
                    "kind": {
                        "type": "string",
                        "enum": ["cost", "one-shot", "continuous", "replacement", "prevention", "triggered", "state-based action", "rule"],
                    },
                },
                "required": ["effect", "kind"],
            },
        },
        "alternatives": {"type": "array", "items": {"type": "string"}},
    },
    "required": ["timeline", "effects", "alternatives"],
}

JUDGE_SCHEMA_SCRATCH = {
    "name": "ruling",
    "strict": True,
    "schema": {
        **JUDGE_SCHEMA["schema"],
        "properties": {"analysis": _ANALYSIS, **JUDGE_SCHEMA["schema"]["properties"]},
        "required": ["analysis", *JUDGE_SCHEMA["schema"]["required"]],
    },
}

# Rules that decide a large share of questions. They're always in the judge's context, as a
# fixed block after the instructions (identical across requests, so it is prompt-cached).
CORE_RULES = [
    "101.1", "101.2", "101.4",            # golden rules: card beats rules, can't beats can, APNAP
    "113.7a",                              # an ability on the stack is independent of its source
    "117.3b", "117.3c", "117.4",           # priority after resolving / casting; resolution needs all to pass
    "400.7",                               # an object that changes zones becomes a new object
    "603.2", "603.3b", "603.4", "603.6a", "603.10a",  # triggers, APNAP order, intervening if, ETB, look-back
    "608.2b", "608.2h",                    # illegal targets on resolution; last known information
    "613.1", "613.4", "613.6", "613.7", "613.8a",  # layers, P/T sublayers, effects across layers, timestamps, dependency
    "614.6", "616.1",                      # "instead" means the event never happened; ordering replacements
    "700.4",                               # "dies"
    "704.3",                               # SBAs are checked before anyone gets priority
]

# Core rules areas whose anchor rules should always be in context when the concept comes up.
CONCEPT_RULES: dict[str, list[str]] = {
    "layers": ["613.1", "613.4", "613.7"],
    "continuous effects": ["613.1", "613.4", "611.2"],
    "dependency": ["613.8"],
    "timestamp": ["613.7"],
    "state-based actions": ["704.3", "704.5"],
    "the stack": ["405.1", "608.1", "608.2b"],
    "priority": ["117.3", "117.4"],
    "replacement effects": ["614.1", "616.1"],
    "prevention effects": ["615.1"],
    "triggered abilities": ["603.2", "603.3"],
    "leaves-the-battlefield": ["603.10a"],
    "intervening if": ["603.4"],
    "delayed triggered abilities": ["603.7"],
    "summoning sickness": ["302.6"],
    "combat damage": ["510.1", "510.2"],
    "first strike": ["510.4"],
    "blocking": ["509.1"],
    "attacking": ["508.1"],
    "removed from combat": ["506.4"],
    "copy effects": ["707.2", "707.3", "707.10"],
    "copies": ["707.2", "707.10"],
    "tokens": ["111.7", "111.8"],
    "face-down": ["708.2"],
    "split cards": ["709.4"],
    "double-faced cards": ["712.8"],
    "adventure": ["715.3", "715.4"],
    "mana value": ["202.3"],
    "mana abilities": ["605.1", "605.3"],
    "special actions": ["116.2"],
    "last known information": ["608.2h"],
    "zone change": ["400.7"],
    "new object": ["400.7"],
    "dies": ["700.4"],
    "legend rule": ["704.5j"],
    "commander": ["903.8", "903.9", "903.10a"],
    "commander damage": ["903.10a"],
    "color identity": ["903.4"],
    "alternative costs": ["118.9"],
    "additional costs": ["118.8"],
    "targets": ["115.1", "608.2b"],
    "timing": ["117.1", "307.1"],
    "casting during resolution": ["608.2g"],
    "cast it": ["608.2g"],
    "mulligan": ["103.5"],
    "control change": ["108.4", "302.6"],
    "aura": ["303.4"],
    "equipment": ["301.5"],
    "counters": ["122.1", "704.5q"],
    "life": ["119.4"],
    "drawing from empty library": ["121.4", "704.5b"],
    "winning and losing": ["104.2", "104.3"],
    "cleanup step": ["514.2", "514.3"],
    "end step": ["513.2"],
    "untap step": ["502.4"],
}


_TEXT_RULES: list[tuple[re.Pattern, list[str]]] = [
    (re.compile(r"face[- ]down|\bmorph|\bdisguise|\bmanifest"), ["708.2", "116.2b"]),
    (re.compile(r"enters? (the battlefield )?tapped|enters? with "), ["614.1c", "614.12"]),
    (re.compile(r"(onto the battlefield|enters?)( tapped and)? attacking|tapped and attacking"), ["508.4", "508.3a"]),
    (re.compile(r"\bloyalty\b"), ["606.3", "606.4"]),
    (re.compile(r"\b(are|is an?|becomes? an?) (plains|island|swamp|mountain|forest)s?\b"), ["305.7"]),
    (re.compile(r"counter target[^.]*abilit"), ["605.1a", "605.3b"]),
    (re.compile(r"without paying"), ["107.3b", "118.9"]),
    (re.compile(r"enters? as a copy|enter as a copy"), ["707.5", "614.1c"]),
    (re.compile(r"\bcop(y|ies)\b"), ["707.2", "707.10"]),
]


def _text_rules(text: str) -> list[str]:
    """Rules implied by phrases in a question or a card's rules text."""
    low = (text or "").lower()
    out: list[str] = []
    for rx, rules in _TEXT_RULES:
        if rx.search(low):
            out += rules
    return out


def _card_rules(card: CardInfo) -> list[str]:
    """Rules implied by a card's own characteristics (layout, types, cost, rules text)."""
    out: list[str] = []
    layout = (card.layout or "").lower()
    types = (card.type_line or "").lower()
    cost = card.mana_cost or ""
    if layout == "adventure":
        out += ["715.3", "715.4"]
    if layout in ("split", "aftermath"):
        out += ["709.3", "709.4"]
    if layout in ("transform", "modal_dfc", "meld", "flip"):
        out += ["712.8"]
    if "saga" in types:
        out += ["714.2d", "714.4"]
    if "{x}" in cost.lower():
        out += ["107.3a", "107.3b", "202.3e"]
    if "planeswalker" in types:
        out += ["606.3", "606.4"]
    if "aura" in types:
        out += ["303.4", "704.5m"]
    if "equipment" in types:
        out += ["301.5"]
    if "vehicle" in types:
        out += ["301.7"]
    return out + _text_rules(card.oracle_text or "")


def _stems(s: str) -> set[str]:
    return {w[:5] for w in re.findall(r"[a-z]+", s.lower()) if len(w) > 3}


def _concept_rules(term: str) -> list[str]:
    t = term.strip().lower()
    ts = _stems(t)
    hits: list[str] = []
    for k, v in CONCEPT_RULES.items():
        ks = _stems(k)
        if k == t or k in t or (len(t) > 4 and t in k) or (ks and ks <= ts):
            hits += v
    return hits


_RULE_NUM = re.compile(r"\b(\d{3}\.\d+[a-z]?)\b")

DECLINE = {
    "tournament": (
        "That's a tournament policy question, which I don't rule on. Penalties and fixes for errors at an event "
        "come from the Magic Tournament Rules and the Infraction Procedure Guide, and the judges at your event "
        "have the final say. I can help with the game-rules side, like what the cards involved do."
    ),
    "other": (
        "I only answer game rules and card interaction questions, so I can't help with prices, the metagame or "
        "deck advice. Ask me how cards work or how they interact."
    ),
}

CHECK_SYSTEM = """You are a second Magic: The Gathering rules judge reviewing another judge's ruling before it goes to a player.

Work the question out yourself from the CARD DATA and rules excerpts first, step by step, then compare with the proposed ruling. Check especially: layer and timestamp order, which effects apply in which sublayer, combat damage assignment in each damage step (lethal damage only needs to be assigned before excess, first-strike and regular steps, trample with no blockers left), trigger and replacement ordering, intervening "if" clauses, last known information, and every number.

Set agree to false only if the proposed ruling's conclusion is actually wrong, and say what the correct conclusion is. Wording or missing detail is not a reason to disagree."""

CHECK_SCHEMA = {
    "name": "check",
    "strict": True,
    "schema": {
        "type": "object",
        "additionalProperties": False,
        "properties": {
            "own_analysis": {"type": "string", "description": "Your own short step-by-step working."},
            "agree": {"type": "boolean"},
            "problem": {"type": "string", "description": "If you disagree: what is wrong and the correct conclusion. Else empty."},
        },
        "required": ["own_analysis", "agree", "problem"],
    },
}


# ── the judge ─────────────────────────────────────────────────────────────────
class Judge:
    _shared: dict[str, Judge] = {}

    def __init__(
        self,
        cr: ComprehensiveRules,
        cards: CardStore,
        client: AsyncOpenAI,
        model: str = JUDGE_MODEL,
        planner_model: str = PLANNER_MODEL,
        use_embeddings: bool = True,
        reasoning_effort: str = "medium",
        risk_effort: str | None = None,
        self_check: bool = False,
        service_tier: str = "",
        planner_effort: str = "low",
        samples: int = 1,
        escalate_model: str = "",
        escalate_effort: str = "medium",
        escalation: EscalationPolicy | None = None,
        scratchpad: bool = False,
        playbooks: bool = False,
        section_headings: bool = False,
        lookup_tool: bool = False,
        context_chars: int = CONTEXT_CHAR_BUDGET,
        exemplars: ExemplarStore | None = None,
    ):
        self.cr = cr
        # Phase 3 (all off by default): vote over several tier-1 samples, escalate hard ones to tier 2
        self.samples = max(1, samples)
        self.escalate_model = escalate_model
        self.escalate_effort = escalate_effort
        self.escalation = escalation or EscalationPolicy()
        self.scratchpad = scratchpad
        # Phase 4 (off by default): topic playbooks, section headings, tier-2 rule lookup, context size
        self.playbooks = playbooks
        self.section_headings = section_headings
        self.lookup_tool = lookup_tool
        self.context_chars = context_chars
        # Phase 5 (off by default): similar solved questions shown as worked examples
        self.exemplars = exemplars
        self.planner_effort = planner_effort  # only used when the planner is a reasoning model
        # OpenAI service tier for the reasoning model ("flex" = half price, slower; "" = default)
        self.service_tier = service_tier
        self.cards = cards
        self.client = client
        self.model = model
        self.planner_model = planner_model
        self.use_embeddings = use_embeddings
        self.reasoning_effort = reasoning_effort
        self.risk_effort = risk_effort  # effort for questions the planner marks high-risk (None = same)
        self.self_check = self_check  # second-judge review of high-risk rulings
        self.core_ids = self._core_ids()
        self.type_words = _type_words(cr)
        self.core_block = "\n".join(self.cr.format(r) for r in self.core_ids)

    def _core_ids(self) -> list[str]:
        ids: list[str] = []
        for r in CORE_RULES:
            if not self.cr.exists(r):
                continue
            ids.append(r)
            # include lettered subrules of the layer and P/T lists so the whole list is there
            if r in ("613.1", "613.4"):
                ids += self.cr.children(r)
        return list(dict.fromkeys(ids))

    @classmethod
    async def shared(
        cls,
        model: str | None = None,
        effort: str | None = None,
        risk_effort: str | None = None,
        self_check: bool | None = None,
    ) -> Judge:
        settings = get_settings()
        model = model or settings.JUDGE_MODEL or JUDGE_MODEL
        effort = effort or settings.JUDGE_REASONING_EFFORT or JUDGE_EFFORT
        risk_effort = risk_effort if risk_effort is not None else (settings.JUDGE_RISK_EFFORT or None)
        if risk_effort in ("", "none", "same"):
            risk_effort = None
        self_check = settings.JUDGE_SELF_CHECK if self_check is None else self_check
        tier = settings.JUDGE_SERVICE_TIER
        key = f"{model}:{effort}:{risk_effort}:{self_check}:{tier}"
        if key not in cls._shared:
            # flex requests queue on OpenAI's side, so they need a long timeout and patient retries
            client = (
                AsyncOpenAI(api_key=settings.OPENAI_API_KEY, timeout=900, max_retries=6)
                if tier == "flex"
                else AsyncOpenAI(api_key=settings.OPENAI_API_KEY)
            )
            cls._shared[key] = cls(
                get_cr(),
                get_store(),
                client,
                model=model,
                planner_model=settings.JUDGE_PLANNER_MODEL or PLANNER_MODEL,
                planner_effort=settings.JUDGE_PLANNER_EFFORT,
                reasoning_effort=effort,
                risk_effort=risk_effort,
                self_check=self_check,
                service_tier=tier,
                **ensemble_kwargs(settings),
            )
        return cls._shared[key]

    def _reasoning_extra(self, effort: str) -> dict:
        extra: dict = {"reasoning_effort": effort}
        if self.service_tier:
            extra["service_tier"] = self.service_tier
        return extra

    # ── stage 1 ─────────────────────────────────────────────────────────
    async def plan(self, question: str, history: list[dict]) -> dict:
        convo = "".join(f"{m['role'].upper()}: {m['content']}\n" for m in history[-6:])
        user = (f"Conversation so far:\n{convo}\n" if convo else "") + f"Question: {question}"
        kwargs: dict = {}
        if _is_reasoning_model(self.planner_model):
            extra: dict = {"reasoning_effort": self.planner_effort}
            if self.service_tier:
                extra["service_tier"] = self.service_tier
            kwargs["extra_body"] = extra
        else:
            kwargs["temperature"] = 0
        r = await self.client.chat.completions.create(
            model=self.planner_model,
            messages=[
                {"role": "system", "content": PLAN_SYSTEM.format(toc=self.cr.table_of_contents())},
                {"role": "user", "content": user},
            ],
            response_format={"type": "json_schema", "json_schema": PLAN_SCHEMA},
            **kwargs,
        )
        record_openai(r, "plan")
        return json.loads(r.choices[0].message.content)

    # ── stage 2 ─────────────────────────────────────────────────────────
    async def _embed_search(self, texts: list[str], k: int = 8) -> list[list[str]]:
        if not self.use_embeddings or not texts:
            return []
        try:
            from sqlalchemy import text as sql

            from stack_sage.db.session import get_session_factory

            r = await self.client.embeddings.create(model=EMBED_MODEL, input=texts)
            record_openai(r, "embed")
            out = []
            async with get_session_factory()() as s:
                for item in r.data:
                    vec = "[" + ",".join(f"{v:.6f}" for v in item.embedding) + "]"
                    rows = await s.execute(
                        sql("SELECT rule_number FROM cr_embeddings ORDER BY embedding <=> CAST(:v AS vector) LIMIT :k"),
                        {"v": vec, "k": k},
                    )
                    out.append([row[0] for row in rows])
            return out
        except Exception as exc:  # retrieval degrades to BM25 only
            logger.warning("judge: embedding search unavailable", error=str(exc)[:200])
            return []

    async def _clean_resolutions(self, resolved: dict[str, Resolution]) -> tuple[dict[str, Resolution], list[str]]:
        """Fix names the planner mistook for cards before deciding to ask "which card?".

        - "Nico's Sworn Guardian": if the full name isn't a card, a leading possessive is usually a
          player's name, so try "Sworn Guardian". (Real names like "Urza's Saga" match first.)
        - A lone card type or subtype ("Gate", "Aura", "Elf") is a category, not a card.
        - Any other single word that matches no card confidently is almost always a player's
          name ("Aviana"), unless it is a legendary card's short name ("Thalia"), which still
          gets a "which card?" question. Nicknames like "Bolt" are matched earlier by aliases.
        Multi-word names that stay unclear still get a clarifying question.
        """
        out: dict[str, Resolution] = {}
        dropped: list[str] = []
        for name, r in resolved.items():
            if r.confident:
                out[name] = r
                continue
            m = _POSSESSIVE.match(name.strip())
            if m:
                r2 = await self.cards.resolve(m.group(2))
                if r2.confident:
                    out[name] = r2
                    continue
            key = _fold_word(name)
            short_names = {_fold_word(o.split(",")[0].split(" // ")[0]) for o in r.options}
            # "Thalia" is the short name of several legendary cards: keep it and ask which one
            if key in self.type_words or (len(name.split()) == 1 and key not in short_names):
                dropped.append(name)
                continue
            out[name] = r
        return out, dropped

    async def gather(
        self, question: str, plan: dict, early_embed: asyncio.Task | None = None
    ) -> tuple[list[CardInfo], list[str], dict]:
        """Collect card data and rules for the question.

        `early_embed` is an embedding search on the raw question started while the planner
        ran; if given, only the planner's extra queries are embedded here.
        """
        cr = self.cr
        card_names = [c for c in plan.get("cards", []) if c.strip()][:8]
        queries = [question] + [q for q in plan.get("queries", []) if q.strip()][:4]
        cards_task = asyncio.create_task(self.cards.resolve_many(card_names))
        embed_task = asyncio.create_task(self._embed_search(queries[1:] if early_embed else queries))
        resolved = await cards_task
        resolved, dropped = await self._clean_resolutions(resolved)
        found = {n: (r.card if r.confident else None) for n, r in resolved.items()}
        cards = list({c.name: c for c in found.values() if c is not None}.values())
        # A name the player actually typed that we can't match confidently: ask instead of guessing.
        unclear = [
            {"query": n, "options": r.options}
            for n, r in resolved.items()
            if r.match in ("ambiguous", "uncertain") and named_in(n, question)
        ]
        if any(c is not None and c.fetched_at > time.time() - 30 for c in found.values()):
            try:
                self.cards.save()
            except OSError:
                pass
        embed_hits = await embed_task
        if early_embed is not None:
            try:
                embed_hits = (await early_embed) + embed_hits
            except Exception:
                pass

        picked: list[str] = []  # ordered rule ids / glossary ids
        why: dict[str, str] = {}

        core = set(self.core_ids)

        def add(rid: str, reason: str) -> None:
            rid = rid if rid.startswith("glossary:") else cr.normalize(rid)
            if rid in core:  # already in the fixed core block
                return
            if rid.startswith("glossary:") or cr.exists(rid):
                if rid not in why:
                    picked.append(rid)
                    why[rid] = reason

        def add_block(num: str, reason: str, limit: int = 14) -> None:
            add(num, reason)
            for child in cr.children(num)[:limit]:
                add(child, reason)

        # keyword abilities: from the plan and from every card's keyword list / text
        kws = {k.lower() for k in plan.get("keywords", [])}
        for c in cards:
            kws.update(k.lower() for k in c.keywords)
        for k in sorted(kws):
            num = cr.keyword_rule(k)
            if num:
                add_block(num, f"keyword: {k}", limit=30)

        # keywords and defined terms named in the question itself (doesn't depend on the planner)
        text_kw, text_gloss = cr.find_terms(question)
        for num in text_kw:
            add_block(num, "named in question", limit=30)
        for term in text_gloss[:10]:
            add(f"glossary:{term}", "named in question")
            for num in cr.glossary_rules(term)[:2]:
                add_block(num, f"glossary {term}", limit=6)
        for num in _text_rules(question):
            add_block(num, "phrase in question", limit=8)

        # rules implied by the cards themselves, and terms used in their rules text
        for c in cards:
            for num in _card_rules(c):
                add_block(num, f"card {c.name}", limit=12)
            ckw, cgl = cr.find_terms(c.oracle_text or "")
            for num in ckw:
                add_block(num, f"in {c.name}'s text", limit=20)
            for term in cgl[:6]:
                for num in cr.glossary_rules(term)[:1]:
                    add(num, f"glossary {term} ({c.name})")

        # one hop: defined terms used inside the keyword rules we pulled in ("unblocked" in ninjutsu)
        for num in [r for r in picked if re.fullmatch(r"70[12]\.\d+[a-z]", r)][:40]:
            _, hop = cr.find_terms(cr.rules[num].text)
            for term in hop[:3]:
                for ref in cr.glossary_rules(term)[:1]:
                    add(ref, f"term {term} in {num}")

        # anchor rules for the core concepts involved
        for term in plan.get("concepts", []):
            for num in _concept_rules(term):
                if cr.exists(num):
                    add_block(num, f"concept: {term}", limit=30)

        # rules the planner expects, with their subrules (or parent) and one hop of cross-references
        guessed = [cr.normalize(r) for r in plan.get("rules", [])][:10]
        for r in guessed:
            if not cr.exists(r):
                continue
            parent = cr.parent(r)
            if parent:
                add(parent, "expected rule (parent)")
            add_block(r, "expected rule", limit=10)
        for r in guessed:
            for x in cr.cross_refs(r)[:3]:
                add(x, f"cross-reference from {r}")

        # the sections the planner picked: their most relevant rules for this question
        sec_query = " ".join([question] + plan.get("queries", []) + plan.get("concepts", []))
        for sec in plan.get("sections", [])[:6]:
            sec = re.sub(r"\D", "", sec)[:3]
            if sec not in cr.sections:
                continue
            for rid in cr.bm25_in(sec_query, cr.section_rules(sec), k=6):
                add(rid, f"section {sec}")

        # search with card names replaced by what the cards do, so rules about that text match
        rewritten = question
        for c in cards:
            names = {c.name, *c.name.split(" // "), c.name.split(",")[0]}
            for nm in sorted(names, key=len, reverse=True):
                if len(nm) >= 3:
                    rewritten = re.sub(re.escape(nm), f"{nm} ({(c.oracle_text or '')[:240]})", rewritten, count=1, flags=re.I)
        search_texts = queries + [" ".join(plan.get("concepts", []))]
        if rewritten != question:
            search_texts.append(rewritten)

        # fused BM25 + embedding ranking (reciprocal rank fusion)
        scores: dict[str, float] = {}
        for qtext in search_texts:
            for rank, (doc_id, _s) in enumerate(cr.bm25(qtext, k=10)):
                scores[doc_id] = scores.get(doc_id, 0) + 1 / (60 + rank)
        for hits in embed_hits:
            for rank, doc_id in enumerate(hits):
                scores[doc_id] = scores.get(doc_id, 0) + 1 / (60 + rank)
        for doc_id, _ in sorted(scores.items(), key=lambda x: -x[1])[:30]:
            add(doc_id, "search")

        # glossary entries for concepts and keywords
        for term in list(plan.get("concepts", [])) + list(kws):
            for g in cr.glossary:
                if g.lower() == term.lower():
                    add(f"glossary:{g}", "glossary")

        # trim to the character budget, in priority order
        out, used = [], 0
        for rid in picked:
            t = cr.doc_text(rid)
            if used + len(t) > self.context_chars:
                continue
            out.append(rid)
            used += len(t)
        trace = {
            "retrieved": len(out),
            "retrieval_chars": used,
            "cards_missing": [n for n, c in found.items() if c is None],
            "card_matches": {n: r.match for n, r in resolved.items()},
            "unclear_cards": unclear,
            "names_dropped": dropped,
        }
        return cards, out, trace

    # ── stage 3 ─────────────────────────────────────────────────────────
    def _context(self, cards: list[CardInfo], rule_ids: list[str], question: str = "") -> str:
        parts = ["CARD DATA"]
        if cards:
            parts += [c.to_prompt() for c in cards]
        else:
            parts.append("(no specific cards)")
        parts.append("\nCOMPREHENSIVE RULES (excerpts)")
        # group by rule number order so related rules read together
        rules = sorted((r for r in rule_ids if not r.startswith("glossary:")), key=_rule_sort_key)
        gloss = [r for r in rule_ids if r.startswith("glossary:")]
        section = ""
        for r in rules:
            if self.section_headings and r[:3] != section:
                section = r[:3]
                parts.append(f"— {section}. {self.cr.title(section)} —")
            parts.append(self.cr.format(r))
        parts += [self.cr.doc_text(g) for g in gloss]
        if self.exemplars is not None and question:
            shown = render_examples(self.exemplars.search(question, cards=[c.name for c in cards]))
            if shown:
                parts.append("\n" + shown)
        if self.playbooks:
            book = pb.render(pb.select(question, rule_ids))
            if book:
                parts.append("\n" + book)
        return "\n".join(parts)

    async def reason(
        self,
        question: str,
        history: list[dict],
        context: str,
        effort: str,
        feedback: list[str] | None = None,
        feedback_header: str = "Your previous answer had citation problems:",
        feedback_footer: str = "Answer again. Cite only rules from the excerpts, with quotes copied exactly from them.",
        model: str | None = None,
    ) -> dict:
        model = model or self.model
        system = JUDGE_SYSTEM.format(cr_date=self.cr.effective_date)
        if self.scratchpad:
            system += SCRATCH_NOTE
        system += "\n\nCORE RULES (always apply; part of the COMPREHENSIVE RULES excerpts)\n" + self.core_block
        messages = [{"role": "system", "content": system}]
        for m in history[-6:]:
            messages.append({"role": m["role"], "content": m["content"]})
        messages.append({"role": "user", "content": f"{context}\n\nQUESTION\n{question}"})
        if feedback:
            messages.append(
                {
                    "role": "user",
                    "content": feedback_header + "\n- " + "\n- ".join(feedback) + "\n" + feedback_footer,
                }
            )
        kwargs: dict = {
            "model": model,
            "messages": messages,
            "response_format": {"type": "json_schema", "json_schema": JUDGE_SCHEMA_SCRATCH if self.scratchpad else JUDGE_SCHEMA},
            # Hard cap: a degenerate generation once ran to 32k tokens. Real answers use < 3k.
            "max_completion_tokens": MAX_OUTPUT_TOKENS,
        }
        if _is_reasoning_model(model):
            kwargs["extra_body"] = self._reasoning_extra(effort)
        else:
            # several samples only help if they can differ
            kwargs["temperature"] = 0 if self.samples == 1 else 0.7
        use_tools = self.lookup_tool and bool(self.escalate_model) and model == self.escalate_model
        last_exc: Exception | None = None
        for _attempt in range(2):
            looked_up: list[str] = []
            if use_tools:
                r, looked_up = await complete_with_tools(self.client, kwargs, self.cr, record_openai)
            else:
                r = await self.client.chat.completions.create(**kwargs)
                record_openai(r, f"reason:{effort}")
            try:
                if r.choices[0].finish_reason == "length":
                    raise ValueError("judge output hit the token cap")
                out = json.loads(r.choices[0].message.content)
                if looked_up:
                    out["_looked_up"] = looked_up
                return out
            except (ValueError, TypeError) as exc:  # json.JSONDecodeError is a ValueError
                last_exc = exc
                logger.warning("judge: unusable model output, retrying", error=str(exc)[:200])
        raise JudgeUnavailable(f"The judge couldn't produce a valid answer: {last_exc}")

    # ── stage 4 ─────────────────────────────────────────────────────────
    def verify(self, out: dict, rule_ids: list[str]) -> tuple[list[Citation], list[str], list[str]]:
        """Check every citation against the rules text.

        Returns (citations that check out, invented rule numbers, problems). A citation
        checks out if the rule exists, was in the judge's context (core block or
        retrieved), and its quote really appears in that rule.
        """
        provided = set(rule_ids) | set(self.core_ids) | set(out.get("_looked_up", []))
        cites: list[Citation] = []
        invented: list[str] = []
        problems: list[str] = []
        seen = set()
        for c in out.get("citations", []):
            n = self.cr.normalize(c.get("rule", ""))
            m = _RULE_NUM.search(n)
            n = m.group(1) if m else n
            if not self.cr.exists(n):
                invented.append(n)
                problems.append(f"{n} is not a rule in the Comprehensive Rules")
                continue
            if n in seen:
                continue
            seen.add(n)
            rule = self.cr.get(n)
            text = rule.full if rule else self.cr.format(n)
            quote = (c.get("quote") or "").strip()
            if n not in provided:
                problems.append(f"{n} was not in the excerpts you were given; cite only rules shown to you")
                continue
            if quote and not _quote_in(quote, text):
                problems.append(f'the quote given for {n} ("{quote[:80]}") does not appear in rule {n}')
                continue
            cites.append(Citation(rule=n, text=text, why=c.get("why", ""), quote=quote))
        for n in _RULE_NUM.findall(out.get("ruling", "") + " " + out.get("explanation", "")):
            if not self.cr.exists(n):
                invented.append(n)
                problems.append(f"{n} (mentioned in the answer) is not a rule in the Comprehensive Rules")
        return cites, sorted(set(invented)), list(dict.fromkeys(problems))

    async def review(self, question: str, history: list[dict], context: str, out: dict) -> dict:
        """A second judge works the question out independently and says whether the ruling holds."""
        proposed = f"RULING: {out.get('ruling', '')}\nEXPLANATION: {out.get('explanation', '')}"
        messages = [{"role": "system", "content": CHECK_SYSTEM + "\n\nCORE RULES\n" + self.core_block}]
        for m in history[-4:]:
            messages.append({"role": m["role"], "content": m["content"]})
        messages.append({"role": "user", "content": f"{context}\n\nQUESTION\n{question}\n\nPROPOSED RULING\n{proposed}"})
        kwargs: dict = {
            "model": self.model,
            "messages": messages,
            "response_format": {"type": "json_schema", "json_schema": CHECK_SCHEMA},
            "max_completion_tokens": MAX_OUTPUT_TOKENS,
        }
        if self.model.startswith(("gpt-5", "o")):
            kwargs["extra_body"] = self._reasoning_extra(self.risk_effort or self.reasoning_effort)
        else:
            kwargs["temperature"] = 0
        r = await self.client.chat.completions.create(**kwargs)
        record_openai(r, "review")
        try:
            return json.loads(r.choices[0].message.content)
        except (ValueError, TypeError):
            return {"agree": True, "problem": "", "own_analysis": ""}

    async def _first_answer(
        self, question: str, history: list[dict], context: str, effort: str, high_risk: bool, n_cards: int
    ) -> tuple[dict, EnsembleTrace]:
        """Tier 1: one or more samples and a vote. Tier 2: a stronger model for contested or hard questions."""
        if self.samples == 1:
            outs = [await self.reason(question, history, context, effort)]
        else:
            outs = list(await asyncio.gather(*(self.reason(question, history, context, effort) for _ in range(self.samples))))
        v = vote(outs)
        out = outs[v.winner]
        ens = EnsembleTrace(samples=self.samples, keys=v.keys, split=v.split)
        if self.escalate_model:
            why = self.escalation.reasons(
                split=v.split,
                high_risk=high_risk,
                n_cards=n_cards,
                context_chars=len(context),
                confidence=out.get("confidence", ""),
            )
            if why:
                out2 = await self.reason(question, history, context, self.escalate_effort, model=self.escalate_model)
                ens.escalated = why
                ens.tier2_model = self.escalate_model
                ens.tier2_agreed_with_vote = verdict_key(out2) == v.keys[v.winner]
                out = out2
        return out, ens

    def _decline(self, scope: str, plan, gtrace, t0, t_plan, t_gather) -> JudgeResult:
        return JudgeResult(
            ruling=DECLINE[scope],
            explanation="",
            confidence="high",
            scope=scope,
            trace={
                "plan": plan,
                **gtrace,
                "passes": 0,
                "timing_s": {"plan": round(t_plan - t0, 2), "gather": round(t_gather - t_plan, 2), "reason": 0},
                "model": self.model,
                "effort": self.reasoning_effort,
            },
        )

    def _ask_which_card(self, unclear, plan, gtrace, t0, t_plan, t_gather) -> JudgeResult:
        return JudgeResult(
            ruling="",
            explanation="",
            needs_clarification=True,
            clarifying_question=_which_card_question(unclear),
            card_options=unclear,
            confidence="high",
            trace={
                "plan": plan,
                **gtrace,
                "passes": 0,
                "timing_s": {"plan": round(t_plan - t0, 2), "gather": round(t_gather - t_plan, 2), "reason": 0},
                "model": self.model,
                "effort": self.reasoning_effort,
            },
        )

    # ── entry point ─────────────────────────────────────────────────────
    async def answer(
        self,
        question: str,
        history: list[dict] | None = None,
        on_stage: Callable[[str, dict], Awaitable[None]] | None = None,
        hide_rulings: list[str] | None = None,
    ) -> JudgeResult:
        """Answer one question. `history` is prior turns as {role, content}; `on_stage` reports progress.

        `hide_rulings` removes official rulings with these texts from the card data the model
        sees. Benchmarks built from official rulings use it so the judge can't copy the answer.
        """
        history = history or []

        async def stage(name: str, data: dict | None = None) -> None:
            if on_stage is not None:
                try:
                    await on_stage(name, data or {})
                except Exception:  # progress reporting must never break a ruling
                    pass

        t0 = time.monotonic()
        await stage("reading")
        # the raw question's embedding search doesn't need the plan, so start it now
        early_embed = asyncio.create_task(self._embed_search([question])) if self.use_embeddings else None
        plan = await self.plan(question, history)
        t_plan = time.monotonic()
        scope = plan.get("scope", "rules")
        if scope in DECLINE:
            if early_embed is not None:
                early_embed.cancel()
            return self._decline(scope, plan, {}, t0, t_plan, t_plan)
        await stage("gathering", {"cards": plan.get("cards", [])})
        cards, rule_ids, gtrace = await self.gather(question, plan, early_embed=early_embed)
        t_gather = time.monotonic()
        await stage(
            "ruling",
            {
                "cards": [
                    asdict(CardRef(c.name, c.mana_cost, c.type_line, c.oracle_text, c.image, c.scryfall_uri))
                    for c in cards
                ],
                "rules": len(rule_ids),
            },
        )
        if gtrace.get("unclear_cards"):
            return self._ask_which_card(gtrace["unclear_cards"], plan, gtrace, t0, t_plan, t_gather)
        if hide_rulings:
            hidden = {_norm_text(h) for h in hide_rulings}
            cards = [
                replace(c, rulings=[r for r in c.rulings if _norm_text(r.get("comment", "")) not in hidden])
                for c in cards
            ]
        context = self._context(cards, rule_ids, question)
        high_risk = plan.get("risk") == "high"
        effort = self.risk_effort if (high_risk and self.risk_effort) else self.reasoning_effort
        out, ens = await self._first_answer(question, history, context, effort, high_risk, len(cards))
        cites, invented, problems = self.verify(out, rule_ids)
        passes = 1
        review = None
        first_problems = list(problems)
        if problems:
            # citation problems: one retry at the same effort, told exactly what was wrong
            await stage("double-checking")
            out2 = await self.reason(question, history, context, effort, feedback=problems)
            cites2, invented2, problems2 = self.verify(out2, rule_ids)
            passes += 1
            if len(problems2) <= len(problems):
                out, cites, invented, problems = out2, cites2, invented2, problems2
        if self.self_check and high_risk and not out.get("needs_clarification"):
            await stage("double-checking")
            review = await self.review(question, history, context, out)
            passes += 1
            if not review.get("agree", True):
                # a second judge disagrees: one careful pass that sees the objection
                out2 = await self.reason(
                    question,
                    history,
                    context,
                    "high",
                    feedback=[review.get("problem", "")[:800]],
                    feedback_header="A second judge reviewed your ruling and thinks it is wrong:",
                    feedback_footer=(
                        "Work the question out again carefully from the excerpts. Change your ruling only if the "
                        "objection is right; keep it if you are sure it is correct."
                    ),
                )
                cites2, invented2, problems2 = self.verify(out2, rule_ids)
                passes += 1
                out, cites, invented, problems = out2, cites2, invented2, problems2
        if out.get("confidence") == "low" and not ens.escalated:
            await stage("double-checking")
            # second look with more effort; keep it if it is at least as confident and clean
            out2 = await self.reason(question, history, context, "high")
            cites2, invented2, problems2 = self.verify(out2, rule_ids)
            passes += 1
            rank = {"high": 2, "medium": 1, "low": 0}
            if not invented2 and rank.get(out2.get("confidence"), 0) >= rank.get(out.get("confidence"), 0):
                out, cites, invented, problems = out2, cites2, invented2, problems2
        if invented:
            out["explanation"] = _strip_numbers(out.get("explanation", ""), invented)
            out["ruling"] = _strip_numbers(out.get("ruling", ""), invented)
        t_end = time.monotonic()
        return JudgeResult(
            ruling=out.get("ruling", "").strip(),
            explanation=out.get("explanation", "").strip(),
            citations=cites,
            cards=[
                CardRef(c.name, c.mana_cost, c.type_line, c.oracle_text, c.image, c.scryfall_uri) for c in cards
            ],
            needs_clarification=bool(out.get("needs_clarification")),
            clarifying_question=out.get("clarifying_question", "").strip(),
            assumptions=out.get("assumptions", []),
            confidence=out.get("confidence", "medium"),
            trace={
                "plan": plan,
                **gtrace,
                "rules": rule_ids,
                "looked_up": out.get("_looked_up", []),
                "invented_citations": invented,
                "citation_problems": problems,
                "risk": plan.get("risk"),
                "effort_used": effort,
                "ensemble": asdict(ens),
                "review": review,
                "first_pass_citation_problems": first_problems,
                "passes": passes,
                "timing_s": {
                    "plan": round(t_plan - t0, 2),
                    "gather": round(t_gather - t_plan, 2),
                    "reason": round(t_end - t_gather, 2),
                },
                "model": self.model,
                "effort": self.reasoning_effort,
            },
        )


_QUOTE_NORM = str.maketrans({"’": "'", "‘": "'", "“": '"', "”": '"', "—": "-", "–": "-"})


def _norm_text(s: str) -> str:
    s = s.translate(_QUOTE_NORM).lower()
    s = re.sub(r"[^a-z0-9{}/+\-' ]+", " ", s)
    return " ".join(s.split())


def _quote_in(quote: str, text: str) -> bool:
    """Does the quote appear in the rule text, ignoring case, punctuation and curly quotes?"""
    q = _norm_text(quote.strip(" .\"'"))
    return bool(q) and q in _norm_text(text)


def _is_reasoning_model(model: str) -> bool:
    """gpt-5.x / o-series take reasoning_effort and reject temperature; gpt-4.x is the reverse."""
    return model.startswith(("gpt-5", "gpt-6", "o1", "o3", "o4"))


_POSSESSIVE = re.compile(r"^([A-Z][\w-]*)['’]s\s+(.+)$")
_TYPE_LISTS = ["205.2a", "205.3g", "205.3h", "205.3i", "205.3j", "205.3k", "205.3m", "205.3q", "205.4a"]


def _fold_word(s: str) -> str:
    return s.strip().lower().replace("’", "'")


def _type_words(cr: ComprehensiveRules) -> set[str]:
    """Card types, supertypes and subtypes from the CR lists (lowercased), e.g. {"gate", "aura", "elf"}."""
    words: set[str] = set()
    for num in _TYPE_LISTS:
        r = cr.get(num)
        if r is None:
            continue
        text = re.sub(r"\s*\(see rules? [^)]*\)", "", r.text)
        lists = re.findall(r" are ([^.]*)\.", text)
        if not lists:
            continue
        for part in re.split(r",\s*(?:and\s+)?|\s+and\s+", max(lists, key=len)):
            part = part.strip()
            if part and len(part.split()) <= 2:
                words.add(_fold_word(part))
    return words


def _which_card_question(unclear: list[dict]) -> str:
    parts = []
    for u in unclear:
        opts = u.get("options") or []
        if not opts:
            parts.append(f"I couldn't find a card called “{u['query']}”. Can you give its full name?")
        elif len(opts) == 1:
            parts.append(f"By “{u['query']}”, do you mean {opts[0]}?")
        else:
            parts.append(f"By “{u['query']}”, which card do you mean: {', '.join(opts[:-1])} or {opts[-1]}?")
    return " ".join(parts)


def _rule_sort_key(r: str) -> tuple:
    m = re.match(r"(\d{3})(?:\.(\d+)([a-z]?))?", r)
    if not m:
        return (999, 0, "")
    return (int(m.group(1)), int(m.group(2) or 0), m.group(3) or "")


def _strip_numbers(text: str, nums: list[str]) -> str:
    for n in nums:
        text = re.sub(rf"\s*\(?(?:CR|rule)?\s*{re.escape(n)}\)?", "", text)
    return text


def ensemble_kwargs(settings) -> dict:
    """Judge keyword arguments for the Phase 3 settings (voting, escalation, scratchpad)."""
    return {
        "samples": settings.JUDGE_SAMPLES,
        "escalate_model": settings.JUDGE_ESCALATE_MODEL,
        "escalate_effort": settings.JUDGE_ESCALATE_EFFORT,
        "escalation": EscalationPolicy(
            min_cards=settings.JUDGE_ESCALATE_MIN_CARDS,
            max_context_chars=settings.JUDGE_ESCALATE_CONTEXT_CHARS,
        ),
        "scratchpad": settings.JUDGE_SCRATCHPAD,
        "playbooks": settings.JUDGE_PLAYBOOKS,
        "section_headings": settings.JUDGE_SECTION_HEADINGS,
        "lookup_tool": settings.JUDGE_LOOKUP_TOOL,
        "context_chars": settings.JUDGE_CONTEXT_CHARS,
        "exemplars": _exemplar_store(settings.JUDGE_EXEMPLARS_PATH),
    }


_STORES: dict[str, ExemplarStore] = {}


def _exemplar_store(path: str) -> ExemplarStore | None:
    if not path:
        return None
    if path not in _STORES:
        _STORES[path] = ExemplarStore.load(path)
    return _STORES[path]
