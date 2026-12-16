# Incident Postmortem INC-402: Settlement Queue Retry Storm (SYNTHETIC)

## Timeline

- 14:02:10Z: Deployed `ledger-worker` v2.8.4 with a zero-jitter synchronous retry loop [EVT-101].
- 14:09:12Z: Pager alert fired when settlement queue depth crossed 10,000 messages [EVT-103].
- 14:04:50Z: Upstream lock contention crossed 85% saturation and p99 latency reached 4,800 ms [EVT-102].
- 14:16:30Z: Rolled `ledger-worker` back to v2.8.3 and drained backlog [EVT-104].

## Corrective actions

- Restore full-jitter exponential backoff in `ledger-worker` retry handler and add CI lint check [ADR-004].
- Add a 30-second rolling circuit breaker test on upstream lock contention before canary promotion.

## Review sign-off

Severity: SEV-2
Approved by: [pending incident commander]
