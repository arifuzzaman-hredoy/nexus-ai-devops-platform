# Master roadmap — NEXUS AI

**Strategy:** deliver a credible, runnable AI platform in vertical slices. Every
phase ends with executable evidence (tests, renders or scans) and a Git commit.
Cloud spend is opt-in and requires explicit human approval.

Legend: `COMPLETED` · `IN PROGRESS` · `BLOCKED` · `TESTING` · `NOT STARTED`

---

## Phase 0 — Environment and tooling · COMPLETED

Deliverables
- Audit of CPU/RAM/disk, Git/GH auth, Docker, Terraform, kubectl, Helm, AWS CLI,
  Node, Java, WSL.
- Python 3.12 managed with `uv` (system Python 3.14 is ahead of the ML stack).
- Repo created with MIT license, `.gitignore`, `.dockerignore`.

Exit criteria: `uv sync` succeeds and tool versions are recorded. ✅

---

## Phase 1 — Core platform and incident intelligence · COMPLETED

Deliverables
- FastAPI app factory, lifespan seeding, structured JSON logging, request-ID and
  body-size middleware, API-key dependency, Prometheus metrics, OTel hook.
- SQLAlchemy incident model; SQLite default, PostgreSQL via URL.
- Incident CRUD, analyze endpoint, system info, health/live/ready.
- Pydantic schemas with severity/status validation.

Exit criteria: API boots offline; CRUD + auth tests pass. ✅ (58 tests total)

---

## Phase 2 — Machine learning · COMPLETED

Deliverables
- Synthetic incident-telemetry generator with realistic class imbalance.
- scikit-learn pipeline (imputation, scaling, one-hot, RandomForest) with
  stratified holdout, per-class report, versioned artifacts.
- Thread-safe registry with feature-contract validation and probability output.
- MLflow logging (params, metrics, tags, metadata, model artifact).

Exit criteria: holdout accuracy ≥ 0.80 and live prediction served by the API. ✅
(accuracy 0.816; `/health/ready` reports `model=loaded`)

---

## Phase 3 — Retrieval-augmented generation · COMPLETED

Deliverables
- Six runbooks (database pool, disk pressure, deploy rollback, CPU saturation,
  CrashLoopBackOff, LLM gateway timeouts) with heading-aware chunking.
- Embedding abstraction: deterministic hash (offline), Ollama, sentence-transformers.
- Vector stores: in-process cosine store and Chroma HTTP adapter.
- Extractive answer synthesis with citations; Ollama/OpenAI provider paths.
- Redis answer cache with TTL and invalidation on ingest.

Exit criteria: query returns grounded answer + citations without network. ✅
(36 chunks, 4 matches, 0.44 ms)

---

## Phase 4 — Dashboard · COMPLETED

Deliverables
- Next.js 15 App Router + strict TypeScript dashboard: health, incidents, RAG,
  severity simulator, API-key persistence.
- Typed API client with error surfacing; responsive dark UI.

Exit criteria: production build and type-check succeed. ✅

---

## Phase 5 — Containerization · TESTING

Deliverables
- Multi-stage API image (non-root, healthcheck, no build tooling at runtime).
- Next.js standalone image (non-root).
- Compose: core stack, `frontend`, `mlops`, `llm`, `observability` profiles,
  healthchecks, named volumes, dedicated bridge network.

Exit criteria: `docker compose up` + smoke test + image scan. ⏳ (build running;
`compose config` already valid)

---

## Phase 6 — Infrastructure as code · COMPLETED (validate-only)

Deliverables
- Terraform modules: `network`, `ecr`, `s3`, `iam`, `observability`, `compute`.
- Dev environment with ECR scan-on-push, encrypted private bucket, least-privilege
  instance profile, CloudWatch log group + SNS, optional hardened EC2.
- `terraform.tfvars.example`, outputs, backend-less init.

Exit criteria: `fmt -check` + `validate` clean. ✅
Cloud apply: **BLOCKED pending explicit approval**.

---

## Phase 7 — Configuration management · IN PROGRESS

Deliverables
- `common` role: packages, timezone, UFW default-deny, `/opt/nexus`.
- `docker` role: official apt repo, engine + compose plugin, daemon hardening,
  log rotation, user groups, handler restart.
- Example inventory and `ansible.cfg`.

Exit criteria: `ansible-lint` + `--syntax-check` in WSL. ⏳ (Ansible not installed)

---

## Phase 8 — Kubernetes and GitOps · COMPLETED

Deliverables
- Helm chart: Deployment (initContainer model bootstrap), Service, optional
  Ingress/HPA/PDB/NetworkPolicy/ServiceMonitor/PVC, Secret guard, NOTES.
- Kustomize base + `local` and `aws` overlays.
- ArgoCD AppProject and Application (automated sync, prune, self-heal, retries).

Exit criteria: `helm lint`, `helm template`, `kubectl kustomize` succeed. ✅

---

## Phase 9 — CI/CD · COMPLETED (awaiting first remote run)

Deliverables
- `ci.yml`: Python quality/tests/coverage, Terraform, Helm/Kustomize render,
  Docker build, Trivy + Checkov.
- `release.yml`: GHCR push with SBOM + provenance and semver/sha tags.
- `cd-gitops.yml`: manual promotion PR that bumps an overlay tag.
- Dependabot for pip, npm, Actions, Docker and Terraform.

Exit criteria: workflows parse and CI passes on push. ⏳ after initial push.

---

## Phase 10 — Observability · TESTING

Deliverables
- Prometheus scrape config + SLO/latency/error/model alert rules.
- Alertmanager routing; Grafana datasource + provisioned dashboard.
- Loki + Promtail; OTel Collector pipeline (OTLP → debug/Prometheus).
- `/metrics` endpoint with request counters/histograms and business metrics.

Exit criteria: `observability` profile up, all targets `up`, dashboard renders. ⏳

---

## Phase 11 — Security hardening · IN PROGRESS

Deliverables
- API-key auth, CORS and body-size limits, non-root containers, read-only rootfs,
  dropped capabilities, seccomp, NetworkPolicy, private S3, ECR scan-on-push,
  Dependabot, Trivy/Checkov CI, no secrets in Git.

Exit criteria: Trivy fs + image scans recorded, no HIGH/CRITICAL unfixed. ⏳

---

## Phase 12 — Documentation and release · IN PROGRESS

Deliverables
- README, CONTRIBUTING, CHANGELOG, Makefile, PowerShell helper, 8 docs.
- Honest status/test/security/cost reporting.

Exit criteria: docs match code; commit + push to `main`. ⏳ (commit is the last step)

---

## Post-v0.1 backlog (not started)

- OIDC/JWT auth + per-tenant RBAC; rate limiting.
- Langfuse tracing and prompt versioning; LangChain-based tool calling.
- Real telemetry ingestion (Prometheus alert webhook → incident auto-creation).
- Model monitoring: drift detection, scheduled retraining, shadow deploys.
- `terraform apply` in an approved sandbox + remote state (S3 + DynamoDB lock).
- ArgoCD Image Updater; sealed secrets / External Secrets; cosign signing.
- k6 load test and published latency SLOs.
