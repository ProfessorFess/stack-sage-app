from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from stack_sage.api.middleware.logging import RequestLoggingMiddleware
from stack_sage.api.middleware.rate_limit import RateLimitMiddleware
from stack_sage.api.routers import auth, cards, chat, conversations, decks, health, users
from stack_sage.core.logging import configure_logging, get_logger
from stack_sage.exceptions import StackSageError

logger = get_logger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    configure_logging()
    logger.info("stack_sage: starting up")

    from stack_sage.config import get_settings
    from stack_sage.graph.builder import build_graph
    from stack_sage.graph.checkpointer import init_checkpointer

    settings = get_settings()
    scheduler = None

    async with init_checkpointer() as checkpointer:
        app.state.graph = await build_graph(checkpointer)
        logger.info("stack_sage: graph compiled")

        if settings.ENVIRONMENT != "test":
            from stack_sage.services.meta_sync import create_scheduler
            scheduler = create_scheduler()
            scheduler.start()
            logger.info("stack_sage: meta sync scheduler started")

        yield

        if scheduler:
            scheduler.shutdown(wait=False)

    logger.info("stack_sage: shutting down")


app = FastAPI(
    title="Stack Sage",
    description="MTG AI companion — rules judge, card search, deck builder, meta analyst",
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
app.include_router(decks.router)
app.include_router(cards.router)
