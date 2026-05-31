.PHONY: up down logs test shell-backend shell-frontend clean

## Bring up both services (builds images if needed, streams logs)
up:
	docker compose up --build

## Run detached — useful if you want your terminal back
up-detached:
	docker compose up --build -d

## Stop and remove containers (volumes preserved)
down:
	docker compose down

## Stream logs from all services
logs:
	docker compose logs -f

## Stream logs for one service: make logs-backend / make logs-frontend
logs-backend:
	docker compose logs -f backend

logs-frontend:
	docker compose logs -f frontend

## Run the pytest suite inside the backend container
test:
	docker compose run --rm backend python -m pytest tests/ -v

## Open a shell in the backend container
shell-backend:
	docker compose exec backend bash

## Open a shell in the frontend container
shell-frontend:
	docker compose exec frontend bash

## Seed all 7 demo scenarios against the running backend
seed:
	python3 backend/scripts/seed.py

## Stop containers AND delete volumes (wipes the SQLite DB)
clean:
	docker compose down -v
