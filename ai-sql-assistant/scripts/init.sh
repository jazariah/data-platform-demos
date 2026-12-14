#!/bin/sh
# Initialize DuckDB with synthetic data (used by Docker data-init service)
set -e

echo "==> AI SQL Assistant — data initialization"
pip install -q duckdb
python /scripts/generate_data.py
echo "==> Data init complete"
