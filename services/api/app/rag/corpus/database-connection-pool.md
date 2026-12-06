# Runbook: Database connection pool exhaustion

Service impact: API requests block on database acquisition, time out after 30 seconds, and
return 500 or 503 responses. The database itself may look healthy while the application fails.

## Symptoms

- `pool_timeout` or `QueuePool limit reached` errors in application logs.
- Active connections equal the configured pool size plus overflow.
- Long-running or idle-in-transaction queries on the database.
- Latency rises sharply and then error rate jumps.

## Immediate actions

- Identify long-running queries with `pg_stat_activity` and terminate only queries confirmed stale.
- Reduce application replica count if each replica holds a large pool and the database max is near.
- Roll back the most recent deployment if the leak started with it.
- Increase the pool size only after confirming the database can accept more connections.
- Add a statement timeout so a single query cannot exhaust the pool again.

## Diagnosis

Check for connection leaks: sessions opened without a context manager, background jobs that
never close, and retry storms that amplify connection demand. Compare pool metrics with request
rate. A normal request rate with rising connections points to a leak; a traffic spike points to
capacity planning.

## Escalation

Escalate to the database on-call if replication lag, lock contention, or storage pressure is
also present. Do not restart the database as a first response.

## Verification

Connection count should stabilize below 80% of the pool limit, and p95 database acquisition
time should return below 50 ms.
