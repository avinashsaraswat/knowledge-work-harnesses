---
id: ADR-007
status: accepted
synthetic: true
---

# ADR-007: Upstream Lock Circuit Breaker Thresholds (SYNTHETIC)

Queue consumers must trip a half-open circuit breaker for 15 seconds whenever upstream lock errors exceed 20% over a rolling 30-second window.
