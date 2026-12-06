# Runbook: Kubernetes pod crash loop

Service impact: One or more replicas restart continuously, reducing capacity and potentially
failing readiness. A full outage occurs if all replicas crash.

## Symptoms

- Pod status shows `CrashLoopBackOff` with a rising restart count.
- `kubectl logs --previous` shows a startup exception or configuration error.
- Liveness probes fail shortly after the container starts.
- The deployment reports fewer available replicas than desired.

## Immediate actions

- Read the previous container logs and the pod events before changing anything.
- Describe the pod to check probe configuration, resource limits, and missing secrets.
- Roll back if the crash started with a new revision.
- Increase the startup probe budget only if the application is genuinely slow to boot.
- Fix the configuration or secret reference and restart the rollout.

## Diagnosis

Distinguish application crashes from probe failures and OOM kills. Exit code 137 with a
memory limit hit indicates OOM; a fast non-zero exit usually means a configuration or
dependency error. Check whether the pod can resolve its dependencies and whether the
service account has the required permissions.

## Escalation

Escalate to the service owner if all replicas are down, or if the crash is caused by a shared
dependency such as the database or secret store.

## Verification

Restart count stops increasing, all replicas become ready, and the service smoke test passes
for at least ten minutes.
