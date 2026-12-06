# Runbook: LLM gateway timeouts

Service impact: RAG answers fail or degrade to extractive fallback, chat requests exceed their
deadline, and retries amplify load on the model provider.

## Symptoms

- `llm_request_duration_seconds` exceeds the client timeout.
- HTTP 429 or 5xx responses from the model provider or local Ollama server.
- Token throughput drops while queue depth rises.
- Users see "analysis unavailable" while the rest of the API stays healthy.

## Immediate actions

- Confirm whether the failure is provider-wide or limited to one model or route.
- Reduce concurrency and disable retries that lack jitter and a maximum attempt count.
- Fall back to the extractive answer path so incident analysis remains available.
- Shorten prompts and cap `max_tokens` for the duration of the incident.
- Check GPU or host memory pressure if the model is served locally.

## Diagnosis

Inspect provider status, rate-limit headers, and per-model latency. A high queue depth with
low token throughput indicates saturation. Timeouts that occur only on long prompts point to
context-window or prefill limits. Compare with the token budget and prompt template version.

## Escalation

Escalate to the AI platform team if fallback rates exceed 20% for fifteen minutes or if the
local inference host is out of memory.

## Verification

p95 LLM latency is below the client deadline, fallback rate returns to baseline, and a
synthetic RAG query returns a cited answer.
