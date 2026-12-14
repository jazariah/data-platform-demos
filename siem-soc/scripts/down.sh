#!/usr/bin/env bash
# Stop the siem-soc stack. Data (Iceberg warehouse, HBase, Ollama model) preserved.
# Use reset.sh for a full wipe.

set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
COMPOSE_FILE="$HERE/../compose/docker-compose.yml"

echo "==> docker compose down"
docker compose -f "$COMPOSE_FILE" down
echo "    (Iceberg, HBase, Ollama model, and Flink jars preserved. Use reset.sh for a full wipe.)"
