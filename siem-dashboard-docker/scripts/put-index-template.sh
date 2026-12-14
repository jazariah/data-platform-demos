#!/usr/bin/env bash
# Apply the composable index template via curl (optional if generator already did it).
set -euo pipefail
BASE="${OPENSEARCH_URL:-http://localhost:9200}"
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
curl -sS -X PUT "${BASE}/_index_template/security-logs-template" \
  -H 'Content-Type: application/json' \
  -d @"${ROOT}/config/index-template.json" | python3 -m json.tool
echo
