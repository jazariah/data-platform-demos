#!/usr/bin/env bash
# Convenience wrapper: build images and start all services in the foreground.
set -euo pipefail
cd "$(dirname "$0")/.."
docker compose up --build "$@"
