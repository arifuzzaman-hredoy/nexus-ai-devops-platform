# Changelog

All notable changes to this project are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the project uses
[Semantic Versioning](https://semver.org/).

## [Unreleased]

### Planned
- OIDC authentication and per-tenant RBAC.
- Langfuse tracing and LangChain tool calling.
- Alertmanager → incident auto-creation webhook.
- Model drift monitoring and scheduled retraining.
- Approved AWS sandbox apply + remote Terraform state.
- k6 load tests and published SLOs.

## [0.1.0] — 2026-12-06

### Added
- FastAPI incident intelligence API: CRUD, analysis, predictions, RAG, health and
  Prometheus metrics.
- RandomForest severity model with a shared feature contract, versioned artifacts
  and MLflow tracking.
- RAG pipeline over six runbooks with 36 chunks, citations, hash/Ollama/
  sentence-transformers embeddings, in-memory and Chroma stores, extractive/
  Ollama/OpenAI answers and a Redis cache.
- Next.js 15 dashboard with incident creation/analysis, runbook Q&A and a severity
  simulator.
- Ops automation package (audit, backup, cleanup, healthcheck, log analyzer, CLI)
  and six Bash scripts.
- Docker images and a Compose stack with `frontend`, `mlops`, `llm` and
  `observability` profiles.
- Terraform modules for network, ECR, S3, IAM, observability and optional EC2;
  dev environment with validate-only workflow.
- Ansible baseline and Docker roles for Ubuntu.
- Helm chart, Kustomize overlays, ArgoCD AppProject/Application.
- GitHub Actions CI, GHCR release with SBOM/provenance, GitOps promotion PR,
  Dependabot for five ecosystems.
- Prometheus rules (5 alerts), Alertmanager, Grafana dashboard (6 panels), Loki,
  Promtail and an OTel Collector pipeline.
- Documentation: status, roadmap, architecture, technology matrix, implementation
  log, test, security and cost reports.

### Fixed
- Backup archives used Windows path separators; now POSIX-safe.
- Model metadata was missing `mlflow_run_id`.
- MLflow 3 blocked the filesystem store; guarded with
  `MLFLOW_ALLOW_FILE_STORE` for `file:` URIs only.
- Chroma startup race caused a silent in-memory fallback; added a healthcheck and
  `service_healthy` dependency.
- First readiness probe paid a 15 s model load; added startup warm-up.
- Trivy findings: postcss 8.4.31 CVEs, Debian openssl/libzstd CVEs, unencrypted
  SNS, S3 without a customer-managed key.

### Known limitations
- No cloud apply, no Ansible execution, no Kubernetes cluster in the demo.
- Static API key only; read endpoints are unauthenticated in local mode.
- Langfuse and LangChain are not integrated.
