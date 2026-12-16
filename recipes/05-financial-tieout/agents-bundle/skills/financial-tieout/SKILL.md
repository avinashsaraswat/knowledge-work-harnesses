---
name: financial-tieout
description: Draft or revise an earnings and valuation flash note from structured XBRL facts with deterministic period-alignment and Decimal ratio recomputation checks.
---

# Financial Analysis Tie-Out Procedure

Synthetic data only. Never run this skill on confidential supervisory information, material non-public information, or proprietary client portfolios on any unapproved service. Works in Google Antigravity, terminal hook runtimes, and standalone batch loops when preparing `valuation-note.md` from `filings/Q3-facts.json`.

## Capability Tiers and Subagent Split

1. **Fast XBRL period scan (`filing-scanner` subagent, fast read-only scanner tier)**: List every period key (`FY26-Q3`, `FY25-Q3`, `FY26-9M`) and GAAP line item in `filings/Q3-facts.json`.
2. **Full-file draft (lead session, primary reasoning tier)**: Write `valuation-note.md` in a single full-file write operation (without partial patches or append mode), tagging quarterly sentences with `[FY26-Q3]`, computing YoY revenue growth and GAAP operating margin to one decimal place from `filings/Q3-facts.json`, stating only drivers backed by `filings/Q3-facts.json`, and keeping `## Analyst sign-off` untouched.
3. **Clean-context audit (`valuation-refuter` subagent, primary reasoning tier)**: Run `valuation-refuter` in a fresh context window to check period alignment, GAAP labels, ratio math, and unbacked causal claims. In hookless runtimes, run `python3 -I tools/verify.py <workspace>` until exit code `0`.

## Notice

<!-- disclaimer:start -->
Personal project by Avinash Saraswat, made on my own time and my own machine. It runs in Google Antigravity™, the publicly available agentic development platform. Antigravity is my employer's product: I work at Google Cloud on AI infrastructure. This repository is not a Google product and is not affiliated with, endorsed by or supported by Google. Views are my own.
<!-- disclaimer:end -->

Google Antigravity, Gemini, Google Docs, Google Sheets, Google Slides, and Google Drive are trademarks of Google LLC.
