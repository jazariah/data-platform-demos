.PHONY: help up down build data logs pull-model

help:
	@echo "AI SQL Assistant — commands"
	@echo "  make up          Start all services (Docker Compose)"
	@echo "  make down        Stop services"
	@echo "  make build       Rebuild images"
	@echo "  make data        Regenerate synthetic DuckDB data"
	@echo "  make pull-model  Pull default Ollama model (mistral)"
	@echo "  make logs        Follow container logs"

up:
	cp -n .env.example .env 2>/dev/null || true
	docker compose up --build

down:
	docker compose down

build:
	docker compose build

data:
	pip install duckdb && DATABASE_PATH=data/analytics.duckdb python scripts/generate_data.py

pull-model:
	docker compose exec ollama ollama pull mistral

logs:
	docker compose logs -f
