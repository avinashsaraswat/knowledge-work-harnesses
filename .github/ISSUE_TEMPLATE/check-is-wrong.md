---
name: A check is wrong
about: A desk's gate, tie-out or acceptance check passed or failed when it should not have.
title: "[check] <desk>: <one line>"
labels: check-is-wrong
---

Use synthetic files only. Before you paste anything, replace your home folder, user name, workspace path and any email address with placeholders such as `<ws>` and `<user>`.

## Desk

Which desk, and which version (`version` in its `plugin.json`).

## Scenario

The scenario id, such as `update-day-080`, or "my own synthetic files". If it is your own files, describe them in a sentence. Do not attach them.

## What you saw

The check code (for example `G4d`, `T6` or `A09`), what it reported, and what you expected it to report. One case per issue.

If you think a security question concerns Google Antigravity itself, do not open an issue; see `SECURITY.md`.

## Your receipt, as text

Paste `accept.json` and the relevant lines of `tools.jsonl` from the receipt folder, or the gate's reason line from your run. Paste text, not screenshots.

## Build

The Google Antigravity CLI version (`agy --version`), the app version if you used the app, and your macOS version. The Gemini model slug you passed with `--model`; every number will come from declared batches on Gemini models only, and none has run yet.
