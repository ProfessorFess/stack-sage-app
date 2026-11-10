# Stack Sage

A Magic: The Gathering rules judge. Ask a rules or card-interaction question and Stack Sage gives a ruling, the steps behind it, and the exact Comprehensive Rules it rests on, using each card's current Oracle text and official rulings.

**Measured accuracy (Stack Sage Bench, Nov 2026):**

| Question set | Questions | Accuracy (95% interval) |
|---|---|---|
| RulesGuru, written independently by the community | 1,406 | **67.6%** (65.1–70.0); 74.9% after review of every miss |
| Official Wizards rulings on rules RulesGuru doesn't test | 250 | 89.2% (84.7–92.5) |
| Stack Sage's own frozen hard held-out set | 53 | 94.3% (84.6–98.1) |

The judge adds 25.7 points over the same model answering without card data or rules lookup (p < 0.001), never cited a rule number that doesn't exist, and answers in a median 9.2 s at about $0.012 per question. Details, methods and caveats: [evals/reports/bench.md](evals/reports/bench.md) and [evals/bench/README.md](evals/bench/README.md). The earlier 96.1% figure was measured on Stack Sage's own test set; the independent benchmark is the more reliable number.

---

## How the judge works

`stack_sage/judge/` is a fixed pipeline rather than a free-roaming tool agent, because accuracy depends on the model always seeing the real card text and the real rules:

```
question (+ last few turns)
    │
    ▼
plan        gpt-4.1-mini reads the question and the CR table of contents:
    │       card names, keywords, concepts, CR sections, expected rules, search queries
    ▼
gather      deterministic retrieval, no LLM
    │       • Oracle text + official rulings for every card (Scryfall, cached)
    │       • full rule blocks for every keyword ability involved (e.g. 702.19 Trample)
    │       • anchor rules for core concepts (layers → 613.1, SBAs → 704.5, …)
    │       • the planner's expected rules with subrules and one hop of cross-references
    │       • the most relevant rules inside each chosen section
    │       • BM25 + pgvector search over all rules and the glossary, fused
    ▼
reason      gpt-5.4-mini (low reasoning effort) answers from that context only:
    │       ruling, explanation, citations, assumptions, confidence, or a clarifying question
    ▼
verify      every cited rule must exist in the CR; an invented number or low confidence
            triggers a second, high-effort pass; remaining invented numbers are stripped
```

The CR text (`data/comprehensive_rules.txt`, effective Feb 27, 2026) is loaded into memory by `stack_sage/judge/cr.py`. To update it, replace the file with the new release from Wizards and rerun `make ingest-cr` for the embeddings.

The API is `POST /judge/ask` (server-sent events: `meta`, `stage`, `ruling`, `done`), with stored conversations at `GET /judge/conversations` and rule text at `GET /judge/rules/{number}`. The frontend's Judge page is the home screen.

The judge's models are settings: `JUDGE_MODEL`, `JUDGE_REASONING_EFFORT`, `JUDGE_PLANNER_MODEL`.

## Evaluation

`evals/` holds a 155-question test set and the harness that scores the judge.

- **Questions** (`evals/data/build_questions.py`) cover stack and timing, combat, layers, replacement effects, triggers, state-based actions and zones, copies and special card types, Commander, keywords, real card interactions, and questions that should get a clarifying question. Each has a gold ruling written from the CR and Oracle text, required conclusions, and the CR rules that justify it. Card text was verified against Scryfall and the hardest golds against official rulings.
- **Split:** two thirds dev (used for tuning), one third held-out (scored once, after the judge was frozen). The split is seeded and stratified by category.
- **Grading:** gpt-4.1-mini compares each answer with the gold ruling's required conclusions and must not see them contradicted. Independently, any cited rule number that doesn't exist in the CR fails the answer.
- **Budget:** every call is metered, and runs stop before a set spend cap.

```bash
uv run python -m evals.run system=judge,split=dev,tag=my-run       # tune on this
uv run python -m evals.run system=judge,split=heldout,tag=final    # report this
uv run python -m evals.run system=baseline,split=dev,tag=old-bot   # the previous agent
```

| System | Split | Accuracy | Invented rule numbers | Avg latency | Cost / question |
|---|---|---|---|---|---|
| Previous agent (gpt-4o tool agent) | dev | 86.5% (90/104) | 4 answers | 7.2 s | $0.0125 |
| Judge v1 (gpt-5-mini, medium effort) | dev | 97.1% (101/104) | 0 | 24.3 s | $0.0053 |
| Judge v3 (gpt-5.4-mini, low effort) | dev | 98.1% (102/104) | 0 | 4.1 s | $0.0066 |
| **Judge (final)** | **held-out** | **96.1% (49/51)** | **0** | **4.0 s** | **$0.0063** |

Per-question results, including every answer and the grader's reason, are in `evals/results/`.

## The general assistant (parked)

Deck building, card search chat and meta analysis run through the older LangGraph agent (`stack_sage/agents`, `POST /chat/stream`). It is a single gpt-4o tool-calling agent followed by a formatter (the supervisor and sub-agent design described in earlier versions of this README was replaced in April). Its frontend pages are hidden while the judge is the focus; set `VITE_SHOW_EXTRAS=true` to show them.

**Persistence layer (all in one Postgres instance):**

| Store | Purpose |
|---|---|
| `users`, `decks`, `conversations` | User profiles, deck lists, named conversations |
| `cr_embeddings` (pgvector) | Comprehensive Rules RAG corpus |
| `card_embeddings` (pgvector) | Oracle text embeddings for synergy scoring |
| `cards` | Scryfall card cache (24 hr TTL) |
| `meta_snapshots` | MTGGoldfish tier data, written by APScheduler |
| LangGraph checkpoints | Conversation state across turns (AsyncPostgresSaver) |

---

## Tech stack

| Layer | Choice |
|---|---|
| Language | Python 3.12 |
| Web framework | FastAPI + Uvicorn |
| AI orchestration | LangGraph 0.2 |
| LLM / embeddings | OpenAI (`gpt-4o` / `gpt-4o-mini` tiered + `text-embedding-3-small`) |
| Database | PostgreSQL 16 + pgvector |
| ORM / migrations | SQLAlchemy 2.0 async + Alembic |
| Auth | Self-contained JWT (python-jose + passlib bcrypt) |
| Scheduling | APScheduler (meta sync) |
| Logging | structlog |
| Testing | pytest + pytest-asyncio |
| Container | Docker Compose (postgres:16-pgvector, redis:7, app) |

---

## Prerequisites

- Python 3.12
- Docker and Docker Compose
- An OpenAI API key

---

## Quickstart

### 1. Clone and configure

```bash
git clone <repo-url>
cd stack-sage-app
cp .env.example .env
```

Open `.env` and set at minimum:

```env
OPENAI_API_KEY=sk-...
SECRET_KEY=<output of: openssl rand -hex 32>
```

### 2. Start infrastructure

```bash
make docker-up
```

This starts `postgres:16-pgvector` on port 5432 and `redis:7` on port 6379. Wait for both health checks to pass:

```bash
docker compose ps   # all services should show "(healthy)"
```

### 3. Run migrations

```bash
make migrate
```

Creates all tables, enums, and the `vector` extension in Postgres.

### 4. Start the dev server

```bash
# Install dependencies first (if running outside Docker)
pip install -r requirements-dev.txt

make dev
# → http://localhost:8000
# → http://localhost:8000/docs  (interactive Swagger UI)
```

The app compiles the LangGraph graph and starts the APScheduler meta sync job on startup. You should see log lines for both in the console.

---

## Data seeding

These steps are optional for basic development but required for full agent functionality.

### Scryfall card cache

Seeds the `cards` table from Scryfall's bulk oracle-cards download (~85 MB, ~27k unique cards):

```bash
make seed-cards
```

Re-running is safe — uses `ON CONFLICT DO UPDATE`. Takes ~2 minutes on a typical connection.

### Comprehensive Rules corpus (CR RAG)

Required for the rules judge agent to cite actual CR sections.

1. Download the CR text file from [magic.wizards.com/en/rules](https://magic.wizards.com/en/rules)
2. Save it to `data/comprehensive_rules.txt`
3. Run the ingestor:

```bash
make ingest-cr
```

Chunks by rule number (`###.X` headers), embeds with `text-embedding-3-small`, upserts into `cr_embeddings`. Takes ~5 minutes and costs roughly **$0.05** in OpenAI embedding calls for the full CR.

### Card embeddings (synergy scorer)

Required for the deck builder's synergy scoring to work:

```bash
python -m stack_sage.services.card_embedder
```

Embeds oracle text for all cards in the `cards` table. Costs approximately **$0.50** to embed all ~27k cards. If budget is a concern, seed only the cards in the formats you play.

### Vector indexes (run once after seeding)

After bulk data is loaded, create IVFFlat indexes for fast similarity search:

```sql
-- docker compose exec postgres psql -U postgres stack_sage
CREATE INDEX ON card_embeddings USING ivfflat (embedding vector_cosine_ops) WITH (lists = 100);
CREATE INDEX ON cr_embeddings   USING ivfflat (embedding vector_cosine_ops) WITH (lists = 100);
```

These are intentionally excluded from migrations since they require seeded data to be useful (IVFFlat index quality degrades on empty or near-empty tables).

---

## Running tests

```bash
make test
```

Tests use a separate test database (`stack_sage_test`, configured in `pyproject.toml`). The LangGraph graph and all OpenAI calls are mocked — no API key is needed. The judge tests in `tests/judge/` run fully offline against the bundled CR text and `evals/data/cards.json`.

```bash
make test-cov    # with coverage report
```

The Postgres container from Docker Compose must be running. Test fixtures create and tear down all tables per session.

---

## API reference

Interactive docs at `http://localhost:8000/docs` when the server is running.

### Auth

| Method | Path | Description |
|---|---|---|
| `POST` | `/users/register` | Create a new user account |
| `POST` | `/auth/token` | Get a JWT (OAuth2 password flow — use email as `username`) |
| `GET` | `/users/me` | Current authenticated user |

**Register:**
```bash
curl -X POST http://localhost:8000/users/register \
  -H "Content-Type: application/json" \
  -d '{"email": "you@example.com", "password": "yourpassword"}'
```

**Get token:**
```bash
curl -X POST http://localhost:8000/auth/token \
  -d "username=you@example.com&password=yourpassword"
# → {"access_token": "eyJ...", "token_type": "bearer"}
```

All subsequent requests require `Authorization: Bearer <token>`.

---

### Conversations

| Method | Path | Description |
|---|---|---|
| `GET` | `/conversations` | List all conversations, newest first |
| `POST` | `/conversations` | Create a named conversation |
| `DELETE` | `/conversations/{id}` | Delete a conversation and its history |

Each conversation has a `thread_id` that LangGraph uses to restore state across turns. You can have multiple named conversations (e.g. "Pioneer deck help", "Rules questions").

---

### Decks

| Method | Path | Description |
|---|---|---|
| `GET` | `/decks` | List all decks for current user |
| `POST` | `/decks` | Create a deck (card-by-card) |
| `POST` | `/decks/import` | Import a deck from plain-text list |
| `GET` | `/decks/{id}` | Get a deck with full card list |
| `PATCH` | `/decks/{id}` | Update deck name, format, or description |
| `DELETE` | `/decks/{id}` | Delete a deck |

**Plain-text import format** (`POST /decks/import`):

```bash
curl -X POST http://localhost:8000/decks/import \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "name": "Mono-Red Burn",
    "format": "modern",
    "list": "4 Lightning Bolt\n4 Goblin Guide\n4 Eidolon of the Great Revel\n...\n\nSideboard\n3 Searing Blaze\n..."
  }'
```

The importer resolves each card name against the local Scryfall cache (live-fetching any misses), validates format legality, and creates the `deck` + `deck_cards` rows. Lines beginning with `Sideboard` or `//` switch the board context. Quantity prefixes `4x` and `4 ` are both accepted.

**Deck confirmation flow:**

When the deck builder agent suggests changes, those suggestions are streamed back as part of the response but are **not applied automatically**. To apply them, send a follow-up message in the same conversation:

```
"Yes, add those cards"
"Apply the suggestions"
"Go ahead and update the deck"
```

The `profile_writer` detects confirmation intent and writes the pending `DeckSuggestionResult` to the database. You can also reject with "never mind" or ask for alternatives.

---

### Chat

| Method | Path | Description |
|---|---|---|
| `POST` | `/chat/stream` | Send a message, receive SSE stream |

**Request body:**
```json
{
  "message": "Should I add Counterspell to my Pioneer control deck?",
  "conversation_id": "optional-uuid-to-continue-existing-conversation"
}
```

Omitting `conversation_id` auto-creates a new conversation. The returned `done` event includes the `conversation_id` to use for the next turn.

**SSE event types:**

| Event | Payload | When emitted |
|---|---|---|
| `agent_started` | `{"agent": "card search"}` | A sub-agent node begins |
| `token` | `{"content": "..."}` | Streamed token from response_assembler |
| `clarification` | `{"question": "...", "conversation_id": "..."}` | Gate triggered — graph suspended, send answer next |
| `done` | `{"conversation_id": "...", "thread_id": "..."}` | Graph completed successfully |
| `error` | `{"message": "..."}` | Unhandled error |

**Full curl example:**
```bash
TOKEN=$(curl -s -X POST http://localhost:8000/auth/token \
  -d "username=you@example.com&password=yourpassword" | jq -r .access_token)

# Start a new conversation
curl -N -X POST http://localhost:8000/chat/stream \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"message": "What does Lightning Bolt do and is it legal in Modern?"}'

# Continue that conversation (use conversation_id from the 'done' event)
curl -N -X POST http://localhost:8000/chat/stream \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"message": "Add 4 copies to my deck", "conversation_id": "<id from above>"}'
```

### Health

| Method | Path | Description |
|---|---|---|
| `GET` | `/health` | Liveness check + DB connectivity |

---

## Environment variables

All variables with defaults are documented in `.env.example`.

### Required

| Variable | Description |
|---|---|
| `OPENAI_API_KEY` | Required for all LLM + embedding calls |
| `SECRET_KEY` | JWT signing key — generate: `openssl rand -hex 32` |

### Model configuration

Agents are tiered by reasoning complexity. This lets you run cheap models at high frequency for routing and extraction while reserving expensive models for the reasoning-heavy nodes.

| Variable | Default | Used by |
|---|---|---|
| `OPENAI_HEAVY_MODEL` | `gpt-4o` | `rules_judge`, `response_assembler`, `clarification_gate` |
| `OPENAI_FAST_MODEL` | `gpt-4o-mini` | `supervisor`, `card_search`, `meta_analysis`, `deck_builder` |
| `OPENAI_EMBEDDING_MODEL` | `text-embedding-3-small` | All embedding pipelines |

To run entirely on `gpt-4o-mini` (e.g. for cost control during development), set both model vars to `gpt-4o-mini`.

### Database & infrastructure

| Variable | Default | Description |
|---|---|---|
| `DATABASE_URL` | `postgresql+asyncpg://postgres:postgres@localhost:5432/stack_sage` | Async Postgres DSN |
| `REDIS_URL` | `redis://localhost:6379/0` | Redis for rate limiting |

### Feature configuration

| Variable | Default | Description |
|---|---|---|
| `SCRYFALL_CACHE_TTL_HOURS` | `24` | How long cached card data is considered fresh |
| `CR_TXT_PATH` | `./data/comprehensive_rules.txt` | Path to the Wizards CR text file |
| `META_CACHE_TTL_HOURS` | `48` | Max age of meta snapshot before live fallback |
| `RATE_LIMIT_REQUESTS_PER_MINUTE` | `30` | Per-user rate limit on `/chat` endpoints |

---

## Project structure

```
stack-sage-app/
├── stack_sage/
│   ├── api/
│   │   ├── app.py                  # FastAPI app, lifespan, middleware wiring
│   │   ├── deps.py                 # get_current_user, get_db (swappable auth here)
│   │   ├── routers/
│   │   │   ├── auth.py             # /auth/token
│   │   │   ├── users.py            # /users/register, /users/me
│   │   │   ├── conversations.py    # /conversations CRUD
│   │   │   ├── decks.py            # /decks CRUD + /decks/import
│   │   │   ├── chat.py             # /chat/stream SSE endpoint
│   │   │   └── health.py           # /health
│   │   ├── schemas/
│   │   │   ├── auth.py             # RegisterRequest, TokenResponse
│   │   │   ├── chat.py             # ChatRequest, SSE event models
│   │   │   └── deck.py             # DeckImportRequest, DeckResponse
│   │   └── middleware/
│   │       ├── logging.py          # Request ID injection, timing
│   │       └── rate_limit.py       # Token-bucket limiter per user
│   ├── graph/
│   │   ├── state.py                # StackSageState TypedDict
│   │   ├── outputs.py              # Typed AgentOutput subclasses
│   │   ├── edges.py                # Conditional edge functions
│   │   ├── builder.py              # StateGraph compilation
│   │   └── checkpointer.py         # AsyncPostgresSaver factory
│   ├── agents/nodes/
│   │   ├── profile_loader.py       # Hydrate user state from DB (no LLM)
│   │   ├── clarification_gate.py   # LLM ambiguity classifier (heavy model)
│   │   ├── supervisor.py           # Intent classification + routing (fast model)
│   │   ├── card_search.py          # Scryfall lookup + LLM extraction (fast model)
│   │   ├── rules_judge.py          # CR RAG pipeline + ruling (heavy model)
│   │   ├── meta_analysis.py        # Cache-first meta data + synthesis (fast model)
│   │   ├── deck_builder.py         # Synergy scorer + curve analysis (fast model)
│   │   ├── response_assembler.py   # Merge outputs, tone calibration (heavy model)
│   │   └── profile_writer.py       # Persist state changes + deck confirmations
│   ├── tools/
│   │   ├── scryfall.py             # Scryfall API wrapper + cache + rate limiter
│   │   ├── cr_search.py            # pgvector CR similarity search
│   │   ├── synergy_scorer.py       # Centroid nearest-neighbor for synergies
│   │   └── meta_lookup.py          # Meta cache read + live MTGGoldfish fallback
│   ├── services/
│   │   ├── scryfall_seed.py        # Bulk card data seeder (make seed-cards)
│   │   ├── cr_ingestor.py          # CR text → embeddings pipeline (make ingest-cr)
│   │   ├── card_embedder.py        # Oracle text embedder
│   │   └── meta_sync.py            # APScheduler sync job (runs on app startup)
│   ├── db/
│   │   ├── session.py              # Async engine + session factory + get_db dep
│   │   └── models/                 # SQLAlchemy ORM models
│   │       ├── user.py             # User, UserPreferences
│   │       ├── conversation.py     # Conversation
│   │       ├── deck.py             # Deck, DeckCard
│   │       └── card.py             # Card, CardEmbedding, CRPassage, MetaSnapshot
│   ├── core/
│   │   ├── security.py             # JWT encode/decode, bcrypt hash/verify
│   │   └── logging.py              # structlog configuration
│   ├── config.py                   # Pydantic Settings (all env vars)
│   └── exceptions.py               # Domain exception hierarchy
├── alembic/
│   ├── env.py                      # Async Alembic env with DATABASE_URL override
│   └── versions/
│       └── 0001_initial_schema.py  # Full schema including vector tables + enums
├── tests/
│   ├── conftest.py                 # Async DB fixtures, mocked graph + OpenAI
│   ├── api/                        # Router integration tests
│   │   ├── test_auth.py
│   │   ├── test_chat.py
│   │   └── test_conversations.py
│   ├── agents/
│   │   └── test_supervisor.py
│   └── services/
│       └── test_scryfall.py
├── data/                           # CR text + bulk downloads (gitignored)
├── docker-compose.yml              # postgres:16-pgvector, redis:7, app
├── Dockerfile                      # Multi-stage, python:3.12-slim, non-root
├── Makefile                        # All dev targets
├── pyproject.toml                  # ruff, mypy, pytest config
├── requirements.txt
└── requirements-dev.txt
```

---

## Make targets

```bash
make dev               # Start uvicorn with hot reload on :8000
make migrate           # alembic upgrade head
make migrate-create    # Create a new autogenerated migration
make migrate-downgrade # Roll back one migration
make seed-cards        # Download + seed Scryfall bulk data
make ingest-cr         # Chunk + embed CR text into pgvector
make test              # Run full test suite
make test-cov          # Tests with coverage report
make lint              # ruff check
make format            # ruff format
make typecheck         # mypy
make docker-up         # docker compose up -d
make docker-down       # docker compose down
make docker-logs       # Follow app container logs
make docker-build      # Rebuild app image
make clean             # Remove __pycache__, .pytest_cache, etc.
```

---

## Skill level calibration

Stack Sage tracks user skill level (`new` / `casual` / `competitive`) and calibrates the response_assembler's tone accordingly:

| Level | Response style |
|---|---|
| `new` | Plain English, avoids jargon, defines terms inline, encouraging tone |
| `casual` | Balanced — correct MTG terminology without deep technical detail |
| `competitive` | Precise and technical, leads with CR citations, assumes stack/priority knowledge |

Skill level is set to `new` at registration. The `profile_writer` upgrades it automatically (never downgrades) when it detects competitive signals across a session — sideboard discussions, fetch land questions, tournament terminology.

---

## Conversation persistence

Each conversation maps to a LangGraph `thread_id`. The `AsyncPostgresSaver` checkpointer serializes full graph state to Postgres after every turn. When you send a follow-up message to the same `conversation_id`, the graph resumes with complete memory of the prior exchange — active deck, resolved format, cards discussed.

**Clarification loop:** When the gate decides a message is too ambiguous to route, it emits a `clarification` SSE event and the graph suspends at that node. Your next message to the same conversation resumes from the exact suspension point — the gate sees both the original message and your clarification in state.

**Deck confirmation loop:** Deck suggestions are held in `agent_outputs` in the checkpointed state. A follow-up message like "yes, apply those" triggers the `profile_writer` to read the pending `DeckSuggestionResult` and write the changes. The suggestions expire when the conversation ends or a new deck topic begins.

---

## Authentication

The current implementation is self-contained JWT (python-jose + passlib bcrypt). All auth logic flows through `get_current_user` in `api/deps.py`, which is the single swap point if you move to an external provider.

**Recommended upgrade path when a frontend is added:** [Supabase Auth](https://supabase.com/auth). It runs on Postgres (matching our stack), provides client SDKs for any frontend framework, and the migration is minimal — replace the JWT decode in `deps.py` with Supabase JWT verification and remove the `/auth/token` and `/users/register` routes in favor of Supabase's hosted endpoints. Everything else in the application is unchanged.

Until that point, the self-contained JWT is production-appropriate for a trusted-team or single-tenant deployment.

---

## Deployment

### Docker Compose (local / staging)

```bash
make docker-build
make docker-up
docker compose exec app alembic upgrade head
# Optional: seed data
docker compose exec app python -m stack_sage.services.scryfall_seed
```

### Railway / Render (production)

1. Set all variables from `.env.example` in the platform dashboard
2. Point `DATABASE_URL` at your managed Postgres instance
3. Point `REDIS_URL` at your managed Redis instance
4. Set `ENVIRONMENT=production` (enables JSON logging, disables SQL echo)
5. Push — the Dockerfile handles the multi-stage build automatically

The app runs a single Uvicorn worker by default. For higher throughput, increase `--workers` in the `Dockerfile` CMD. Note that the in-memory rate limiter is not shared across workers — if running multiple workers on the same host, the Redis-backed rate limiter should be wired in first (`REDIS_URL` is already available in config).

---

## Known limitations

**CORS is fully open.** `allow_origins=["*"]` is set in `app.py`. Lock this to your actual frontend origin before any non-trivial deployment.

**Rate limiter is in-memory.** The token-bucket limiter resets on restart and is not shared across multiple Uvicorn workers. This is fine for single-worker deployments; wire `REDIS_URL` into the limiter for multi-worker production.

**Meta sync parser is best-effort.** The MTGGoldfish HTML scraper uses regex and will break if their page structure changes. A paid meta API (MTGTop8, direct partnership) would be more robust at scale.

**Limited formats are out of scope.** The meta analysis agent covers Standard, Pioneer, Modern, Legacy, and Commander only. Draft/Sealed (17lands) is not currently supported.

**Deck import requires card names to be resolved.** The importer fetches unrecognized cards from Scryfall live. If Scryfall is unreachable and a card isn't in the local cache, that card is skipped with a warning rather than failing the whole import.

**No frontend.** This is a backend-only API. The SSE streaming interface works with any client that can consume `text/event-stream` — curl, Postman, or any chat UI you build.
