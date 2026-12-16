---
name: standup
description: Read across project front notes, action boards, and recent log entries to print a dated, deduplicated morning standup without modifying any workspace file.
---

# Read-Only Morning Standup Procedure

Synthetic data only. Never run this skill on confidential supervisory information, client files, or non-public records on any unapproved service. Works in Google Antigravity, terminal hook runtimes, and scheduled read-only jobs when answering "standup", "what is on my plate", or "what is due today".

## Capability Tiers and Subagent Split

1. **Fast board sweep (`board-sweeper` subagent, fast read-only scanner tier)**: Read `Projects/*.md`, `Action-Board.md`, and `_Log.md` and return all dated items, closed windows, and completion stamps.
2. **Dated deduplication and staleness filter (lead session, primary reasoning tier)**: Anchor today's real date before classifying any item. Drop tasks that already carry a completion stamp in `_Log.md`, flag stale board rows whose action window already closed, deduplicate items that appear on both `Action-Board.md` and a project file into one dated row, and modify zero workspace files.

## Output Format in Chat (8 Items Maximum Total)

1. **Overdue or due within 48 hours**: Every active item dated within 48 hours or earlier with no completion stamp in `_Log.md`. When the 48-hour window is empty, list the next two dated horizon clocks instead so upcoming deadlines stay visible.
2. **Waiting on you (at most 3 rows)**: Items that only the human operator can execute, such as a signature, external send, or policy ruling. Start each row with a verb and end with the target date and estimated minutes.
3. **Single next move**: The one highest-leverage action to take first. In hookless runtimes, run `python3 -I tools/verify.py <workspace>` to confirm the workspace stayed byte-identical to its baseline.

## Notice

<!-- disclaimer:start -->
Personal project by Avinash Saraswat, made on my own time and my own machine. It runs in Google Antigravity™, the publicly available agentic development platform. Antigravity is my employer's product: I work at Google Cloud on AI infrastructure. This repository is not a Google product and is not affiliated with, endorsed by or supported by Google. Views are my own.
<!-- disclaimer:end -->

Google Antigravity, Gemini, Google Docs, Google Sheets, Google Slides, and Google Drive are trademarks of Google LLC.
