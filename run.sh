#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"

if [ "${1:-}" = "--watch" ]; then
    echo "[dev] Starting backend (uvicorn --reload)..."
    cd "$SCRIPT_DIR/backend" && PYTHONPATH="$SCRIPT_DIR" uv run uvicorn backend.main:app --host 127.0.0.1 --port 8000 --reload &
    BACKEND_PID=$!

    echo "[dev] Starting frontend (Vite HMR)..."
    cd "$SCRIPT_DIR/frontend" && npm run dev &
    FRONTEND_PID=$!

    trap "kill $BACKEND_PID $FRONTEND_PID 2>/dev/null" EXIT

    echo "[dev] Backend:  http://127.0.0.1:8000"
    echo "[dev] Frontend: http://127.0.0.1:5173"
    wait
else
    echo "[prod] Building frontend..."
    cd "$SCRIPT_DIR/frontend" && npm run build

    echo "[prod] Starting backend..."
    cd "$SCRIPT_DIR/backend" && PYTHONPATH="$SCRIPT_DIR" exec uv run uvicorn backend.main:app --host 127.0.0.1 --port 8000
fi
