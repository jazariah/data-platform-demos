#!/usr/bin/env bash
# Wait until OpenSearch responds on localhost:9200 (useful when running generator on host).
set -euo pipefail
URL="${1:-http://localhost:9200}"
for i in $(seq 1 60); do
  if curl -sf "${URL}/_cluster/health?wait_for_status=yellow&timeout=5s" >/dev/null; then
    echo "OpenSearch is up: ${URL}"
    exit 0
  fi
  echo "attempt $i: waiting for OpenSearch…"
  sleep 2
done
echo "Timeout waiting for OpenSearch"
exit 1
