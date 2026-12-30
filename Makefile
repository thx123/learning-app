# The same commands for the web app (npm), and the API and the worker (uv). `make` lists them.
.DEFAULT_GOAL := help
.PHONY: help dev stop reset demo-crash check test types

help: ## List the commands
	@grep -E '^[a-z-]+:.*##' $(MAKEFILE_LIST) | sed -E 's/:.*## /\t/' | expand -t 14

dev: node_modules/.package-lock.json ## Start the app, and make a link to try it
	docker compose up --detach --build --wait
	@link=$$(docker compose exec -T api python -m learning_api.demo add "make dev, $$(date '+%F %T')" --days 7) && \
	link=$$(echo "$$link" | sed -n 1p) && \
	printf '\nWhen it says Ready below, open:\n\n  Try the app         %s\n  See the workflows   http://localhost:8080 (Temporal)\n                      One starts when AI drafts a lesson, or you choose Review changes.\n\n' "$$link" && \
	DEMO_LINK="$$link" TEMPORAL_UI=http://localhost:8080 npm run dev

stop: ## Stop everything in Docker, and keep the data
	docker compose down

reset: ## Delete all courses, answers and workflows, after asking
	@printf 'This deletes every account, studio course, answer and workflow on this computer. Type yes to go on: '; \
	read -r answer; \
	if [ "$$answer" = yes ]; then docker compose down --volumes; else echo 'Nothing was deleted.'; fi

demo-crash: ## Crash everything, and watch a workflow carry on
	./scripts/demo-crash.sh

check: node_modules/.package-lock.json ## Look for mistakes, personal details and keys
	./scripts/check-private.sh
	npm run lint
	npm run typecheck
	npm run api-types -- --check
	cd api && uv run ruff check . && uv run ruff format --check .
	cd worker && uv run ruff check . && uv run ruff format --check .

test: node_modules/.package-lock.json ## Run every test, also in the browsers (about 3 minutes)
	./scripts/check-private.test.sh
	npm test
	cd worker && uv run pytest
	docker compose up --detach --wait postgres
	docker compose run --rm create-app-databases # `up` alone would not wait for the databases.
	cd api && uv run pytest
	npx playwright install
	npm run test:browser

types: node_modules/.package-lock.json ## Describe the API again, and make the web app's types from it
	cd api && uv run python -m learning_api.openapi > openapi.json
	npm run api-types

# npm writes this file, so it is older than package-lock.json when something has to be installed.
node_modules/.package-lock.json: package-lock.json
	npm ci
	git config core.hooksPath .githooks # Looks for personal details before each commit.
	@touch $@
