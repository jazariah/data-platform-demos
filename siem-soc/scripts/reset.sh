#!/usr/bin/env bash
# Full wipe — containers gone, volumes gone, all bind-mounted data wiped.
# Flink connector jars in flink/lib/ are KEPT (they take a minute to download).
# Ollama model in data/ollama/ is KEPT unless you also pass --nuke-llm.

set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT="$(cd "$HERE/.." && pwd)"
COMPOSE_FILE="$ROOT/compose/docker-compose.yml"

NUKE_LLM=0
for arg in "$@"; do
  case "$arg" in
    --nuke-llm) NUKE_LLM=1 ;;
  esac
done

echo "==> docker compose down -v"
docker compose -f "$COMPOSE_FILE" down -v --remove-orphans

echo "==> Wiping Iceberg warehouse contents ($ROOT/data/warehouse/*)"
find "$ROOT/data/warehouse" -mindepth 1 -delete 2>/dev/null || true
touch "$ROOT/data/warehouse/.gitkeep"

echo "==> Wiping HBase data ($ROOT/data/hbase/*)"
find "$ROOT/data/hbase" -mindepth 1 -delete 2>/dev/null || true
touch "$ROOT/data/hbase/.gitkeep"

if [[ $NUKE_LLM -eq 1 ]]; then
  echo "==> Wiping Ollama model cache ($ROOT/data/ollama/*)  [--nuke-llm]"
  rm -rf "$ROOT/data/ollama" 2>/dev/null || true
fi

echo "==> Reset complete. Run scripts/up.sh to start fresh."
