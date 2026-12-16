"""
Phase 4: a rule-lookup tool for the tier-2 judge (JUDGE_LOOKUP_TOOL).

The stronger model can read any rule by number or search the Comprehensive Rules
while it reasons, instead of relying only on what retrieval guessed. Every rule it
reads becomes citable: the verifier treats looked-up rules like retrieved ones.
"""
from __future__ import annotations

import json
from typing import Any

from stack_sage.judge.cr import ComprehensiveRules

MAX_TOOL_CALLS = 6
MAX_RESULT_CHARS = 6000

TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "get_rule",
            "description": "Read a Comprehensive Rules entry by number, with its subrules (e.g. '613.8', '702.19b', '704.5').",
            "parameters": {
                "type": "object",
                "properties": {"number": {"type": "string"}},
                "required": ["number"],
                "additionalProperties": False,
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "search_rules",
            "description": "Search the Comprehensive Rules and glossary by words; returns the best-matching rules.",
            "parameters": {
                "type": "object",
                "properties": {"query": {"type": "string"}},
                "required": ["query"],
                "additionalProperties": False,
            },
        },
    },
]


def run_tool(cr: ComprehensiveRules, name: str, args: dict[str, Any]) -> tuple[str, list[str]]:
    """Run one tool call. Returns (text for the model, rule ids it showed)."""
    if name == "get_rule":
        n = cr.normalize(str(args.get("number", "")))
        if not cr.exists(n) and n not in cr.sections:
            return f"No rule {n} in the Comprehensive Rules.", []
        ids = [n] + cr.children(n)
        text, shown = _fit(cr, ids)
        return text, shown
    if name == "search_rules":
        hits = [doc_id for doc_id, _ in cr.bm25(str(args.get("query", "")), k=6)]
        if not hits:
            return "No matching rules.", []
        return _fit(cr, hits)
    return f"Unknown tool {name}.", []


def _fit(cr: ComprehensiveRules, ids: list[str]) -> tuple[str, list[str]]:
    out, shown, used = [], [], 0
    for rid in ids:
        t = cr.doc_text(rid) if rid.startswith("glossary:") else cr.format(rid)
        if not t:
            continue
        if used + len(t) > MAX_RESULT_CHARS and out:
            out.append(f"(more subrules not shown; ask for a specific one, e.g. {rid})")
            break
        out.append(t)
        shown.append(rid)
        used += len(t)
    return "\n".join(out), shown


async def complete_with_tools(client, kwargs: dict, cr: ComprehensiveRules, record) -> tuple[Any, list[str]]:
    """Chat completion that may call get_rule / search_rules before its final JSON answer.

    `record(response, label)` meters each call. Returns (final response, rule ids the model read).
    """
    messages = list(kwargs["messages"])
    seen: list[str] = []
    calls = 0
    while True:
        allow = calls < MAX_TOOL_CALLS
        req = {**kwargs, "messages": messages}
        if allow:
            req["tools"] = TOOLS
        r = await client.chat.completions.create(**req)
        record(r, "reason:tier2-tools" if calls else "reason:tier2")
        msg = r.choices[0].message
        tool_calls = getattr(msg, "tool_calls", None) or []
        if not tool_calls or not allow:
            return r, list(dict.fromkeys(seen))
        messages.append(
            {
                "role": "assistant",
                "content": msg.content or "",
                "tool_calls": [
                    {"id": tc.id, "type": "function", "function": {"name": tc.function.name, "arguments": tc.function.arguments}}
                    for tc in tool_calls
                ],
            }
        )
        for tc in tool_calls:
            calls += 1
            try:
                args = json.loads(tc.function.arguments or "{}")
            except ValueError:
                args = {}
            text, shown = run_tool(cr, tc.function.name, args)
            seen += shown
            messages.append({"role": "tool", "tool_call_id": tc.id, "content": text})
