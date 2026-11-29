#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
TARGET="${1:-all}"

usage() {
    echo "Usage: $0 [all|backend|edge|web]"
    exit 1
}

run_backend() {
    echo "=== Running Backend Tests ==="
    local py="$ROOT_DIR/backend/.venv/bin/python"
    if [ ! -x "$py" ]; then
        echo "Backend test environment not found at backend/.venv." >&2
        echo "Set it up with: python3 -m venv backend/.venv && backend/.venv/bin/pip install -r backend/requirements-dev.txt" >&2
        exit 1
    fi
    "$py" -m pytest "$ROOT_DIR/backend/tests" -v
}

run_edge() {
    echo "=== Running Edge Device Tests ==="
    local py="$ROOT_DIR/edge_device/venv/bin/python"
    if [ ! -x "$py" ]; then
        echo "Edge virtual environment not found at edge_device/venv." >&2
        echo "Set it up with: python3 -m venv edge_device/venv && edge_device/venv/bin/pip install -r edge_device/requirements.txt" >&2
        exit 1
    fi
    (cd "$ROOT_DIR/edge_device" && "$py" -m unittest discover -s tests -v)
}

run_web() {
    echo "=== Running Web App Checks (test, lint, typecheck, build) ==="
    if [ ! -d "$ROOT_DIR/web_app/node_modules" ]; then
        echo "Web dependencies not found at web_app/node_modules." >&2
        echo "Set it up with: cd web_app && npm install" >&2
        exit 1
    fi
    (cd "$ROOT_DIR/web_app" && npm test && npm run lint && npm run typecheck && npm run build)
}

case "$TARGET" in
    all)
        run_backend
        run_edge
        run_web
        echo "=== All local test suites passed ==="
        ;;
    backend)
        run_backend
        ;;
    edge)
        run_edge
        ;;
    web)
        run_web
        ;;
    *)
        usage
        ;;
esac
