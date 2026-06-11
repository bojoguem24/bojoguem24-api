.PHONY: install dev test test-cov lint format migrate seed \
        docker-up docker-down docker-logs clean

PYTHON  := .venv/bin/python
PYTEST  := .venv/bin/pytest
RUFF    := .venv/bin/ruff
MYPY    := .venv/bin/mypy
UVICORN := .venv/bin/uvicorn

# ── local setup ────────────────────────────────────────────────────────────────

install:
	python3 -m venv .venv
	$(PYTHON) -m pip install --upgrade pip
	$(PYTHON) -m pip install -e ".[dev]"

dev:
	$(UVICORN) src.main:app --reload --host 0.0.0.0 --port 8000

# ── testing ────────────────────────────────────────────────────────────────────

test:
	$(PYTEST) -v

test-cov:
	$(PYTEST) --cov=src --cov-report=html --cov-report=term-missing

# ── code quality ───────────────────────────────────────────────────────────────

lint:
	$(RUFF) check src/ tests/
	$(MYPY) src/

format:
	$(RUFF) format src/ tests/
	$(RUFF) check --fix src/ tests/

# ── docker operations ──────────────────────────────────────────────────────────

docker-up:
	docker-compose -f docker-compose.dev.yml up -d

docker-down:
	docker-compose -f docker-compose.dev.yml down

docker-logs:
	docker-compose -f docker-compose.dev.yml logs -f api

migrate:
	docker exec -it bojoguem24-api alembic upgrade head

seed:
	docker exec -it bojoguem24-api python scripts/seed.py

# ── cleanup ────────────────────────────────────────────────────────────────────

clean:
	rm -rf .venv htmlcov .coverage .pytest_cache .ruff_cache .mypy_cache
	find . -type d -name __pycache__ -exec rm -rf {} + 2>/dev/null; true
	find . -name "*.pyc" -delete
