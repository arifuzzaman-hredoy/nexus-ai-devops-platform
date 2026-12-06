# Architecture — NEXUS AI

## 1. System context

NEXUS AI is an AI control plane for IT operations. Operators (SRE/DevOps) create
incidents, ask runbook questions, and request an AI analysis. The platform
combines a classical ML model (severity) with retrieval-augmented generation
(grounded remediation guidance) and exposes everything through a typed HTTP API
and a web dashboard. Supporting planes provide delivery (Docker → GHCR → ArgoCD →
Kubernetes), infrastructure (Terraform/Ansible) and observability
(Prometheus/Grafana/Loki/OTel).

```
Operator ──► Next.js dashboard ──► FastAPI ──► PostgreSQL/SQLite
                                      │
                                      ├──► ML registry ──► RandomForest artifact
                                      ├──► RAG engine ──► vector store ──► runbooks
                                      │                     └──► Redis cache (optional)
                                      └──► /metrics ──► Prometheus ──► Alertmanager
                                                          └──► Grafana ◄── Loki
                                                          └──► OTel Collector
```

## 2. Components

### 2.1 API (`services/api/app`)

| Area | Responsibility |
| --- | --- |
| `core/config.py` | Pydantic settings, `NEXUS_` prefix, `.env` support, safe offline defaults |
| `core/security.py` | Constant-time API-key comparison for mutating endpoints |
| `core/logging.py` | JSON structured logs with timestamp, level, logger, request metadata |
| `db/models.py` | `Incident` ORM model with JSON columns for tags and AI analysis |
| `db/session.py` | Engine/session factory; SQLite thread-safe flags, Postgres pooling |
| `schemas/` | Request/response contracts with validation and OpenAPI docs |
| `services/analysis.py` | Orchestrates ML prediction + RAG retrieval + action extraction |
| `ml/registry.py` | Thread-safe artifact loading, feature-order validation, probabilities |
| `rag/engine.py` | Ingest, chunk, embed, retrieve, answer, cache, citations |
| `rag/store.py` | In-memory cosine store + Chroma HTTP adapter behind one interface |
| `observability/` | Prometheus counters/histograms, OTel tracer bootstrap |
| `api/routes/` | health, incidents, predictions, rag, system, metrics |

Middleware stack (outermost → innermost): request ID + timing → body-size guard →
CORS → routes. Every response carries `X-Request-ID` and `X-Process-Time-ms`.

### 2.2 ML plane (`ml/`)

- `schema.py` is the shared contract: `MODEL_NAME`, `FEATURE_ORDER`,
  `SEVERITY_CLASSES`, feature input schema. Training and serving both import it,
  which prevents train/serve skew.
- `training/train.py` generates synthetic telemetry, builds a scikit-learn
  pipeline, evaluates on a stratified holdout, writes `joblib` + JSON metadata and
  optionally logs to MLflow.
- Serving loads once, validates the metadata feature list against the contract,
  and returns label, confidence and full class distribution.
- Missing artifact → readiness fails (`model: missing`) and prediction returns 503,
  rather than silently serving nonsense.

### 2.3 RAG plane

```
runbooks/*.md → heading-aware chunks → embedder (hash|ollama|sentence-transformers)
      → vector store (memory|chroma) → cosine top-k → min-score filter
      → prompt/context builder → answer provider (extractive|ollama|openai)
      → answer + citations [+ Redis cache]
```

- Hash embeddings are deterministic and network-free, giving reproducible tests.
- Chroma is reached over HTTP (`/api/v1/...` v1 and v2 paths handled by the
  adapter) so the API container stays stateless.
- The extractive provider scores sentences against query terms and refuses to
  answer when there is no retrieved context, which keeps the demo honest.

### 2.4 Frontend (`services/frontend`)

Next.js 15 App Router, React 19, strict TypeScript, no UI framework (small
dependency surface). The client stores the API key in `localStorage`, surfaces API
errors in a banner, and renders incident creation/analysis, RAG Q&A and a severity
simulator with probability bars. `output: "standalone"` keeps the runtime image
small and runs as a non-root user.

## 3. Data model

```
incidents
  id            integer PK
  title         varchar(200)     not null
  description   text             not null
  service       varchar(80)      not null, indexed
  severity      varchar(16)      low|medium|high|critical
  status        varchar(24)      open|investigating|mitigated|resolved
  source        varchar(40)      api|alertmanager|manual
  tags          json             list[str]
  ai_analysis   json             nullable AnalysisResponse snapshot
  created_at    timestamptz      indexed
  updated_at    timestamptz
```

`ai_analysis` is an immutable snapshot of the analysis at request time, so later
model changes do not rewrite history. Status/severity transitions are validated in
the service layer, not only in the schema.

## 4. Deployment topologies

### Local (default, $0)

`docker compose` core: API + PostgreSQL 16 + Redis 7 + Chroma. Optional profiles:
`frontend`, `mlflow`, `ollama`, `observability`. Without Docker, the API runs with
SQLite, memory vectors and a local model directory.

### Kubernetes

Helm chart or Kustomize overlay. API runs 2+ replicas with an initContainer that
trains the baseline model into an `emptyDir` (or PVC when persistence is enabled).
Probes hit `/health/live` and `/health/ready`; HPA scales on CPU; PDB keeps one pod
available; NetworkPolicy restricts ingress to the ingress controller and egress to
DNS, in-cluster data stores and HTTPS. ArgoCD reconciles the overlay with prune and
self-heal.

### AWS (designed, not applied)

VPC with two public subnets (no NAT gateway cost), ECR with immutable tags and
scan-on-push, private encrypted S3 for artifacts, IAM instance profile with scoped
S3/ECR/Logs/SSM permissions, CloudWatch log group + SNS topic, optional `t3.micro`
instance with IMDSv2 required, encrypted gp3 root volume and an egress-only
security group. Kubernetes on AWS (EKS) is deliberately out of scope for v0.1 to
avoid a large hourly bill; the Kustomize `aws` overlay is ready for a real cluster.

## 5. Failure modes and degradation

| Dependency down | Behaviour |
| --- | --- |
| Model artifact missing | `/health/ready` 503 with `model: missing`; predictions 503 |
| Chroma unreachable | Startup logs a warning; falls back to in-memory store only if configured that way; otherwise RAG returns degraded results |
| Redis unreachable | Cache disabled; queries still work (best-effort exceptions are logged) |
| PostgreSQL unreachable | Readiness fails; no silent write loss |
| Ollama/OpenAI unreachable | Provider error surfaces as 502/503; extractive mode unaffected |
| OTel collector unreachable | Trace export dropped; request path unaffected |

## 6. Security architecture

- Mutations require `X-API-Key`, compared with `secrets.compare_digest`.
- Request body ceiling (2 MB) and CORS allow-list via settings.
- Containers: non-root UID 10001, read-only root filesystem, no privilege
  escalation, all capabilities dropped, seccomp `RuntimeDefault`.
- Kubernetes: default-deny-ish NetworkPolicy, PDB, HPA, no service-account token.
- Supply chain: Dependabot, Trivy (fs + image, CI), Checkov for Terraform,
  SBOM + provenance on GHCR release, ECR scan-on-push.
- Secrets: `.env` ignored; K8s example secret is a placeholder; no credentials in
  Terraform or Ansible.

## 7. Observability model

- **Metrics:** `http_requests_total{method,path,status}`,
  `http_request_duration_seconds` histogram, incident/model/RAG counters, plus
  default process metrics.
- **Alerts:** API down, 5xx ratio, p95 latency, model-missing, RAG ingest failure.
- **Logs:** JSON to stdout; Promtail ships container logs to Loki.
- **Traces:** OTel FastAPI instrumentation, OTLP/HTTP export when configured.

## 8. Architecture decisions (ADR summary)

| # | Decision | Rationale | Trade-off |
| --- | --- | --- | --- |
| 1 | SQLite default, Postgres optional | Zero-setup offline demo and tests | No concurrent multi-writer in default mode |
| 2 | Hash embeddings default | Deterministic, offline, fast tests | Weaker semantic recall than a real model |
| 3 | Extractive LLM default | No API cost or GPU | Less fluent than an LLM |
| 4 | MLflow file store locally, server in profile | Avoids a heavy container on a disk-constrained laptop | Filesystem store is legacy in MLflow 3 |
| 5 | Kustomize + Helm both | Helm for packaging, Kustomize for environment overlays | Two render paths to keep in sync |
| 6 | Public subnets only in Terraform | Avoids ~$32+/month NAT gateway | Instances need public IP or SSM/VPN access |
| 7 | EC2 disabled by default | No unapproved spend | Cloud path stays unproven until approved |
| 8 | Model bootstrap as initContainer | Self-contained demo pods | Adds startup time and CPU burst |
