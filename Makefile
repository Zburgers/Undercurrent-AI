.PHONY: up down logs migrate test-api test-web lint-api lint-web format-api memory

up:
	docker compose up --build
down:
	docker compose down
logs:
	docker compose logs -f
migrate:
	docker compose exec api alembic upgrade head
test-api:
	docker compose exec api pytest
test-web:
	docker compose exec frontend npm test
lint-api:
	docker compose exec api ruff check .
lint-web:
	docker compose exec frontend npm run lint
format-api:
	docker compose exec api ruff format .
memory:
	@echo "Update docs/PROJECT_MEMORY.md before stopping."
