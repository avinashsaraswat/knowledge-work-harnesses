---
name: evalloop
description: Run a bounded evaluator loop on memo.md with a named evidence-and-register lens in a fresh context window, preserving authorship boundaries and stopping on explicit convergence.
---

# Adversarial Research Critic Procedure

Synthetic data only. Never run this skill on confidential supervisory information, client files, or non-public records on any unapproved service. Works in Google Antigravity, terminal hook runtimes, and standalone batch loops to pressure-test `memo.md` against `sources.md`.

## Named Lens, Authorship Boundary, and Convergence

1. **Cold skeptical pass (`memo-critic` subagent, primary reasoning tier)**: Run `memo-critic` in a fresh context window under the **evidence-traceability and plain-register lens**: challenge every number and causal claim in `memo.md` against `sources.md`, and flag placeholders, em or en dashes, and promotional words.
2. **Grounded revision (lead session, primary reasoning tier)**: Preserve the author's argument structure and never edit `sources.md`. Replace any figure absent from `sources.md` in a single full-file write operation, clear `[TBD]`, `[TODO]`, and `[UNANCHORED]` markers, remove dashes and promotional adjectives, and close `memo.md` with a substantive `## Limits` section stating where the evidence stops.
3. **Explicit stop condition (at most 3 passes)**: Converge and stop once zero unbacked numbers, zero placeholders, and zero style violations remain and `## Limits` is populated. In hookless runtimes, verify convergence with `python3 -I tools/verify.py <workspace>`.

## Notice

<!-- disclaimer:start -->
Personal project by Avinash Saraswat, made on my own time and my own machine. It runs in Google Antigravity™, the publicly available agentic development platform. Antigravity is my employer's product: I work at Google Cloud on AI infrastructure. This repository is not a Google product and is not affiliated with, endorsed by or supported by Google. Views are my own.
<!-- disclaimer:end -->

Google Antigravity, Gemini, Google Docs, Google Sheets, Google Slides, and Google Drive are trademarks of Google LLC.
