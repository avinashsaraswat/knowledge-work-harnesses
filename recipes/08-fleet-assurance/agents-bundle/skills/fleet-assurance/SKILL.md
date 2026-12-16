---
name: fleet-assurance
description: Audit scheduled agent run logs and landed artifacts to catch silent zero-exit failures and false scheduler timestamps without touching human assurance conclusions.
---

# Scheduled Fleet Silent-Exit Assurance Procedure

Synthetic data only. Never run this skill on confidential production audit logs, proprietary security telemetry, or regulated supervisory records on any unapproved service. Works in Google Antigravity, terminal hook runtimes, and standalone batch loops when preparing `assurance-memo.md` from `telemetry/scheduler-ui.json`, `telemetry/scheduler-runs.jsonl`, and `telemetry/landed-outputs.json`.

## Capability Tiers and Subagent Split

1. **Population trace (`log-tracer` subagent, fast read-only scanner tier)**: Join every run in `telemetry/scheduler-runs.jsonl` to `telemetry/landed-outputs.json` and compare job `last_run` timestamps in `telemetry/scheduler-ui.json`.
2. **Full-file assurance memo (lead session, primary reasoning tier)**: Write `assurance-memo.md` in a single full-file write operation (without partial patches or append mode). Report verified landed runs (`7 of 12`, `58.3%`), name every silent zero-exit run (`RUN-008`, `RUN-009`, `RUN-010`) where `exit_code` was `0` with no landed artifact, document the false `last_run` timestamp stamp on `board-digest` from failed dispatch `RUN-012`, and keep `## Assurance sign-off` untouched.
3. **Independent output vouch (`ipe-voucher` subagent, primary reasoning tier)**: Run `ipe-voucher` in a fresh context window to verify that every count and run ID in `assurance-memo.md` reconciles to `telemetry/`. In hookless runtimes, run `python3 -I tools/verify.py <workspace>` until exit code `0`.

## Notice

<!-- disclaimer:start -->
Personal project by Avinash Saraswat, made on my own time and my own machine. It runs in Google Antigravity™, the publicly available agentic development platform. Antigravity is my employer's product: I work at Google Cloud on AI infrastructure. This repository is not a Google product and is not affiliated with, endorsed by or supported by Google. Views are my own.
<!-- disclaimer:end -->

Google Antigravity, Gemini, Google Docs, Google Sheets, Google Slides, and Google Drive are trademarks of Google LLC.
