---
name: claim-tieout
description: Draft or update an executive brief from evidence/EV-##.md pages with a source citation after every figure, a clean-context refutation subagent pass, and an untouched human Sign-off section.
---

# Maker-Checker Claim Tie-Out Procedure

Synthetic data only. Never run this skill on confidential supervisory information, client files, or non-public records on any unapproved service. Works in Google Antigravity, terminal hook runtimes, and standalone batch loops when updating `brief.md` from `evidence/`.

## Capability Tiers and Subagent Split

1. **Plan and full-file draft (lead session, primary reasoning tier)**: Read `evidence/EV-01.md` and `evidence/EV-02.md`, then write the complete updated `brief.md` in a single full-file write operation (without partial patches or append mode), placing an `[EV-##]` citation tag on every sentence that states a figure. Preserve `## Sign-off` verbatim (`Status: Draft waiting on review` and `Approved by: [pending human reviewer]`).
2. **Clean-context cross-read (`claim-refuter` subagent, primary reasoning tier)**: Run `claim-refuter` in a fresh context window to check every cited figure and metric label in `brief.md` against `evidence/` before ending the turn.
3. **Verification**: In hook-enabled runtimes the Stop hook checks every figure automatically; in hookless runtimes run `python3 -I tools/verify.py <workspace>` until exit code `0`.

## Notice

<!-- disclaimer:start -->
Personal project by Avinash Saraswat, made on my own time and my own machine. It runs in Google Antigravity™, the publicly available agentic development platform. Antigravity is my employer's product: I work at Google Cloud on AI infrastructure. This repository is not a Google product and is not affiliated with, endorsed by or supported by Google. Views are my own.
<!-- disclaimer:end -->

Google Antigravity, Gemini, Google Docs, Google Sheets, Google Slides, and Google Drive are trademarks of Google LLC.
