# The same commands for the web app (npm) and the worker (uv). `make` lists them.
.DEFAULT_GOAL := help
.PHONY: help setup dev stop check test test-web test-worker test-browser demo

help: ## List the commands
	@grep -E '^[a-z-]+:.*##' $(MAKEFILE_LIST) | sed -E 's/:.*## /\t/' | expand -t 14

setup: ## Install everything
	npm ci
	cd worker && uv sync --locked

dev: ## Start Temporal and the worker, then the web app
	docker compose up --detach --build
	npm run dev

stop: ## Stop Temporal and the worker, and keep their data
	docker compose down

check: ## Look for mistakes without running anything
	npm run lint
	npm run typecheck
	cd worker && uv run ruff check . && uv run ruff format --check .

test: test-web test-worker ## Run the unit and workflow tests (make -j2 runs both at once)

test-web:
	npm test

test-worker:
	cd worker && uv run pytest

test-browser: ## Test the built web app in every browser
	npm run test:browser

demo: ## Show a workflow surviving the loss of everything but its database
	./scripts/restart-demo.sh
