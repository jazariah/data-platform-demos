#!/usr/bin/env bash
# Deploy NiFi flow from host (use if auto-deploy container fails)
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

source .env 2>/dev/null || true

export NIFI_URL="${NIFI_URL:-https://localhost:8443}"
export NIFI_USER="${NIFI_USER:-admin}"
export NIFI_PASSWORD="${NIFI_PASSWORD:-ctsBtRBKHRAx69EqUghvvgavvUtlXDee}"
export ICEBERG_REST_URI="${ICEBERG_REST_URI:-http://localhost:8181}"
export S3_ENDPOINT="${S3_ENDPOINT:-http://localhost:9000}"
export AWS_ACCESS_KEY_ID="${MINIO_ROOT_USER:-minioadmin}"
export AWS_SECRET_ACCESS_KEY="${MINIO_ROOT_PASSWORD:-minioadmin}"

echo "Deploying NiFi flow to ${NIFI_URL} ..."

docker compose run --rm \
  -e NIFI_URL="https://host.docker.internal:8443" \
  -e NIFI_USER \
  -e NIFI_PASSWORD \
  -e ICEBERG_REST_URI="http://iceberg-rest:8181" \
  -e S3_ENDPOINT="http://minio:9000" \
  -e AWS_ACCESS_KEY_ID \
  -e AWS_SECRET_ACCESS_KEY \
  -e CATALOG_WAREHOUSE="s3://healthcare-warehouse/" \
  --add-host=host.docker.internal:host-gateway \
  nifi-flow-deploy

echo "Done. Open https://localhost:8443/nifi and look for 'Healthcare Ingestion' process group."
