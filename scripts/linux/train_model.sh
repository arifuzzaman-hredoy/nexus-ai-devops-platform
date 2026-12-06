#!/usr/bin/env bash
# Train the incident severity model with local MLflow file tracking.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "$ROOT"

TRACKING_URI="${1:-file:./mlruns}"
uv run python -m ml.training.train \
  --output-dir artifacts/models \
  --tracking-uri "$TRACKING_URI"
