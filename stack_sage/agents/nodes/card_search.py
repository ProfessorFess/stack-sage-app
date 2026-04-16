"""
card_search_agent node — wraps Scryfall tools with LLM-driven query extraction.
"""
import re

from langchain_core.messages import HumanMessage
from langchain_openai import ChatOpenAI

from stack_sage.config import get_settings
from stack_sage.core.logging import get_logger
from stack_sage.exceptions import CardNotFoundError, ScryfallError
from stack_sage.graph.outputs import CardSearchResult
from stack_sage.graph.state import StackSageState
from stack_sage.tools.scryfall import get_card_by_name, search_cards

logger = get_logger(__name__)

_EXTRACTION_PROMPT = """\
Extract the card names or search query from the user's message.
Return ONLY a JSON object with these keys:
- "card_names": list of specific card names mentioned (exact names if known, else [])
- "search_query": a Scryfall search query string if no specific names (else "")

Examples:
User: "What does Lightning Bolt do?"
Response: {"card_names": ["Lightning Bolt"], "search_query": ""}

User: "Find me some good blue counterspells for Standard"
Response: {"card_names": [], "search_query": "o:counter o:spell c:u"}

User: "Is Counterspell legal in Pioneer?"
Response: {"card_names": ["Counterspell"], "search_query": ""}
"""


async def card_search_agent(state: StackSageState) -> dict:
    settings = get_settings()

    # Get last human message
    last_human = ""
    for msg in reversed(state["messages"]):
        if isinstance(msg, HumanMessage):
            last_human = msg.content
            break

    # Use LLM to extract card names / search query
    llm = ChatOpenAI(
        model=settings.OPENAI_FAST_MODEL,
        temperature=0,
        openai_api_key=settings.OPENAI_API_KEY,
    )

    import json

    extraction_resp = await llm.ainvoke(
        [
            {"role": "system", "content": _EXTRACTION_PROMPT},
            {"role": "user", "content": last_human},
        ]
    )

    try:
        raw = extraction_resp.content.strip()
        if raw.startswith("```"):
            raw = raw.split("```")[1].strip()
            if raw.startswith("json"):
                raw = raw[4:].strip()
        extracted = json.loads(raw)
        card_names: list[str] = extracted.get("card_names", [])
        search_query: str = extracted.get("search_query", "")
    except (json.JSONDecodeError, KeyError):
        logger.warning("card_search: failed to parse extraction response", raw=extraction_resp.content)
        card_names = []
        search_query = last_human[:100]

    cards = []
    query_used = ""
    format_filter = state.get("active_format")
    errors: list[str] = []

    if card_names:
        query_used = ", ".join(card_names)
        for name in card_names[:5]:  # cap at 5 to avoid hammering API
            try:
                card = await get_card_by_name(name)
                cards.append(card)
            except CardNotFoundError:
                errors.append(f"Card not found: {name}")
            except ScryfallError as exc:
                errors.append(str(exc))
    elif search_query:
        query_used = search_query
        try:
            cards = await search_cards(search_query, format_filter=format_filter)
        except ScryfallError as exc:
            errors.append(str(exc))

    error_str = "; ".join(errors) if errors and not cards else None

    logger.info(
        "card_search: completed",
        cards_found=len(cards),
        query=query_used,
        errors=errors,
    )

    result = CardSearchResult(
        cards=cards,
        query_used=query_used,
        format_filter=format_filter,
        error=error_str,
    )
    return {"agent_outputs": state.get("agent_outputs", []) + [result]}
