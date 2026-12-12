# Policy Pulse AI developer targets. Run `make` to list them.
# Windows without make: the same commands are in TESTING.md.

PY ?= python
.DEFAULT_GOAL := help
.PHONY: help install run run-web lint typecheck test test-unit test-integration security eval e2e verify up down clean

help:  ## Show this help
	@grep -E '^[a-z0-9-]+:.*?## ' $(MAKEFILE_LIST) | awk 'BEGIN {FS = ":.*?## "}; {printf "  %-18s %s\n", $$1, $$2}'

install:  ## Install pinned backend and frontend dependencies
	$(PY) -m pip install -c requirements.lock -e ".[dev]"
	cd web && npm ci

run:  ## API on http://127.0.0.1:8011
	$(PY) -m uvicorn policy_ai.api.main:create_app --factory --host 127.0.0.1 --port 8011

run-web:  ## Web app on http://localhost:3000 (needs the API)
	cd web && npm run dev

lint:  ## Ruff and ESLint
	$(PY) -m ruff check app tests scripts
	cd web && npm run lint

typecheck:  ## mypy and tsc
	$(PY) -m mypy app
	cd web && npm run typecheck

test:  ## All Python tests
	$(PY) -m pytest tests

test-unit:  ## Unit tests only
	$(PY) -m pytest tests/unit

test-integration:  ## Integration tests only
	$(PY) -m pytest tests/integration

security:  ## Security tests and dependency audits (needs network and uv)
	$(PY) -m pytest tests/security
	uvx pip-audit -r requirements.lock --no-deps --disable-pip
	cd web && npm audit

eval:  ## Both evaluation sets -> eval/results/
	$(PY) scripts/run_eval.py
	$(PY) scripts/run_eval.py --dataset eval/datasets/near_miss_v1.jsonl --out eval/results/near_miss.json

e2e:  ## Browser and accessibility tests (first: cd web && npx playwright install chromium)
	cd web && npm run e2e

verify: lint typecheck test e2e  ## Everything except audits and Docker

up:  ## Build and run the Docker stack
	docker compose up --build

down:  ## Stop the Docker stack (keeps its data)
	docker compose down

clean:  ## Remove caches and build output
	find . -type d \( -name node_modules -o -name .venv \) -prune -o -type d -name __pycache__ -exec rm -rf {} +
	rm -rf .pytest_cache .ruff_cache .mypy_cache dist build web/.next web/test-results
