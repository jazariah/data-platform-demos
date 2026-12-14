#!/usr/bin/env bash
# Stop the streaming-fraud stack. Data (Iceberg warehouse) is preserved.
# Use reset.sh for a full wipe.

set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
COMPOSE_FILE="$HERE/../compose/docker-compose.yml"

echo "==> docker compose down"
docker compose -f "$COMPOSE_FILE" down
echo "    (Iceberg warehouse and Flink jars preserved. Use reset.sh for a full wipe.)"
