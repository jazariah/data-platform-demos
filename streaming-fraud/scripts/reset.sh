#!/usr/bin/env bash
# Full wipe — containers gone, volumes gone, Iceberg warehouse gone.
# Flink connector jars in flink/lib/ are kept (they take a minute to download).

set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT="$(cd "$HERE/.." && pwd)"
COMPOSE_FILE="$ROOT/compose/docker-compose.yml"

echo "==> docker compose down -v"
docker compose -f "$COMPOSE_FILE" down -v --remove-orphans

echo "==> Wiping Iceberg warehouse contents ($ROOT/data/warehouse/*)"
# Preserve the directory itself so the Docker bind mount stays valid on next up.
find "$ROOT/data/warehouse" -mindepth 1 -delete 2>/dev/null || true
touch "$ROOT/data/warehouse/.gitkeep"

echo "==> Reset complete. Run scripts/up.sh to start fresh."
