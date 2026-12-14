#!/usr/bin/env bash
# Bring up the demo stack (OpenSearch + Dashboards + generator). Optional API via profile.
set -euo pipefail
cd "$(dirname "$0")"
docker compose up -d --build "$@"
