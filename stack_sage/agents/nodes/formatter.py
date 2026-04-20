"""
response_formatter node — reshapes the agent's final freeform message
into {answer, citations, reasoning} for a more consumable UI.

Runs after stack_sage_agent. A cheap model (gpt-4o-mini) with OpenAI
structured outputs produces a JSON object. The SSE layer parses partial
JSON from this node's token stream to deliver only the `answer` tokens
live, then emits citations + reasoning as a single `detail` event.
"""
from langchain_core.messages import HumanMessage, SystemMessage
from langchain_openai import ChatOpenAI
from pydantic import BaseModel, Field

from stack_sage.config import get_settings
from stack_sage.core.logging import get_logger
from stack_sage.graph.state import StackSageState

logger = get_logger(__name__)


class ChatResponse(BaseModel):
    answer: str = Field(
        description=(
            "Direct, user-facing answer. 1-2 sentences max. "
            "No preamble, no restating the question, no meta commentary."
        )
    )
    citations: list[str] = Field(
        default_factory=list,
        description=(
            "Load-bearing references only: Comprehensive Rules numbers "
            "(e.g. 'CR 613.7', 'CR 702.15b') and card names actually discussed. "
            "Empty list if none apply."
        ),
    )
    reasoning: str = Field(
        default="",
        description=(
            "Standalone explanation of how the answer was reached. "
            "Shown only when the user expands 'reasoning'. Empty string if "
            "the answer is self-evident (e.g. simple card lookup)."
        ),
    )


_SYSTEM_PROMPT = """\
You reshape a Magic: The Gathering assistant's draft response into a compact, \
user-facing format.

Rules:
- answer: the user's direct answer in at most two sentences. Lead with the \
verdict or the requested information. No throat-clearing.
- citations: extract only Comprehensive Rules numbers and specific card names \
that actually back the answer. Do not invent citations.
- reasoning: the detailed walkthrough, rewritten for a reader who clicked \
"show reasoning". Drop the original preamble and tool-chatter. If the answer \
needs no further explanation, return an empty string.

Do not add information beyond what the draft contains. Do not contradict it.\
"""


async def response_formatter(state: StackSageState) -> dict:
    messages = state.get("messages") or []
    last = messages[-1] if messages else None
    draft = getattr(last, "content", "") if last is not None else ""

    if not draft:
        logger.warning("response_formatter: empty draft, skipping")
        return {"formatted_response": {"answer": "", "citations": [], "reasoning": ""}}

    settings = get_settings()
    llm = ChatOpenAI(
        model=settings.OPENAI_FAST_MODEL,
        temperature=0,
        openai_api_key=settings.OPENAI_API_KEY,
    )
    structured = llm.with_structured_output(ChatResponse, method="json_schema")

    try:
        result: ChatResponse = await structured.ainvoke(
            [
                SystemMessage(content=_SYSTEM_PROMPT),
                HumanMessage(content=draft),
            ]
        )
        payload = result.model_dump()
    except Exception as exc:
        logger.warning("response_formatter: failed, falling back to draft", error=str(exc))
        payload = {"answer": draft, "citations": [], "reasoning": ""}

    logger.info(
        "response_formatter: done",
        answer_len=len(payload["answer"]),
        citations=len(payload["citations"]),
        reasoning_len=len(payload["reasoning"]),
    )
    return {"formatted_response": payload}
