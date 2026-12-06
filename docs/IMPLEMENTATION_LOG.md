# Implementation log — NEXUS AI

Newest entries last. All times are local (UTC+6) on 2026-12-06 unless noted.

## 1. Environment audit

- Windows 11 Pro, 12 logical CPUs, 13.8 GB RAM, PowerShell 7.6.10.
- Git 2.55, GitHub CLI 2.94 authenticated as `arifuzzaman-hredoy`.
- Docker 29.9.2 running; Terraform 1.15.9; kubectl 1.37.0; Helm 4.3.0;
  AWS CLI 2.36.42 authenticated; Node 22.22.0; Java 17; WSL2 Ubuntu.
- Missing at audit time: Ansible, Trivy, Checkov, kind/minikube, `uv`, pip on PATH.
- Disk constraint: C: has single-digit GB free and Docker's data VHDX is ~41.5 GB.
  Chose G: for the venv, uv cache and scan tooling.
- Python 3.14 is the system interpreter; ML wheels are not ready for it. Installed
  CPython 3.12.16 through `uv` into `.venv`.

## 2. Repository and foundation

- Created public repo `arifuzzaman-hredoy/nexus-ai-devops-platform`, MIT license.
- `git init -b main`, local identity `Arifuzzaman Hredoy <arifuzzamanhredoy@gmail.com>`.
- Added `.gitignore` covering secrets, Python, Node, Terraform state, Ansible
  inventory, kubeconfig, observability data, scan output and local tooling.

## 3. API implementation

- `app/core`: pydantic settings (`NEXUS_` prefix), JSON logging, constant-time
  API-key check.
- `app/db`: `Incident` model, engine factory (SQLite thread flags, PostgreSQL
  pool settings), session context manager, init/seed.
- `app/ml`: thread-safe registry, mtime-based reload, feature-contract validation,
  probability mapping.
- `app/rag`: heading-aware chunker, hash/Ollama/sentence-transformers embedders,
  in-memory cosine store, Chroma HTTP adapter, extractive/Ollama/OpenAI answer
  providers, Redis cache.
- `app/services/analysis.py`: max(model, deterministic keyword heuristic) severity
  with confidence and citations; stores an immutable analysis snapshot.
- Routes: health, incidents (CRUD + analyze), predictions, RAG, system, metrics.
- Middleware: request ID, timing headers, 2 MB body limit, security headers,
  CORS, Prometheus counters/histograms, optional OTel export.

## 4. ML pipeline

- `ml/schema.py`: single source of truth for features, classes and model name.
- `ml/training/train.py`: 1,800-sample synthetic dataset; stratified 75/25 split;
  RandomForest(250 trees, depth 10, balanced) inside a preprocessing pipeline.
- Fixed two defects found by tests:
  - backup archive used Windows `\` separators → `.as_posix()`.
  - metadata lacked `mlflow_run_id` key → added.
- MLflow 3.18 initially refused the filesystem store; set
  `MLFLOW_ALLOW_FILE_STORE=true` only for `file:` tracking URIs. Training then
  produced run `9e58c28611d848d3963952917a0cdf09` and artifacts under `mlruns/`.

## 5. Tests and static analysis

- Root `conftest.py` sets a test environment and trains a real temporary model
  before importing the app (serving tests are not mocked).
- First full run: 56 passed / 2 failed (both genuine defects, fixed above).
- After fixes: **58 passed**, 78% statement coverage.
- ruff: 1 auto-fix + 10 files reformatted; clean.
- mypy: 4 errors → typed the severity literal, removed unused numpy import,
  annotated the Redis client as `Any | None`, fixed `os.sys` usage; clean
  (48 files).

## 6. Automation and scripts

- `nexus_automation`: audit, log analyzer, backup (zip + SHA-256 manifest),
  guarded cleanup, healthcheck, CLI.
- Bash scripts for bootstrap, report, backup, smoke test, security scan, training;
  all pass `bash -n` in WSL.

## 7. Terraform

- Modules: network (VPC, 2 public subnets, IGW, routes), ECR (immutable tags,
  scan-on-push, lifecycle), S3 (versioning, public-access block, lifecycle),
  IAM (scoped S3/ECR/Logs/SSM/KMS), observability (log group, KMS-encrypted SNS),
  compute (optional IMDSv2 EC2, encrypted gp3, egress-only SG).
- `terraform init -backend=false` installed AWS provider 5.100.0;
  `fmt -check` and `validate` pass. No apply performed.

## 8. Kubernetes, GitOps and CI

- Helm chart: Deployment + initContainer model bootstrap, Service, optional
  Ingress/HPA/PDB/NetworkPolicy/ServiceMonitor/PVC, secret guard, NOTES.
- Kustomize base and `local`/`aws` overlays; ArgoCD AppProject + Application.
- Workflows: CI (quality, tests, Terraform, Helm/Kustomize, Docker, Trivy,
  Checkov), GHCR release with SBOM/provenance, manual GitOps promotion PR.
- Dependabot for pip, npm, Actions, Docker, Terraform.
- Rendered charts: 9 Kubernetes objects per path; lint 0 failures.

## 9. Frontend

- Next.js 15 App Router dashboard with typed API client, incident panel, RAG panel
  and severity simulator; dark responsive CSS.
- `next build` succeeds on Next 15.5.29 with strict TypeScript.
- Windows quirk: `node_modules/.bin/next.cmd` breaks when the repo path contains
  `&` (`Cloud & DevOps`). Workaround: `node node_modules/next/dist/bin/next build`.
  Linux/CI and the container are unaffected.

## 10. Container runtime

- Built `nexus-ai-api:local` (796 MB) with `python:3.12-slim`.
- Windows reserves TCP 7910–8009 (Hyper-V exclusions), so publishing `8000:8000`
  silently produced no host mapping. Remapped API to **8010** and Chroma to
  **8020**; documented the constraint.
- Chroma had no healthcheck, so the API raced it and fell back to memory. Added a
  Python `urllib` heartbeat healthcheck and `condition: service_healthy`.
- Model loading took ~15 s on first readiness probe; added startup warm-up so
  `/health/ready` stays fast and Kubernetes probes do not flap.
- Stack result: postgres, redis, chroma, api all healthy; smoke 5/5; Chroma store
  active (36 chunks); Redis cache hit 0.8 ms; Postgres row verified.

## 11. Security scan and remediation

- Installed Trivy 0.77.0 locally (cache on G:).
- Filesystem scan found:
  - postcss 8.4.31 HIGH ×2 (fixed in 8.5.12/8.5.18) → npm override to 8.5.34.
  - SNS topic unencrypted (AWS-0095) → customer-managed KMS key.
  - S3 buckets using SSE-S3 (AWS-0132) → KMS key with rotation + bucket keys.
  - SNS with AWS-managed key still flagged (AWS-0136) → dedicated CMK.
- After remediation: 0 HIGH/CRITICAL for `infra/terraform`.
- Image scan initially reported Debian 13 openssl/libzstd HIGH issues → added
  `apt-get upgrade` to the Dockerfile; rescan reports **0** HIGH/CRITICAL.
- MLflow server tag aligned from 2.17.2 to 3.18.0 to match the client.

## 12. Documentation and release

- README, CONTRIBUTING, CHANGELOG and the eight required docs written from actual
  command output, including known gaps.
- Four commits on `main` grouped by domain (core, UI, infra, docs); `develop`
  branched from the release commit.

## 13. Final verification and CI

- Frontend image built as a Next.js standalone server (352 MB) and started at
  `http://localhost:3001`; API stays on `:8010`.
- First frontend Trivy scan surfaced 33 npm-tooling findings (1 CRITICAL, 32 HIGH)
  inside `node:22-alpine`. The runtime never needs npm, so the Dockerfile now
  deletes `/usr/local/lib/node_modules/npm` and the `npm`/`npx` shims; rescan 0.
- API image rebuilt at 813 MB with `apt-get upgrade`; Trivy 0 HIGH/CRITICAL.
- Docker Desktop twice failed to start (`dockerd` SIGILL inside WSL) while the
  host disk was at 0 bytes free. Recovered by clearing pip/temp caches, restarting
  Docker Desktop and `wsl --shutdown`; the Compose stack came back healthy.
- Browser E2E in Chromium against the dashboard: API ready, 36 chunks,
  model 81.6%, incident created, analysis with citations, RAG answer, and
  `critical` prediction at 88.0%; 0 console errors.
- Final local gates: 58 tests in 6.9 s at 78% coverage, ruff, format and mypy clean.
- Pushed `main` + `develop`. First CI run failed because
  `aquasecurity/trivy-action@0.28.0` no longer resolves; pinned `v0.36.0`.
  Second run `47643971204` is green: Python quality/tests, Terraform, Helm,
  Container build and Security scans all pass. Checkov still emits the advisory
  `CKV_AWS_144` (cross-region replication), accepted for the single-region demo.
- Follow-up Checkov annotations `CKV_AWS_382`/`CKV_AWS_23` were fixed rather than
  accepted: the demo security group now allows only described HTTPS, DNS and NTP
  egress instead of all protocols. `terraform validate` and `trivy config`
  (0 HIGH/CRITICAL) re-run clean.
- Installed ansible-lint 26.11.1 (core 2.22.1) through `uv tool` in WSL and added
  `infra/ansible/requirements.yml` for `community.general`. First lint failed on
  the missing collection; after installing 12.6.8, `ansible-lint` passes with
  0 failures/0 warnings (production profile, 10 files). Added an Ansible lint job
  to CI. Roles are not applied to a host.


