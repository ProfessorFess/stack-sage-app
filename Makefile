.PHONY: dev migrate migrate-create migrate-downgrade seed seed-cards ingest-cr \
        test lint format typecheck docker-up docker-down docker-logs clean

# ── Dev server ────────────────────────────────────────────────────────────────
dev:
	uvicorn stack_sage.api.app:app --reload --host 0.0.0.0 --port 8000

# ── Database migrations ───────────────────────────────────────────────────────
migrate:
	alembic upgrade head

migrate-create:
	@read -p "Migration message: " msg; alembic revision --autogenerate -m "$$msg"

migrate-downgrade:
	alembic downgrade -1

# ── Data seeding ──────────────────────────────────────────────────────────────
seed: seed-cards

seed-cards:
	python -m stack_sage.services.scryfall_seed

ingest-cr:
	python -m stack_sage.services.cr_ingestor

# ── Tests ─────────────────────────────────────────────────────────────────────
test:
	pytest -v

test-cov:
	pytest -v --cov=stack_sage --cov-report=term-missing

# ── Code quality ──────────────────────────────────────────────────────────────
lint:
	ruff check stack_sage tests

format:
	ruff format stack_sage tests

typecheck:
	mypy stack_sage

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
