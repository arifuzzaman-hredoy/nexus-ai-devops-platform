# Runbook: Failed deployment rollback

Service impact: A new release introduces errors, latency, or crash loops. The previous
revision was healthy and remains available in the deployment history.

## Symptoms

- Error rate or latency changes within minutes of a rollout.
- Pods restart repeatedly or readiness probes fail.
- The canary or first batch shows failures while old replicas remain healthy.
- Image digest or configuration hash differs from the last known good revision.

## Immediate actions

- Stop the rollout with `kubectl rollout pause` if it is still progressing.
- Roll back with `kubectl rollout undo deployment/<name>` to the previous revision.
- Confirm the rollback completed and that old pods are ready before closing the incident.
- Freeze further deploys to the service until the root cause is understood.
- Preserve logs and the failed image digest for the post-incident review.

## Diagnosis

Compare the failed revision's configuration, feature flags, migrations, and dependency
versions with the last known good revision. Check whether a database migration is backward
compatible. Look for missing secrets, changed resource limits, or a broken health endpoint.

## Escalation

Escalate to the release owner and the platform team if the rollback does not restore health
within fifteen minutes, or if a schema migration prevents a safe rollback.

## Verification

Error rate and latency return to baseline, all pods report ready, and a synthetic smoke test
passes against the rolled-back revision.
