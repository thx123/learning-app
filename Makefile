# The same commands for the web app (npm), and the API and the worker (uv). `make` lists them.
.DEFAULT_GOAL := help
.PHONY: help setup dev stop database types check check-private test test-private test-web test-api test-worker test-browser check-reminders check-drafting demo

help: ## List the commands
	@grep -E '^[a-z-]+:.*##' $(MAKEFILE_LIST) | sed -E 's/:.*## /\t/' | expand -t 17

setup: ## Install everything
	npm ci
	cd api && uv sync --locked
	cd worker && uv sync --locked
	git config core.hooksPath .githooks

dev: ## Start Temporal, the worker and the API, then the web app
	docker compose up --detach --build --wait
	npm run dev

stop: ## Stop everything in Docker, and keep the data
	docker compose down

database: # What the tests need. `up` alone would not wait for the databases to be made.
	docker compose up --detach --wait postgres
	docker compose run --rm create-app-databases

types: ## Describe the API again, and make the web app's types from it
	cd api && uv run python -m learning_api.openapi > openapi.json
	npm run api-types

check-private: ## Look for personal details and keys
	./scripts/check-private.sh

check: check-private ## Look for mistakes without running anything
	npm run lint
	npm run typecheck
	npm run api-types -- --check
	cd api && uv run ruff check . && uv run ruff format --check .
	cd worker && uv run ruff check . && uv run ruff format --check .

test: test-private test-web test-api test-worker ## Run the unit, API and workflow tests (make -j4 runs them at once)

test-private:
	./scripts/check-private.test.sh

test-web:
	npm test

test-api: database
	cd api && uv run pytest

test-worker:
	cd worker && uv run pytest

test-browser: database ## Test the built web app in every browser
	npm run test:browser

check-reminders: ## Check that an answer reaches its workflow, even if Temporal was down
	./scripts/check-reminders.sh

check-drafting: ## Check that AI's lessons arrive, even if everything stops halfway
	./scripts/check-drafting.sh

demo: ## Show a workflow surviving the loss of everything but its database
	./scripts/restart-demo.sh
