#!/bin/bash
# Convenience launcher for local development (without full Docker stack)
set -e
cd "$(dirname "$0")/.."

echo "==> Generating synthetic data..."
pip install -q duckdb 2>/dev/null || true
export DATABASE_PATH="${DATABASE_PATH:-data/analytics.duckdb}"
python scripts/generate_data.py

echo ""
echo "==> Start backend (terminal 1):"
echo "    cd backend && pip install -r requirements.txt"
echo "    export DATABASE_PATH=../data/analytics.duckdb"
echo "    uvicorn app.main:app --reload --port 8000"
echo ""
echo "==> Start frontend (terminal 2):"
echo "    cd frontend && pip install -r requirements.txt"
echo "    export BACKEND_URL=http://localhost:8000"
echo "    streamlit run app.py"
echo ""
echo "==> Or use Docker:"
echo "    docker compose up --build"
