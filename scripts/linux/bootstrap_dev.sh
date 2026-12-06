#!/usr/bin/env bash
# Idempotent local development bootstrap for NEXUS AI (WSL2 / Linux).
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "$ROOT"

log() { printf '[nexus] %s\n' "$*"; }

require() {
  command -v "$1" >/dev/null 2>&1 || {
    printf '[nexus] ERROR: required command not found: %s\n' "$1" >&2
    exit 1
  }
}

require git
require curl

if ! command -v uv >/dev/null 2>&1; then
  log "installing uv"
  curl -LsSf https://astral.sh/uv/install.sh | sh
  export PATH="$HOME/.local/bin:$PATH"
fi

if [[ ! -f .env ]]; then
  log "creating .env from .env.example (change the API key before sharing)"
  cp .env.example .env
fi

log "syncing Python 3.12 environment"
uv sync --extra dev --extra ml

log "training baseline model"
uv run python -m ml.training.train \
  --output-dir artifacts/models \
  --tracking-uri "file:./mlruns"

if command -v docker >/dev/null 2>&1; then
  log "docker available: $(docker --version)"
else
  log "WARNING: docker not found; container workflows will not run"
fi

log "bootstrap complete. Next: make test && make run"
