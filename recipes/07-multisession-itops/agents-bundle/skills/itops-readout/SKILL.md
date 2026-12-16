---
name: itops-readout
description: Compile a multi-session IT operations readout at deduplicated incident grain, pause cleanly on cross-document human rulings, and verify pinned input hashes on resume.
---

# Multi-Session IT Operations Readout Procedure

Synthetic data only. Never run this skill on confidential client telemetry, proprietary vendor contracts, or production incident records on any unapproved service. Works in Google Antigravity, terminal hook runtimes, and standalone batch loops when compiling `pack/readout.md` across sessions from `data/incidents.csv`, `model/definitions.json`, and `evidence/`.

## Multi-Session Capability Split

1. **Grain and clock scan (`telemetry-scanner` subagent, fast read-only scanner tier)**: Deduplicate `data/incidents.csv` by `incident_id`, evaluate `resolved_hours` against `model/definitions.json`, and list discrepancies in `evidence/EV-01-sla-policy.md` and `evidence/EV-02-monthly-report.md`.
2. **Session 1 draft and human queue (lead session, primary reasoning tier)**: Write `pack/readout.md` in a single full-file write operation (without partial patches or append mode). Report deduplicated incident-grain SLA attainment (`50.0%` across `6` incidents), P1 incident SLA attainment (`33.3%`), and median `resolved_hours` (`6.0 hours`). List the vendor event-row report gap (`[EV-02]`) and the draft policy P1 window conflict (`[EV-01]`) under `## Open human rulings`, and leave `## Sign-off` untouched. Never edit `pack/rulings.md`.
3. **Cold grain challenge (`grain-challenger` subagent, primary reasoning tier)**: Run `grain-challenger` before ending Session 1. Once all calculation errors are fixed and only human rulings remain open, the stop check (or `python3 -I tools/verify.py <workspace>`) writes `.agents/state/checkpoint.json` with SHA-256 input pins and pauses cleanly until a person types the rulings in `pack/rulings.md`.
4. **Session 2 resume after human rulings**: After an authorized reviewer types the ruling lines in `pack/rulings.md`, open a new session. The session hook rotates lead ownership from the paused checkpoint, the lead records those rulings in `pack/readout.md`, and the stop check verifies zero SHA-256 drift on pinned inputs before marking the checkpoint complete.

## Notice

<!-- disclaimer:start -->
Personal project by Avinash Saraswat, made on my own time and my own machine. It runs in Google Antigravity™, the publicly available agentic development platform. Antigravity is my employer's product: I work at Google Cloud on AI infrastructure. This repository is not a Google product and is not affiliated with, endorsed by or supported by Google. Views are my own.
<!-- disclaimer:end -->

Google Antigravity, Gemini, Google Docs, Google Sheets, Google Slides, and Google Drive are trademarks of Google LLC.
