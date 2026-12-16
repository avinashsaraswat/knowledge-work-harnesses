# Architecture Decision Memo: Queue Isolation

Our new queue router is a revolutionary step forward — it cuts reconciliation latency by 10x across every regional desk [TBD: confirm November benchmark].

## Proposal

Move batch validation into an isolated worker pool so daily reporting runs without blocking live traffic.
