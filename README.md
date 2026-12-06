# NEXUS AI — Enterprise AI DevOps / MLOps / LLMOps Platform

NEXUS AI is a working, self-contained reference platform for AI-assisted incident
response. It combines a FastAPI control plane, a trained ML severity model,
retrieval-augmented generation (RAG) over operational runbooks, a Next.js
dashboard, container images, Terraform, Ansible, Helm, ArgoCD and a full
Prometheus/Grafana/Loki/OpenTelemetry observability stack.

The default configuration is **offline and free**: SQLite, an in-process vector
store, deterministic hash embeddings and an extractive answer generator. Every
external dependency (PostgreSQL, Redis, Chroma, Ollama, OpenAI, MLflow,
OpenTelemetry) is opt-in through environment variables, so the same code runs on
a laptop, in CI and in Kubernetes.

> Honest status: see [docs/PROJECT_STATUS.md](docs/PROJECT_STATUS.md). Nothing in
> this repository has been applied to a live AWS account. The demo EC2 module is
> disabled by default and only `terraform validate` has been run.

---

## Dashboard

![NEXUS AI dashboard showing incidents, runbook RAG and severity prediction](docs/assets/dashboard.jpeg)

Live Compose stack: API `:8010`, dashboard `:3001`, Chroma `:8020`. The screenshot
shows a real incident analyzed with citations and an 88.0% `critical` prediction.

---

## Verified evidence

The following gates were executed locally on 2026-12-06 (Windows 11, Python
3.12.16, Docker 29.9.2):

| Gate | Result |
| --- | --- |
| `pytest` | 58 passed, 78% coverage |
| `ruff check` / `ruff format --check` | clean |
| `mypy` | no issues in 48 source files |
| `terraform fmt -check` + `validate` | success |
| `ansible-lint` (WSL) | 0 failures, production profile |
| `helm lint` + `helm template` | 0 failures, 9 resources rendered |
| `kubectl kustomize overlays/local` | 9 resources rendered |
| `docker compose config` | valid |
| Compose runtime | api/chroma/frontend/postgres/redis healthy, smoke 5/5 |
| Browser E2E | incident → analysis → RAG → prediction, 0 console errors |
| Trivy (fs/config/API image/frontend image) | 0 HIGH/CRITICAL after remediation |
| Next.js production build | compiled + type-checked, standalone image 352 MB |
| Live API smoke test | 5/5 endpoints 200, incident → ML + RAG analysis |
| MLflow tracking | run `9e58c28611d848d3963952917a0cdf09` |
| GitHub Actions CI run `47645303124` | 6/6 jobs green |

Full command output is recorded in [docs/TEST_REPORT.md](docs/TEST_REPORT.md).

---

## Architecture

```
                        ┌──────────────────────────────┐
                        │  Next.js dashboard (:3001)   │
                        │  incidents · RAG · model     │
                        └──────────────┬───────────────┘
                                       │ HTTP
┌──────────────────────────────────────▼─────────────────────────────────────┐
│ FastAPI control plane (:8000, Compose :8010)                                │
│  /api/v1/incidents   /api/v1/predictions   /api/v1/rag   /health  /metrics │
│  API-key auth (writes) · request-size guard · structured logs · OTel        │
└───────┬───────────────────┬──────────────────────┬─────────────────────────┘
        │                   │                      │
┌───────▼──────┐   ┌────────▼────────┐   ┌─────────▼──────────┐
│ PostgreSQL   │   │ ML severity     │   │ RAG engine         │
│ or SQLite    │   │ RandomForest    │   │ hash embeddings    │
│ (SQLAlchemy) │   │ + MLflow        │   │ memory / Chroma    │
└──────────────┘   └─────────────────┘   └─────────┬──────────┘
                                                   │
                    ┌──────────────────────────────▼───────────────────────┐
                    │ 6 runbooks · 36 chunks · citations · Redis LRU cache │
                    └──────────────────────────────────────────────────────┘

Observability: Prometheus → Alertmanager, Grafana dashboards, Loki + Promtail,
OTel Collector (traces/metrics). Delivery: Docker → GHCR → ArgoCD → Kubernetes
(Helm chart and Kustomize overlays). Infrastructure: Terraform modules for
network, ECR, S3, IAM, CloudWatch/SNS and an optional hardened EC2 demo instance.
```

Key design decisions:

- **Grounded answers.** RAG returns citations and the analysis service attaches
  them to every incident summary; answers without retrieved context are refused.
- **Graceful degradation.** Chroma, Redis, Ollama and the OTel exporter are all
  optional. A missing dependency degrades behaviour, it does not crash startup.
- **Offline reproducibility.** Hash embeddings make retrieval deterministic and
  network-free, so tests and demos behave identically on any machine.
- **No secrets in Git.** `.env` is ignored, Kubernetes ships only
  `secret.example.yaml`, and CI uses `GITHUB_TOKEN` + OIDC-friendly workflows.

---

## Repository layout

```
services/api/          FastAPI app, ML registry, RAG engine, tests
services/frontend/     Next.js 15 dashboard (App Router, TypeScript)
ml/training/           Dataset generator, training pipeline, MLflow logging
automation/            Ops toolkit: audit, backup, cleanup, healthcheck, CLI
infra/terraform/       Modules + dev environment (validate-only by default)
infra/ansible/         Baseline + Docker roles for Ubuntu hosts
infra/helm/            Production-shaped Helm chart (probes, HPA, PDB, netpol)
infra/kubernetes/      Kustomize base and local/aws overlays
infra/argocd/          AppProject + Application for GitOps
observability/         Prometheus, Alertmanager, Grafana, Loki, Promtail, OTel
scripts/               Windows (PowerShell) and Linux (Bash) entry points
docs/                  Status, roadmap, architecture, test/security/cost reports
```

---

## Quick start (Windows, PowerShell 7)

Prerequisites: `uv`, Python 3.12, Docker Desktop (optional), Node 22 (frontend).

```powershell
# 1. Dependencies (Python 3.12 venv on this machine; uv manages it)
$env:UV_CACHE_DIR = "$PWD\.uv-cache"
uv sync --extra dev --extra ml

# 2. Train the baseline model and log a local MLflow run
uv run python -m ml.training.train --output-dir artifacts/models --tracking-uri file:./mlruns

# 3. Run the API on http://127.0.0.1:8000
uv run uvicorn app.main:app --app-dir services/api --reload --port 8000

# 4. OR use the helper script
pwsh -File scripts/dev.ps1 test
```

On Windows, port 8000 can fall inside a Hyper-V excluded range (the workstation
used here reserves 7910–8009). If binding fails with `WinError 10013`, run on
`--port 8010` and point the frontend at it (`NEXT_PUBLIC_API_URL`). Compose already
publishes the API on **8010** for this reason.

### Linux / macOS

```bash
make setup          # sync + train + .env
make run            # uvicorn on :8000
make test
make up             # docker compose: api + postgres + redis + chroma
make up-full        # + mlops + llm + observability profiles
```

### Containers

```bash
docker compose up -d --build postgres redis chroma api
docker compose --profile frontend up -d --build frontend   # dashboard on :3001
docker compose --profile observability up -d               # Prometheus/Grafana/Loki
docker compose --profile mlops up -d mlflow                # MLflow UI on :5000
```

| Service | URL | Notes |
| --- | --- | --- |
| API docs | http://localhost:8010/docs | Compose maps host 8010 → container 8000; bare metal uses 8000 |
| Dashboard | http://localhost:3001 | Next.js |
| Prometheus | http://localhost:9090 | profile `observability` |
| Grafana | http://localhost:3000 | admin / `GRAFANA_ADMIN_PASSWORD` |
| MLflow | http://localhost:5000 | profile `mlops` |
| Chroma | http://localhost:8020 | core |

---

## API tour

Authentication: writes require `X-API-Key`; reads are open in local mode. The
examples use a bare-metal API on `:8000`; with Compose use `:8010`.

```bash
# Create an incident
curl -s -X POST http://localhost:8000/api/v1/incidents \
  -H "Content-Type: application/json" -H "X-API-Key: dev-local-key" \
  -d '{"title":"Payments 503s","description":"Error rate 30% after deploy","service":"payments","severity":"high"}'

# Analyse it (ML severity + RAG citations)
curl -s -X POST http://localhost:8000/api/v1/incidents/1/analyze -H "X-API-Key: dev-local-key"

# Ask the runbooks
curl -s -X POST http://localhost:8000/api/v1/rag/query \
  -H "Content-Type: application/json" \
  -d '{"question":"database connection pool exhausted","top_k":4}'

# Direct severity prediction
curl -s -X POST http://localhost:8000/api/v1/predictions/severity \
  -H "Content-Type: application/json" \
  -d '{"service":"payments","error_rate":0.42,"latency_p95_ms":4200,"cpu_percent":91,"memory_percent":83,"deploy_recent":true,"requests_per_minute":1800,"hour_of_day":14,"open_incidents":3}'
```

Endpoints: `/health/live`, `/health/ready`, `/metrics`, `/api/v1/incidents`
(CRUD + analyze), `/api/v1/predictions/severity`, `/api/v1/predictions/model`,
`/api/v1/rag/query`, `/api/v1/rag/stats`, `/api/v1/system/info`.

---

## ML lifecycle

- Synthetic but realistic incident telemetry generator (1,800 samples by default)
  with four severity classes and engineered service/load/deploy features.
- scikit-learn `Pipeline(ColumnTransformer → RandomForestClassifier)` evaluated on
  a stratified 25% holdout; per-class precision/recall/F1 stored in metadata.
- Artifacts: `artifacts/models/incident_severity.joblib` + `.json` metadata,
  versioned by UTC timestamp and served by a thread-safe registry with cached
  feature schema validation.
- Optional MLflow tracking; local runs use the filesystem store with
  `MLFLOW_ALLOW_FILE_STORE=true` (MLflow 3 requirement) or the `mlops` profile
  server at `http://mlflow:5000`.

## RAG behaviour

- 6 runbooks → 36 chunks, headings preserved as metadata.
- Default `hash` embeddings (384-dim) + cosine similarity in an in-process store.
- `NEXUS_VECTOR_STORE=chroma` switches to the Chroma HTTP adapter.
- Answers are extractive by default (no LLM needed); `ollama` and `openai`
  providers are implemented behind the same interface.
- Redis caches query answers for 5 minutes when configured.

---

## Configuration

All settings use the `NEXUS_` prefix; see [.env.example](.env.example). The
important ones:

| Variable | Default | Purpose |
| --- | --- | --- |
| `NEXUS_API_KEY` | `dev-local-key` | Write authentication (change in any shared env) |
| `NEXUS_DATABASE_URL` | `sqlite:///./data/nexus.db` | SQLAlchemy URL |
| `NEXUS_VECTOR_STORE` | `memory` | `memory` or `chroma` |
| `NEXUS_EMBEDDING_PROVIDER` | `hash` | `hash`, `ollama`, `sentence-transformers` |
| `NEXUS_LLM_PROVIDER` | `extractive` | `extractive`, `ollama`, `openai` |
| `NEXUS_MODEL_DIR` | `artifacts/models` | Model artifacts path |
| `NEXUS_REDIS_URL` | unset | Enables answer caching |
| `NEXUS_OTEL_EXPORTER_OTLP_ENDPOINT` | unset | Enables trace export |

---

## Infrastructure and delivery

- **Terraform** (`infra/terraform/envs/dev`): VPC with public subnets only (no NAT
  cost), ECR with scan-on-push and lifecycle policy, encrypted/private S3, IAM
  least-privilege instance profile, CloudWatch log group + SNS alerts, and an
  optional `t3.micro` demo instance that is **off by default**.
- **Ansible** (`infra/ansible`): Ubuntu baseline (packages, timezone, UFW) and
  Docker Engine + Compose plugin with log rotation and `no-new-privileges`.
- **Kubernetes** (`infra/helm`, `infra/kubernetes`): non-root, read-only rootfs,
  dropped capabilities, seccomp `RuntimeDefault`, probes, HPA, PDB, NetworkPolicy,
  optional ServiceMonitor. Kustomize overlays for `local` and `aws`.
- **GitOps** (`infra/argocd`): AppProject + Application with automated sync,
  prune, self-heal and retries.
- **CI/CD** (`.github/workflows`): Python quality/tests, Terraform, Helm/Kustomize
  rendering, container build, Trivy + Checkov; GHCR release with SBOM/provenance;
  manual GitOps promotion PR.

## Security posture

See [docs/SECURITY_REPORT.md](docs/SECURITY_REPORT.md). Highlights: API-key gate on
mutations, CORS/body-size middleware, parameterised ORM queries, non-root
containers, no privileged mode, secrets excluded from Git, dependency updates via
Dependabot. Known gaps: no OIDC/RBAC, no rate limiting, no image signing yet.

## Cost

Local execution costs **$0**. The only billable Terraform resources are the
optional EC2 instance, its EBS volume and any egress; see
[docs/COST_REPORT.md](docs/COST_REPORT.md) for estimates and teardown steps.

## Documentation

- [Project status](docs/PROJECT_STATUS.md)
- [Master roadmap](docs/MASTER_ROADMAP.md)
- [Architecture](docs/ARCHITECTURE.md)
- [Technology matrix](docs/TECHNOLOGY_MATRIX.md)
- [Implementation log](docs/IMPLEMENTATION_LOG.md)
- [Test report](docs/TEST_REPORT.md)
- [Security report](docs/SECURITY_REPORT.md)
- [Cost report](docs/COST_REPORT.md)

## License

MIT — see [LICENSE](LICENSE).
