# Technology matrix — NEXUS AI

Versions are the ones actually resolved/executed on the build workstation on
2026-12-06. Container tags are pinned; Python ranges live in `pyproject.toml` and
`requirements.txt`.

## Application

| Technology | Version | Where | Verification |
| --- | --- | --- | --- |
| Python | 3.12.16 | venv `.venv` | `python -V`, `uv sync` |
| FastAPI | 0.165.2 | `services/api` | OpenAPI served, 58 tests |
| Uvicorn | 0.55.0 | runtime server | live smoke test |
| Pydantic / Settings | 2.14.4 / 2.16.4 | schemas, config | tests + live validation |
| SQLAlchemy | 2.0.59 | ORM / sessions | SQLite + PostgreSQL 16 |
| psycopg | 3.3.9 | Postgres driver | container stack |
| Redis client | 6.4.0 | RAG cache | cache hit observed |
| httpx | 0.29.0 | provider/store clients | tests + Chroma |
| pandas / numpy | 2.3.3 / 2.5.5 | feature frames | training + serving |
| scikit-learn | 1.9.1 | severity model | trained, accuracy 0.816 |
| joblib | 1.6.0 | model serialization | artifact load |
| MLflow | 3.18.0 | tracking | run `9e58c28…`, file store |
| prometheus-client | 0.26.0 | `/metrics` | scraped by Prometheus config |
| OpenTelemetry API/SDK | 1.46.1 | tracing | instrumentation import |
| pytest / pytest-cov | 8.4.2 / 6.3.0 | tests | 58 passed, 78% |
| ruff / mypy | 0.17.6 / 1.20.2 | quality gates | clean, 48 files |

## Frontend

| Technology | Version | Where | Verification |
| --- | --- | --- | --- |
| Node.js | 22.22.0 | local + `node:22-alpine` | `node -v` |
| Next.js | 15.5.29 | `services/frontend` | production build, 4 routes |
| React / React DOM | 19.x | UI | type-checked build |
| TypeScript | 5.7.x | strict mode | `next build` type check |
| postcss | 8.5.34 (override) | CSS pipeline | Trivy no HIGH after override |

## Data and AI services

| Technology | Image / version | Profile | Notes |
| --- | --- | --- | --- |
| PostgreSQL | `postgres:16-alpine` | core | healthy; incident row verified |
| Redis | `redis:7-alpine` | core | healthy; RAG keys verified |
| ChromaDB | `chromadb/chroma:0.5.23` | core | 36 chunks stored; heartbeat healthcheck |
| MLflow server | `ghcr.io/mlflow/mlflow:v3.18.0` | `mlops` | matches client 3.18 |
| Ollama | `ollama/ollama:0.5.4` | `llm` | provider code path; model pull not run |
| Sentence Transformers | optional extra | — | provider implemented, not exercised |
| OpenAI API | `gpt-4o-mini` default | — | provider implemented, needs key |

## Delivery and infrastructure

| Technology | Version | Where | Verification |
| --- | --- | --- | --- |
| Docker Engine | 29.9.2 | local | image built, stack healthy |
| Docker Compose | v2 spec | `docker-compose.yml` | `config --quiet` + runtime |
| Terraform | 1.15.9 | `infra/terraform` | fmt/init/validate |
| AWS provider | 5.100.0 | lock file | module validation |
| Ansible | 26.11.1 / ansible-core 2.22.1 | `infra/ansible` | linted in WSL: 0 failures, production profile; roles not applied |
| Helm | 4.3.0 | `infra/helm` | lint + template 9 resources |
| kubectl / Kustomize | 1.37.0 | overlays | 9 resources rendered |
| ArgoCD | manifests (v1alpha1) | `infra/argocd` | schema reviewed, no cluster |
| GitHub Actions | v4/v5/v6 actions | `.github/workflows` | YAML written; first run on push |

## Observability and security

| Technology | Version | Where | Verification |
| --- | --- | --- | --- |
| Prometheus | `prom/prometheus:v2.55.1` | profile `observability` | config + 5 rules via promtool |
| Alertmanager | `prom/alertmanager:v0.27.0` | profile | config written, not started |
| Grafana | `grafana/grafana:11.3.0` | profile | datasource + 6-panel dashboard JSON |
| Loki / Promtail | `grafana/loki:3.2.1` / `promtail:3.2.1` | profile | configs parsed |
| OTel Collector Contrib | `otel/...:0.120.0` | profile | pinned to an existing tag |
| Trivy | 0.77.0 | local + CI | fs and image scans executed |
| Checkov | CI action v12 | CI | advisory, not run locally |
| Dependabot | config v2 | GitHub | 5 ecosystems configured |

## Deliberate non-choices

| Option | Why not |
| --- | --- |
| EKS / NAT gateway | Hourly cost far above the demo budget; EKS is still not free-tier |
| LangChain | The RAG pipeline is small enough to own directly; avoids a large dependency |
| Langfuse | Not integrated yet; would add ClickHouse + Postgres + Redis |
| Kubernetes cluster locally | `kind`/`minikube` not installed and disk headroom is tight |
| Managed vector DB | Chroma satisfies the requirement locally and over HTTP |
