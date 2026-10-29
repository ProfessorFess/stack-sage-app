import asyncio
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from stack_sage.api.middleware.logging import RequestLoggingMiddleware
from stack_sage.api.middleware.rate_limit import RateLimitMiddleware
from stack_sage.api.routers import auth, cards, chat, conversations, decks, health, judge, users
from stack_sage.core.logging import configure_logging, get_logger
from stack_sage.exceptions import StackSageError

logger = get_logger(__name__)


async def _refresh_rules_index() -> None:
    """If the rules file is newer than the search embeddings, re-embed what changed in the background.

    Keyword search reads the rules file directly, so answers already use the new rules
    while this runs; only the embedding half of retrieval lags until it finishes.
    """
    from stack_sage.judge.cr import get_cr
    from stack_sage.services.rules_update import embedded_version, sync_embeddings, version_tag

    try:
        cr = get_cr()
        current = await embedded_version()
        if current == version_tag(cr):
            logger.info("rules: search index matches the rules file", effective=cr.effective_iso)
            return
        logger.warning("rules: search index is out of date, re-embedding changed rules", effective=cr.effective_iso, indexed=current)
        await sync_embeddings(cr, log=lambda m: logger.info("rules: " + m))
    except asyncio.CancelledError:
        raise
    except Exception as exc:  # never block startup on this
        logger.warning("rules: couldn't refresh the search index", error=str(exc)[:300])


@asynccontextmanager
async def lifespan(app: FastAPI):
    configure_logging()
    logger.info("stack_sage: starting up")

    from stack_sage.config import get_settings
    from stack_sage.graph.builder import build_graph
    from stack_sage.graph.checkpointer import init_checkpointer

    async with init_checkpointer() as checkpointer:
        app.state.graph = await build_graph(checkpointer)
        logger.info("stack_sage: graph compiled")

        rules_task = None
        if get_settings().ENVIRONMENT != "test":
            rules_task = asyncio.create_task(_refresh_rules_index())

        yield

        if rules_task is not None and not rules_task.done():
            rules_task.cancel()

    logger.info("stack_sage: shutting down")


app = FastAPI(
    title="Stack Sage",
    description="Magic: The Gathering rules judge, card search and deck tools",
    version="0.1.0",
    lifespan=lifespan,
)

# CORS — tighten origins for production
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.add_middleware(RequestLoggingMiddleware)
app.add_middleware(RateLimitMiddleware)


# ── Exception handlers ────────────────────────────────────────────────────────
@app.exception_handler(StackSageError)
async def stack_sage_error_handler(request: Request, exc: StackSageError) -> JSONResponse:
    return JSONResponse(status_code=exc.status_code, content={"detail": exc.message})


# ── Routers ───────────────────────────────────────────────────────────────────
app.include_router(health.router)
app.include_router(auth.router)
app.include_router(users.router)
app.include_router(conversations.router)
app.include_router(chat.router)
app.include_router(judge.router)
app.include_router(decks.router)
app.include_router(cards.router)
