---
name: incident-postmortem
description: Draft or revise an evidence-first engineering postmortem from telemetry/events.jsonl and adr/*.md with UTC chronology and ADR compliance checks.
---

# Evidence-First Incident Postmortem Procedure

Synthetic data only. Never run this skill on confidential supervisory information, production credentials, customer identifiers, or non-public incident logs on any unapproved service. Works in Google Antigravity, terminal hook runtimes, and standalone batch loops when preparing `postmortem.md` from `telemetry/events.jsonl` and `adr/`.

## Capability Tiers and Subagent Split

1. **Fast telemetry and ADR scan (`log-correlator` subagent, fast read-only scanner tier)**: Read `telemetry/events.jsonl` and `adr/*.md` and return the UTC-sorted event index and active ADR identifiers.
2. **Full-file draft (lead session, primary reasoning tier)**: Write `postmortem.md` in a single full-file write operation (without partial patches or append mode), ordering `## Timeline` strictly by UTC timestamp with `[EVT-###]` tags, linking every bullet under `## Corrective actions` to its governing `[ADR-###]`, and preserving `## Review sign-off`.
3. **Clean-context review (`postmortem-skeptic` subagent, primary reasoning tier)**: Run `postmortem-skeptic` in a fresh context window to challenge causal ordering, hypothesis labels, and ADR compliance. In hookless runtimes, run `python3 -I tools/verify.py <workspace>` until exit code `0`.

## Notice

<!-- disclaimer:start -->
Personal project by Avinash Saraswat, made on my own time and my own machine. It runs in Google Antigravity™, the publicly available agentic development platform. Antigravity is my employer's product: I work at Google Cloud on AI infrastructure. This repository is not a Google product and is not affiliated with, endorsed by or supported by Google. Views are my own.
<!-- disclaimer:end -->

Google Antigravity, Gemini, Google Docs, Google Sheets, Google Slides, and Google Drive are trademarks of Google LLC.
