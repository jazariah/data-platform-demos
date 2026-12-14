#!/bin/sh
# Wait for MinIO S3 API, then create the bucket used as the Iceberg warehouse root.
set -eu

echo "Waiting for MinIO..."
until mc alias set local http://minio:9000 minioadmin minioadmin >/dev/null 2>&1; do
  sleep 1
done

echo "Creating bucket iceberg-warehouse (idempotent)..."
mc mb local/iceberg-warehouse --ignore-existing

echo "MinIO init complete."
