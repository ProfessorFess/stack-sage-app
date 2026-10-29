.PHONY: dev fe fe-install migrate migrate-create migrate-downgrade seed seed-cards ingest-cr \
        update-rules update-rules-check update-data \
        test lint format typecheck docker-up docker-down docker-logs clean

# ── Dev servers ───────────────────────────────────────────────────────────────
dev:
	uv run uvicorn stack_sage.api.app:app --reload --host 0.0.0.0 --port 8000

fe-install:
	cd frontend && npm install

fe:
	cd frontend && npm run dev

# ── Database migrations ───────────────────────────────────────────────────────
migrate:
	uv run alembic upgrade head

migrate-create:
	@read -p "Migration message: " msg; uv run alembic revision --autogenerate -m "$$msg"

migrate-downgrade:
	uv run alembic downgrade -1

# ── Data seeding ──────────────────────────────────────────────────────────────
seed: seed-cards

seed-cards:
	uv run python -m stack_sage.services.scryfall_seed

ingest-cr:
	uv run python -m stack_sage.services.cr_ingestor

# Download the newest Comprehensive Rules if there is one, show what changed, and
# re-embed only the changed rules. Safe to run any time. Optional: URL=<txt link>
update-rules:
	uv run python -m stack_sage.services.rules_update $(if $(URL),--url "$(URL)",)

# Report whether Wizards has published a newer Comprehensive Rules; changes nothing
update-rules-check:
	uv run python -m stack_sage.services.rules_update --check

# Rules plus a fresh Scryfall card table
update-data: update-rules seed-cards

# ── Tests ─────────────────────────────────────────────────────────────────────
test:
	uv run pytest -v

test-cov:
	uv run pytest -v --cov=stack_sage --cov-report=term-missing

# ── Code quality ──────────────────────────────────────────────────────────────
lint:
	uv run ruff check stack_sage tests

format:
	uv run ruff format stack_sage tests

typecheck:
	uv run mypy stack_sage

# ── Docker ────────────────────────────────────────────────────────────────────
docker-up:
	docker compose up -d

docker-down:
	docker compose down

docker-logs:
	docker compose logs -f app

docker-build:
	docker compose build

# ── Cleanup ───────────────────────────────────────────────────────────────────
clean:
	find . -type d -name __pycache__ -exec rm -rf {} +
	find . -type f -name "*.pyc" -delete
	find . -type d -name ".pytest_cache" -exec rm -rf {} +
	find . -type d -name ".mypy_cache" -exec rm -rf {} +
