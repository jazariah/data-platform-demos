.PHONY: up down logs seed schema-evolve

up:
	cp -n .env.example .env 2>/dev/null || true
	docker compose up -d --build

down:
	docker compose down

logs:
	docker compose logs -f backend generator dashboard

seed:
	curl -s -X POST http://localhost:8000/api/ingest/poll | python3 -m json.tool

schema-evolve:
	docker compose run --rm -e ICEBERG_REST_URI=http://iceberg-rest:8181 \
		-e S3_ENDPOINT=http://minio:9000 \
		iceberg-init python evolve_schema_example.py 2>/dev/null || \
		python iceberg/evolve_schema_example.py
