.PHONY: dev fe fe-install migrate migrate-create migrate-downgrade seed seed-cards ingest-cr \
        update-rules update-rules-check update-data \
        test test-cov lint format typecheck docker-up docker-down docker-logs clean \
        bench-data bench-smoke bench bench-report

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
	uv run pytest -q --cov=stack_sage --cov=evals --cov-report=term-missing:skip-covered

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

# ── Stack Sage Bench (see evals/bench/README.md) ──────────────────────────────
# Spend is metered into .overnight/spend-bench.json and capped by STACK_SAGE_CAP_USD (default 20).
bench-data:
	uv run python -m evals.bench.rulesguru snapshot
	uv run python -m evals.bench.rulesguru items
	uv run python -m evals.bench.rulesguru variants 100
	uv run python -m evals.bench.rulesguru variant-items
	uv run python -m evals.bench.rulings select
	uv run python -m evals.bench.rulings build 500
	uv run python -m evals.bench.datasets
	uv run python -m evals.bench.warm_cards

bench-smoke:
	uv run python -m evals.bench.run set=rulesguru subset=smoke tag=smoke

bench:
	bash evals/bench/pipeline.sh

bench-report:
	uv run python -m evals.bench.report
