#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

echo "==> Healthcare Demo Setup"
cp -n .env.example .env 2>/dev/null || true

echo "==> Starting Docker Compose stack..."
docker compose up -d --build

echo "==> Waiting for services..."
for i in {1..60}; do
  if curl -sf http://localhost:8000/health >/dev/null 2>&1; then
    echo "Backend ready."
    break
  fi
  sleep 3
done

echo ""
echo "============================================"
echo "  Healthcare Interoperability Demo Ready"
echo "============================================"
echo "  Dashboard:  http://localhost:8501"
echo "  API docs:   http://localhost:8000/docs"
echo "  Generator:  http://localhost:8090/docs"
echo "  NiFi:       https://localhost:8443/nifi"
echo "  MinIO:      http://localhost:9001"
echo "============================================"
