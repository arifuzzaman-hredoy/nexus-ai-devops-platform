# Security report — NEXUS AI

**Assessment date:** 2026-12-06
**Scope:** repository `main` (pre-release), locally built API image, Terraform
configuration, Kubernetes/Helm manifests, dependency manifests.
**Tools:** Trivy 0.77.0 (fs, image, config), ruff/mypy (not security tools but
included in CI), manual review, Dependabot configuration.
**Not in scope:** live AWS account, running Kubernetes cluster, penetration
testing, runtime container escape testing, LLM prompt-injection evaluation.

---

## 1. Summary

| Area | Result |
| --- | --- |
| Secrets in tracked files | None found (Trivy secret scanner + manual grep) |
| Python dependency vulnerabilities (HIGH/CRITICAL, fixed) | 0 in `uv.lock` |
| npm dependency vulnerabilities (HIGH/CRITICAL) | 2 found (postcss) → remediated |
| API image HIGH/CRITICAL (fixed-only excluded) | 0 after base upgrade |
| Frontend image HIGH/CRITICAL (fixed-only excluded) | 33 → 0 after removing bundled npm |
| Terraform misconfigurations (HIGH/CRITICAL) | 2 classes found → remediated → 0 |
| Kubernetes/Helm misconfigurations (HIGH/CRITICAL) | 0 reported |
| CI supply-chain controls | Dependabot ×5, Trivy, Checkov, SBOM + provenance, pinned action majors |

Two real HIGH classes were found and fixed during this session; the project is
not claiming a clean scan from the first attempt.

## 2. Threat model (v0.1)

| Asset | Threat | Current control |
| --- | --- | --- |
| Incident data | Unauthorised modification | API key on POST/PATCH/DELETE, constant-time compare |
| Runbook corpus | Poisoned retrieval / prompt injection | Local trusted corpus; answers are extractive and cite sources; no tool execution |
| Model artifact | Tampering / train-serve skew | Local artifacts, feature contract, artifact path controlled by config |
| Secrets | Leakage via repo or images | `.env` ignored, no secrets baked into images, example-only K8s secret |
| Container | Privilege escalation | Non-root UID, read-only rootfs, `no-new-privileges`, all caps dropped, seccomp |
| Cluster | Lateral movement | NetworkPolicy restricts ingress/egress, no SA token automount |
| Cloud | Public bucket / unencrypted data | Public access block, KMS encryption, IMDSv2, egress-only SG |
| Supply chain | Vulnerable dependency / image | Dependabot, Trivy, Checkov, SBOM/provenance, immutable ECR tags |

Out of scope for v0.1: multi-tenant isolation, end-user identity (OIDC), audit
logging to an immutable store, DDoS protection, LLM output safety filters.

## 3. Authentication and authorisation

- `X-API-Key` required for all mutations; compared with
  `secrets.compare_digest` to avoid timing leaks.
- Default key `dev-local-key` is intentionally obvious and must be changed in any
  shared environment (`NEXUS_API_KEY`).
- Read endpoints are open in local mode. For production, put the API behind an
  ingress with OIDC or add JWT validation.
- **Gap:** no RBAC, no per-tenant scoping, no key rotation endpoint, no rate
  limiting. Tracked as post-v0.1 work.

## 4. Application controls

- Pydantic validation on every request body; severity/status are enums.
- SQLAlchemy parameterised queries; no string-built SQL.
- 2 MB request-body ceiling → 413 before routing.
- Security headers: `X-Content-Type-Options`, `X-Frame-Options: DENY`,
  `Referrer-Policy: no-referrer`, request IDs.
- Errors return structured `detail` without stack traces.
- RAG answers are extractive by default, so the system does not execute model
  output and cannot be trivially weaponised into actions.

## 5. Container controls

`services/api/Dockerfile`
- `python:3.12-slim`, `apt-get upgrade` applied at build (fixes Debian 13 openssl
  and libzstd HIGH CVEs), only `curl` added, apt lists removed.
- Dedicated `nexus` system user; no root at runtime.
- Healthcheck via loopback; no shell entrypoint.

Compose
- No `privileged`, no host network/PID, no Docker socket for the API.
- Redis configured with `--save "" --maxmemory 128mb` and an LRU policy.
- Promtail mounts the Docker socket read-only (only in the observability profile).

Kubernetes/Helm
- `runAsNonRoot`, UID/GID 10001, `fsGroup`, `seccompProfile: RuntimeDefault`.
- `readOnlyRootFilesystem`, `allowPrivilegeEscalation: false`, capabilities `ALL`
  dropped, `automountServiceAccountToken: false`.
- Liveness/readiness probes, PDB, HPA, NetworkPolicy.
- Secret template fails Helm rendering when `secrets.create=true` without a key.

## 6. Infrastructure controls

- S3: versioning, public-access block (all four flags), TLS-only policy is not
  yet enforced (see residual risks), lifecycle rules, SSE-KMS with a
  customer-managed key, bucket keys enabled.
- SNS: customer-managed KMS key with rotation (AWS-0136/0095 remediated).
- IAM: instance role limited to bucket prefix, ECR pull, log stream write,
  `ssm:GetParameter` under `/nexus/*`, and KMS use on the artifact key.
- EC2 (optional): IMDSv2 required, encrypted gp3 root, egress limited to
  HTTPS/DNS/NTP with described rules, no public IP by default, SSM AMI lookup.
- ECR: immutable tags, scan-on-push, 15-image lifecycle.
- No long-lived AWS keys in the repo; CI uses `GITHUB_TOKEN` and supports OIDC.

## 7. Scan evidence

### 7.1 Filesystem (Trivy 0.77.0)

```powershell
trivy fs --scanners vuln,secret,misconfig --severity HIGH,CRITICAL `
  --ignore-unfixed --skip-dirs .venv --skip-dirs services/frontend/node_modules .
```

Initial findings and remediation:

| ID | Finding | Fix |
| --- | --- | --- |
| CVE-2026-45623 | postcss 8.4.31 information disclosure/DoS | npm `overrides` → postcss 8.5.34 |
| CVE-2026-73646 | postcss path traversal in source maps | same override |
| AWS-0095 | SNS topic not encrypted | CMK with rotation |
| AWS-0132 | S3 uses SSE-S3, not a CMK | KMS key + `aws:kms` SSE |
| AWS-0136 | SNS uses AWS-managed key | dedicated CMK + alias |

After remediation: **0 HIGH/CRITICAL** across dependencies, secrets and
Terraform. `uv.lock` reports 0 vulnerabilities.

### 7.2 Container images

```powershell
trivy image --severity HIGH,CRITICAL --ignore-unfixed nexus-ai-api:local
trivy image --severity HIGH,CRITICAL --ignore-unfixed nexus-ai-frontend:local
```

API image — initial scan: Debian 13 `openssl` and `libzstd` HIGH CVEs with fixes
available. Fix: `apt-get -y upgrade` in the image build. Rescan: **0 findings**
(JSON report `security/reports/trivy-image-api.json`, git-ignored).

Frontend image — initial scan: **33 findings (1 CRITICAL, 32 HIGH)** inside the
npm CLI bundled in `node:22-alpine` (`tar`, `sigstore`, `pacote`, `picomatch`,
`ip-address`, `cross-spawn`, `brace-expansion`). The standalone runtime does not
need npm, so the Dockerfile now removes `/usr/local/lib/node_modules/npm` and the
`npm`/`npx` shims. Rescan: **0 findings**.

### 7.3 Kubernetes / Helm

Trivy config reported 0 misconfigurations for all Helm templates, Kustomize base
manifests, ArgoCD applications and both Dockerfiles.

## 8. Secrets review

- `.env`, `*.pem`, `*.key`, credentials files and `secrets/` are ignored.
- Only `.env.example` and `secret.example.yaml` are tracked; both contain
  placeholders (`CHANGE_ME`, `REPLACE_ME`) and no real values.
- Trivy secret scanner found nothing in the repository.
- Git history does not exist publicly yet; the first push must be checked with
  `git log -p` for accidental values before publishing.

## 9. Residual risks

| Risk | Severity | Mitigation / plan |
| --- | --- | --- |
| Shared static API key, no identity provider | High for multi-user deployments | Add OIDC/JWT + RBAC before exposing publicly |
| No rate limiting / WAF | Medium | Add ingress rate limits or API gateway |
| Read endpoints unauthenticated | Medium | Require auth for all routes in production mode |
| S3 bucket policy does not deny non-TLS requests | Medium | Add `aws:SecureTransport = false` deny statement |
| No image signing / admission control | Medium | cosign + Kyverno policy in post-v0.1 |
| No dependency pinning to hashes in `requirements.txt` | Medium | Generate hashed lock for container builds |
| Prompt injection through incident text | Medium | Extractive answers, citations, no tool calls; add input filtering |
| Checkov only advisory and only in CI | Low | Make it blocking after tuning; `CKV_AWS_144` (S3 cross-region replication) is accepted for a single-region demo |
| Trivy DB freshness | Low | CI runs on every push; Dependabot keeps images current |
| Docker socket mounted into Promtail | Low | Read-only; restrict to observability nodes |

## 10. Recommended next actions

1. Add TLS-only bucket policy and access logging.
2. Implement OIDC auth (e.g., Auth0/Keycloak) and per-service API keys.
3. Add `cosign` signing + SLSA provenance verification in ArgoCD.
4. Run `checkov` locally and make HIGH findings blocking.
5. Add a rate limiter (ingress annotations or `slowapi`).
6. Perform a prompt-injection test suite against the RAG endpoint.
