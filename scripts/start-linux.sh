#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"

cd "${PROJECT_ROOT}"
docker compose up --build -d

echo "App started. Checking endpoints..."
for _ in {1..20}; do
  if curl -fsS "http://127.0.0.1:8000/api/health" >/dev/null 2>&1; then
    break
  fi
  sleep 1
done
curl -fsS "http://127.0.0.1:8000/" >/dev/null
curl -fsS "http://127.0.0.1:8000/api/health"
echo
echo "Done. Open http://127.0.0.1:8000"
