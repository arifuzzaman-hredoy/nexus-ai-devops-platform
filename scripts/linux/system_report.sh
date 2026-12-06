#!/usr/bin/env bash
# Human-readable host report used during environment audits.
set -euo pipefail

API_URL="${1:-}"

section() { printf '\n## %s\n' "$*"; }

section "Host"
printf 'hostname: %s\n' "$(hostname)"
printf 'kernel:   %s\n' "$(uname -srm)"
printf 'uptime:   %s\n' "$(uptime -p 2>/dev/null || uptime)"

section "CPU / memory"
nproc
free -h 2>/dev/null || true

section "Disk"
df -h / /home 2>/dev/null || df -h /

section "Top CPU processes"
ps -eo pid,comm,%cpu,%mem --sort=-%cpu 2>/dev/null | head -n 6 || true

section "Docker"
if command -v docker >/dev/null 2>&1; then
  docker info --format 'server={{.ServerVersion}} driver={{.Driver}}' 2>/dev/null || echo "daemon unavailable"
  docker ps --format '{{.Names}}\t{{.Status}}' 2>/dev/null | head -n 10 || true
else
  echo "docker not installed"
fi

if [[ -n "$API_URL" ]]; then
  section "NEXUS API"
  curl -fsS --max-time 5 "${API_URL%/}/health/ready" || echo "API not reachable at $API_URL"
  printf '\n'
fi
