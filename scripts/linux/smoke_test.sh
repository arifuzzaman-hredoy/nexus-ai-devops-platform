#!/usr/bin/env bash
# Deployment smoke test: liveness, readiness, RAG stats, metrics.
set -euo pipefail

BASE_URL="${1:-http://localhost:8000}"
RETRIES="${2:-10}"
SLEEP="${3:-3}"

check() {
  local path="$1" expected="$2"
  local status
  status="$(curl -s -o /dev/null -w '%{http_code}' --max-time 5 "${BASE_URL}${path}")"
  if [[ "$status" != "$expected" ]]; then
    echo "FAIL ${path} -> ${status} (expected ${expected})" >&2
    return 1
  fi
  echo "PASS ${path} -> ${status}"
}

for attempt in $(seq 1 "$RETRIES"); do
  if curl -fsS --max-time 3 "${BASE_URL}/health/live" >/dev/null 2>&1; then
    break
  fi
  echo "waiting for API (${attempt}/${RETRIES})..."
  sleep "$SLEEP"
done

check "/health/live" 200
check "/health/ready" 200
check "/api/v1/rag/stats" 200
check "/api/v1/predictions/model" 200
check "/metrics" 200

echo "smoke test passed against ${BASE_URL}"
