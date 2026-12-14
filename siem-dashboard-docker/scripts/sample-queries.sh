#!/usr/bin/env bash
# Quick sample queries against OpenSearch (requires curl + jq optional).
set -euo pipefail
BASE="${OPENSEARCH_URL:-http://localhost:9200}"
IDX="${INDEX_PATTERN:-security-logs-*}"

echo "== Top source IPs (last 15m) =="
curl -sS -X POST "${BASE}/${IDX}/_search" -H 'Content-Type: application/json' -d '{
  "size": 0,
  "query": {"range": {"@timestamp": {"gte": "now-15m"}}},
  "aggs": {"top_src": {"terms": {"field": "source_ip", "size": 10}}}
}' | python3 -m json.tool

echo
echo "== Malware counts by hostname =="
curl -sS -X POST "${BASE}/${IDX}/_search" -H 'Content-Type: application/json' -d '{
  "size": 0,
  "query": {"term": {"event_type": "malware_alert"}},
  "aggs": {"by_host": {"terms": {"field": "hostname", "size": 10}}}
}' | python3 -m json.tool
