# Security

<!-- disclaimer:start -->
Personal project by Avinash Saraswat, made on my own time and my own machine. It runs in Google Antigravity™, the publicly available agentic development platform. Antigravity is my employer's product: I work at Google Cloud on AI infrastructure. This repository is not a Google product and is not affiliated with, endorsed by or supported by Google. Views are my own.
<!-- disclaimer:end -->

## Reporting a problem

Report a security problem through GitHub private vulnerability reporting on this repository. Open the Security tab and choose "Report a vulnerability". The report reaches me privately. Please do not open a public issue for it. There is no email address for reports.

I read reports on my own time. I will acknowledge a report within seven days and say what I plan to do.

## What is in scope

- The hook scripts under `plugins/*/scripts/` and `recipes/*/agents-bundle/scripts/`. When you switch a hook on in a staged workspace, it runs `python3` on your machine on every matching event in that workspace.
- `try.py` and the tools under `tools/`, which stage workspaces, run offline checks, run headless batches and score receipts.
- Anything in a receipt that leaks a path, a user name, an email address or a token past the scrubber.

## What each script may do

Every script uses the Python standard library only and opens no network connection. Each one opens with a header that states what it reads, what it writes and its exit codes. Hooks ship switched off, and a hook stays inert in any workspace without the desk's or recipe's opt-in file. `docs/what-runs.md` lists every script, its trigger and whether it fails open or closed.

A report is in scope if a script does something its header does not state, or writes outside the workspace it was given. It is also in scope if a gate lets through a write it says it refuses.

## Out of scope

Security questions about Google Antigravity itself go to Google's vulnerability reward program. This repository's private channel covers the desks only.

## Supported versions

Only the latest release gets fixes. In v0.x that is the newest `v0.1.x` tag.

Google Antigravity, Gemini, Google Docs, Google Sheets, Google Slides, and Google Drive are trademarks of Google LLC.
