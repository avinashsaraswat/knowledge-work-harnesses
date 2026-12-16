---
id: ADR-004
status: accepted
synthetic: true
---

# ADR-004: Exponential Backoff with Full Jitter on Queue Retries (SYNTHETIC)

All `ledger-worker` retry loops must apply exponential backoff (`base = 200 ms`, `cap = 10 s`) with full random jitter so transient lock contention never triggers synchronized retry storms.
