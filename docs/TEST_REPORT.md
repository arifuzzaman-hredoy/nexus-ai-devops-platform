# Test report — NEXUS AI

**Date:** 2026-12-06
**Environment:** Windows 11 Pro, 12 vCPU, 13.8 GB RAM, Python 3.12.16,
Docker 29.9.2, Node 22.22.0, Terraform 1.15.9, Helm 4.3.0, kubectl 1.37.0.
**Verdict:** PASS for unit/integration, static analysis, rendering and local
runtime. Cloud apply and Ansible execution were not attempted (no approval / no
binary).

---

## 1. Python test suite

Command:

```powershell
$env:UV_CACHE_DIR="$PWD\.uv-cache"
.\.venv\Scripts\python.exe -m pytest
```

Result: **58 passed**, 0 failed, 0 skipped, 6.9 s.

| Test module | Tests | Focus |
| --- | --- | --- |
| `automation/tests/test_audit.py` | 2 | permission/owner audit and JSON report |
| `automation/tests/test_backup.py` | 4 | zip layout, manifest, SHA-256, traversal-safe names |
| `automation/tests/test_cleanup.py` | 5 | dry-run default, age/size guards, destructive-op refusal |
| `automation/tests/test_cli.py` | 4 | CLI dispatch and exit codes |
| `automation/tests/test_healthcheck.py` | 3 | HTTP probe and failure reporting |
| `automation/tests/test_log_analyzer.py` | 4 | log parsing and error aggregation |
| `ml/tests/test_training.py` | 3 | metric floor, artifact/metadata contract, prediction shape |
| `services/api/tests/test_health.py` | 8 | live/ready, degraded paths, headers |
| `services/api/tests/test_incidents.py` | 10 | CRUD, validation, filters, analysis snapshot |
| `services/api/tests/test_predictions.py` | 4 | model info, schema validation, probabilities |
| `services/api/tests/test_rag.py` | 6 | ingest, retrieval, citations, stats, providers |
| `services/api/tests/test_security.py` | 5 | auth 401, API-key match, body limit, CORS |
| **Total** | **58** | |

Coverage:

```powershell
.\.venv\Scripts\python.exe -m pytest --cov=services/api/app `
  --cov=automation/nexus_automation --cov=ml --cov-report=term
```

`TOTAL 1582 statements, 294 missed, 296 branches, 67 partial → 78%`.
29 modules are fully covered. Lower-coverage areas: CLI `__main__`, audit
filesystem branches, MLflow logging path, health degraded branches.

Two real defects were found and fixed during the first run (not test errors):
Windows path separators in backup archives, and a missing metadata key.

## 2. Static analysis

| Command | Result |
| --- | --- |
| `ruff check .` | All checks passed |
| `ruff format --check .` | 66 files already formatted |
| `mypy services/api/app automation/nexus_automation ml` | Success, 48 files |
| `ansible-lint` (WSL, 26.11.1 / core 2.22.1) | 0 failures, 0 warnings, 10 files, production profile |
| `bash -n` on 6 Linux scripts (WSL) | exit 0 |

mypy fixes applied: `Severity` literal casts, Redis client annotation, unused
`numpy` import, `sys.version` instead of `os.sys`.

## 3. Training and MLflow

```powershell
.\.venv\Scripts\python.exe -m ml.training.train `
  --output-dir artifacts/models --tracking-uri file:./mlruns
```

- 1,800 samples, 1,350 train / 450 test.
- Holdout **accuracy 0.8156**, macro F1 ≈ 0.81.
- Per class F1: low 0.867, medium 0.770, high 0.779, critical 0.860.
- Model version `v20261206T095221Z`.
- MLflow run `9e58c28611d848d3963952917a0cdf09`, artifacts under `mlruns/`.
- A second run reproduced the pipeline; the file-store guard
  (`MLFLOW_ALLOW_FILE_STORE=true`) is required by MLflow 3.x and is set only for
  `file:` URIs.

## 4. API runtime — bare metal

Started with SQLite + memory vectors on port 8010 (8000 is in a Windows excluded
range):

```text
GET  /health/ready  200  {"database":"ok","model":"loaded","rag":"36 chunks"}
POST /api/v1/incidents                     → id=1, severity=high
POST /api/v1/incidents/1/analyze           → high, 66% confidence, 3 citations, 2.7 ms
POST /api/v1/rag/query                     → extractive, 4 matches, 0.44 ms
POST /api/v1/predictions/severity          → critical, 87.2%, model v20261206T095221Z
POST /api/v1/incidents (no API key)        → 401
```

`scripts/linux/smoke_test.sh http://127.0.0.1:8010`: **5/5 PASS**.

## 5. API runtime — containers

`docker compose up -d postgres redis chroma api` on ports **8010** (API) and
**8020** (Chroma).

```
nexus-api        Up (healthy)   0.0.0.0:8010->8000/tcp
nexus-chroma     Up (healthy)   0.0.0.0:8020->8000/tcp
nexus-postgres   Up (healthy)   5432/tcp
nexus-redis      Up (healthy)   6379/tcp
```

Logs confirm the intended wiring:

```text
severity model ready: v20261206T095221Z
using Chroma vector store at http://chroma:8000
RAG cache attached to Redis
runbook corpus ready: 6 documents, 36 chunks
```

| Check | Result |
| --- | --- |
| `smoke_test.sh http://localhost:8010` | 5/5 PASS |
| `GET /api/v1/rag/stats` | `{"chunks":36,"documents":6,"store":"chroma"}` |
| Incident create + analyze | id=1, critical, 72% confidence, 3 citations, 24.7 ms |
| Chroma retrieval | top match "Kubernetes pod crash loop", score 0.172 |
| Redis cache | second identical query `cached=True`, 0.8 ms |
| PostgreSQL | `select count(*) …` → 1 row, severity `critical` |
| API image size | 813 MB |

Issues fixed to reach this state: missing Chroma healthcheck (API raced it and
fell back to memory), slow first readiness (15 s model load → added warm-up), and
the Windows port exclusion that silently dropped the 8000 mapping.

## 6. Frontend

```powershell
cd services/frontend
npm install
node node_modules/next/dist/bin/next build
```

- Next.js 15.5.29; compiled successfully in 6.4 s.
- Type checking and linting passed.
- Routes: `/` (3.61 kB, 106 kB first load), `/_not-found`.
- `postcss` overridden to 8.5.34 after the Trivy CVE.
- Container image build: see §9.

## 7. Infrastructure as code

| Command | Result |
| --- | --- |
| `terraform fmt -check -recursive` | clean |
| `terraform init -backend=false` | AWS provider 5.100.0 installed |
| `terraform validate` | Success! The configuration is valid. |
| `trivy config` (Terraform, HIGH/CRITICAL) | **0 findings** after remediation |

No `plan`/`apply` was run: that requires AWS credentials and would create billable
resources. `enable_ec2` defaults to `false`.

## 8. Kubernetes and compose rendering

| Command | Result |
| --- | --- |
| `docker compose config --quiet` | exit 0 |
| `helm lint infra/helm/nexus-ai` | 1 chart linted, 0 failed |
| `helm template … --set serviceMonitor.enabled=true` | 9 docs: ConfigMap, Deployment, HPA, NetworkPolicy, PDB, Secret, Service, ServiceAccount, ServiceMonitor |
| `kubectl kustomize overlays/local` | 9 docs: adds Namespace/Ingress, omits Secret/ServiceMonitor |
| YAML parse of rendered output | all documents valid |

## 9. Container images and dashboard E2E

| Item | Result |
| --- | --- |
| API image `nexus-ai-api:local` | built successfully, 813 MB |
| API image Trivy HIGH/CRITICAL | **0** (after `apt-get upgrade`) |
| Frontend image `nexus-ai-frontend:local` | built successfully, 352 MB standalone |
| Frontend image Trivy HIGH/CRITICAL | **0** after removing the bundled npm CLI |
| `nexus-frontend` container | healthy, `0.0.0.0:3001->3000/tcp` |
| Dashboard `GET /` | HTTP 200, 8,066 bytes, title marker present |

The first frontend scan reported 33 findings (1 CRITICAL, 32 HIGH) in npm's own
bundled dependencies (`tar`, `sigstore`, `pacote`, `picomatch`, `ip-address`,
`cross-spawn`, `brace-expansion`). The runtime stage never uses npm, so the
image now deletes it and the rescan is clean.

Browser E2E (Chromium, `http://localhost:3001` → API `:8010`):

- Header shows **API ready**, 36 chunks (`chroma · hash`), model
  `v20261206T095221Z`, holdout accuracy 81.6%.
- Form-created incident `#2 HIGH OPEN`.
- **Analyze** → high, 66% confidence, 3.44 ms, 4 actions, 3 citations.
- **Ask runbooks** → extractive answer + 4 scored citations.
- **Predict severity** → `CRITICAL`, 88.0% confidence with class probabilities.
- Console errors: **0**; full-page screenshot captured.

## 10. Observability validation

| Check | Result |
| --- | --- |
| `promtool check config observability/prometheus/prometheus.yml` | SUCCESS, 1 rule file |
| `promtool check rules observability/prometheus/alerts.yml` | SUCCESS, 5 rules |
| Grafana dashboard JSON | valid, 6 panels |
| All `observability/**/*.yml` | parse as YAML |
| Prometheus/Grafana/Loki/OTel containers | not started (disk headroom) |

## 11. Security scans

See [SECURITY_REPORT.md](SECURITY_REPORT.md). Summary: two HIGH classes were
found and remediated; both container images are clean at HIGH/CRITICAL with
`--ignore-unfixed`; no secrets detected in tracked files.

## 12. CI pipeline (GitHub Actions)

`.github/workflows/ci.yml` ran on push to `main` (run `47645303124`): **green**.

| Job | Result |
| --- | --- |
| Python quality and tests | ruff, format, mypy, 58 tests, coverage artifact |
| Terraform validate | fmt check, init without backend, validate |
| Ansible lint | pipx install + `community.general`, 0 failures |
| Helm and Kustomize | lint + render both paths |
| Container build | Compose config + API image build (GHA cache) |
| Security scans | Trivy fs (blocking) + Checkov (advisory) |

The first run failed on an unresolvable `trivy-action@0.28.0`; pinning `v0.36.0`
fixed it. The only annotation is Checkov's advisory `CKV_AWS_144` (S3
cross-region replication), accepted for a single-region demo. Node 20 deprecation
warnings are informational; the actions run on Node 24.

## 13. Not tested / limitations

- `terraform plan`/`apply` and any AWS API call.
- Ansible execution against a host and `ansible-playbook --check` (lint only).
- Kubernetes apply, ArgoCD sync (no cluster).
- Ollama/OpenAI live calls (no model pulled / no key).
- Full observability stack runtime (images and disk headroom).
- Load/performance testing; the browser E2E is manual, not an automated suite.
- MLflow server mode (only the filesystem store was exercised).

Repeat the suite with `pwsh -File scripts/dev.ps1 test` or `make test`.
