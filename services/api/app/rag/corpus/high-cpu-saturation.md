# Runbook: High CPU saturation

Service impact: API latency increases, request queues grow, and 5xx errors climb once CPU
sustains above 85% for more than five minutes.

## Symptoms

- `container_cpu_usage_seconds_total` rate is above 0.85 of the CPU limit.
- p95 latency doubles while request volume is flat.
- Autoscaler reports `maxReplicas` reached.
- Thread pools or async workers show queue depth growth.

## Immediate actions

- Check whether a recent deployment or traffic spike correlates with the CPU ramp.
- Scale the deployment horizontally by one replica if the HPA is not already at max.
- Enable rate limiting on the ingress for the affected route to protect the critical path.
- Capture a five-minute CPU profile before scaling down, so the cause is not lost.
- If a single pod is hot, delete the pod so the scheduler replaces it on a healthy node.

## Diagnosis

Compare per-pod CPU to the service baseline. A single hot pod suggests a stuck loop or an
uneven load balancer. Uniform saturation across pods indicates real traffic growth or an
expensive code path. Inspect recent configuration changes, feature flags, and cache hit rate.

## Escalation

Escalate to the owning service team if CPU remains above 90% after two scale-out events, or
if the database connection pool is also saturated.

## Verification

CPU should fall below 70% and p95 latency should return to the pre-incident baseline within
ten minutes of the mitigation.
