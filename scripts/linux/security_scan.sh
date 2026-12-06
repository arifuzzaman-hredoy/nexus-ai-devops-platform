#!/usr/bin/env bash
# Run the available security scanners and fail on HIGH/CRITICAL findings.
set -uo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "$ROOT"

STATUS=0
have() { command -v "$1" >/dev/null 2>&1; }

if have trivy; then
  echo "== trivy: filesystem (vulnerabilities + secrets) =="
  trivy fs --scanners vuln,secret,misconfig --severity HIGH,CRITICAL --exit-code 1 . || STATUS=1
  echo "== trivy: kubernetes manifests =="
  trivy config --severity HIGH,CRITICAL --exit-code 1 infra/kubernetes infra/helm || STATUS=1
else
  echo "SKIP trivy (not installed)"
fi

if have checkov; then
  echo "== checkov: terraform =="
  checkov -d infra/terraform --compact --quiet || STATUS=1
else
  echo "SKIP checkov (not installed)"
fi

if have pip-audit; then
  echo "== pip-audit =="
  pip-audit -r requirements.txt || STATUS=1
else
  echo "SKIP pip-audit (not installed)"
fi

if have gitleaks; then
  echo "== gitleaks =="
  gitleaks detect --no-banner --redact || STATUS=1
else
  echo "SKIP gitleaks (not installed)"
fi

if [[ "$STATUS" -ne 0 ]]; then
  echo "security scan reported findings" >&2
  exit 1
fi
echo "security scan passed (available scanners)"
