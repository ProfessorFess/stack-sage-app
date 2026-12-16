"""
Token and cost accounting for OpenAI calls.

A Ledger lives in a ContextVar so every model call made while answering one
question (judge pipeline calls and LangChain calls alike) is attributed to
that question. Prices are USD per 1M tokens; unknown models are charged at a
deliberately high rate so budget checks stay conservative.
"""
from __future__ import annotations

from contextvars import ContextVar
from dataclasses import dataclass, field
from typing import Any

# (input, cached_input, output) per 1M tokens
PRICES: dict[str, tuple[float, float, float]] = {
    "gpt-4o": (2.50, 1.25, 10.00),
    "gpt-4o-mini": (0.15, 0.075, 0.60),
    "gpt-4.1": (2.00, 0.50, 8.00),
    "gpt-4.1-mini": (0.40, 0.10, 1.60),
    "gpt-4.1-nano": (0.10, 0.025, 0.40),
    "gpt-5": (1.25, 0.125, 10.00),
    "gpt-5-mini": (0.25, 0.025, 2.00),
    "gpt-5-nano": (0.05, 0.005, 0.40),
    "gpt-5.4-mini": (0.75, 0.075, 4.50),
    "gpt-5.4-nano": (0.20, 0.02, 1.25),
    "gpt-5.4": (2.50, 0.25, 15.00),
    "gpt-5.5": (5.00, 0.50, 30.00),
    # standard-tier list prices, Dec 2026 (flex is half; see FLEX_DISCOUNT)
    "gpt-5.6-luna": (0.20, 0.02, 1.20),
    "gpt-5.6-terra": (2.00, 0.20, 12.00),
    "gpt-5.6-sol": (5.00, 0.50, 30.00),
    "gpt-6-luna": (0.10, 0.01, 0.50),
    "gpt-6-sol": (2.00, 0.20, 10.00),
    "gpt-6-astra": (10.00, 1.00, 50.00),
    "gpt-6.1-terra": (1.00, 0.05, 5.00),
    "gpt-6.1-sol": (2.00, 0.10, 10.00),
    "gpt-6.2-sol": (2.00, 0.10, 10.00),
    "gpt-6.2-astra": (8.00, 0.40, 40.00),
    "gpt-6.3-astra": (8.00, 0.40, 40.00),
    "text-embedding-3-small": (0.02, 0.02, 0.0),
    "text-embedding-3-large": (0.13, 0.13, 0.0),
}
_UNKNOWN = (5.00, 5.00, 30.00)


FLEX_DISCOUNT = 0.5


def price_for(model: str) -> tuple[float, float, float]:
    m = (model or "").lower()
    if m in PRICES:
        return PRICES[m]
    # dated snapshots: "gpt-4.1-mini-2025-04-14" -> "gpt-4.1-mini"
    for name in sorted(PRICES, key=len, reverse=True):
        if m.startswith(name + "-"):
            return PRICES[name]
    return _UNKNOWN


@dataclass
class Call:
    model: str
    input_tokens: int
    cached_tokens: int
    output_tokens: int
    cost: float
    label: str = ""


@dataclass
class Ledger:
    calls: list[Call] = field(default_factory=list)

    def record(
        self, model: str, input_tokens: int, output_tokens: int, cached_tokens: int = 0, label: str = "", tier: str = ""
    ) -> None:
        pin, pcached, pout = price_for(model)
        uncached = max(input_tokens - cached_tokens, 0)
        cost = (uncached * pin + cached_tokens * pcached + output_tokens * pout) / 1_000_000
        if tier == "flex":  # flex processing is billed at half the standard rate
            cost *= FLEX_DISCOUNT
        self.calls.append(Call(model, input_tokens, cached_tokens, output_tokens, cost, label))

    def record_openai(self, response: Any, label: str = "") -> None:
        """Record usage from an openai SDK chat.completions / embeddings response."""
        usage = getattr(response, "usage", None)
        if usage is None:
            return
        model = getattr(response, "model", "") or ""
        inp = getattr(usage, "prompt_tokens", None) or getattr(usage, "input_tokens", 0) or 0
        out = getattr(usage, "completion_tokens", None) or getattr(usage, "output_tokens", 0) or 0
        details = getattr(usage, "prompt_tokens_details", None)
        cached = getattr(details, "cached_tokens", 0) if details else 0
        tier = getattr(response, "service_tier", "") or ""
        self.record(model, inp, out, cached or 0, label, tier=tier if isinstance(tier, str) else "")

    @property
    def cost(self) -> float:
        return sum(c.cost for c in self.calls)

    @property
    def tokens(self) -> dict[str, int]:
        return {
            "input": sum(c.input_tokens for c in self.calls),
            "cached": sum(c.cached_tokens for c in self.calls),
            "output": sum(c.output_tokens for c in self.calls),
        }


_current: ContextVar[Ledger | None] = ContextVar("stack_sage_ledger", default=None)


def current_ledger() -> Ledger | None:
    return _current.get()


def start_ledger() -> Ledger:
    ledger = Ledger()
    _current.set(ledger)
    return ledger


def record_openai(response: Any, label: str = "") -> None:
    ledger = _current.get()
    if ledger is not None:
        ledger.record_openai(response, label)


def install_langchain_hook() -> None:
    """Route LangChain chat-model usage into the current ledger (used for the old agent)."""
    from langchain_core.callbacks import BaseCallbackHandler

    class _Handler(BaseCallbackHandler):
        def on_llm_end(self, response, **kwargs):  # type: ignore[override]
            ledger = _current.get()
            if ledger is None:
                return
            for gens in response.generations:
                for g in gens:
                    msg = getattr(g, "message", None)
                    um = getattr(msg, "usage_metadata", None) or {}
                    meta = getattr(msg, "response_metadata", None) or {}
                    model = meta.get("model_name") or meta.get("model") or ""
                    cached = (um.get("input_token_details") or {}).get("cache_read", 0) or 0
                    ledger.record(model, um.get("input_tokens", 0), um.get("output_tokens", 0), cached, "langchain")

    from langchain_core.tracers.context import register_configure_hook

    var: ContextVar = ContextVar("stack_sage_lc_handler", default=None)
    register_configure_hook(var, inheritable=True)
    var.set(_Handler())
