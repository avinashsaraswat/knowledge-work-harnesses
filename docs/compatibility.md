# Compatibility

<!-- disclaimer:start -->
Personal project by Avinash Saraswat, made on my own time and my own machine. It runs in Google Antigravity™, the publicly available agentic development platform. Antigravity is my employer's product: I work at Google Cloud on AI infrastructure. This repository is not a Google product and is not affiliated with, endorsed by or supported by Google. Views are my own.
<!-- disclaimer:end -->

This file records, for each Google Antigravity CLI version, each desk's status and which claims in the README and docs hold on it. A version's column is filled in after `python3 -I tools/probe.py --all` runs on it.

A claim reads `confirmed on <version>` or `not yet confirmed`. `not yet confirmed` means the desk does not rely on that behaviour on that build. App behaviours with no recorded probe read **check on your build**.

## Builds recorded

| agy version | app version | probes run | date |
|---|---|---|---|
| none yet | none yet | none | none |

## Desk status

| Desk | no build recorded |
|---|---|
| finding-desk | unmeasured |
| filing-desk | unmeasured |
| control-test-desk | unmeasured |
| recon-desk | unmeasured |

## Claims

| Claim | Decided by | no build recorded |
|---|---|---|
| The model slug is accepted and echoed in the `init` event | P00 | not yet confirmed |
| The tool names the agent calls are all classified in each desk's `policy.json` | P01, P16 | not yet confirmed |
| Empty hook output means no opinion | P02 | not yet confirmed |
| A stop refusal sends the agent back, and the agent sees the reason | P03 | not yet confirmed |
| A subagent with a read-only `tools` list cannot change the workspace | P04 | not yet confirmed |
| With the hooks on, the finding desk's gate refuses any workbook write that sets a person-only state, touches the examiner status or adds the word "closed", from the lead or a subagent | P04 or P05, P08, P14, P15 | not yet confirmed |
| PreToolUse, Stop and SessionStart hooks fire inside subagents | P05 | not yet confirmed |
| `model: inherit` resolves to the `--model` slug | P06 | not yet confirmed |
| The subagent model tier this build resolved | P06 | not yet confirmed |
| `--mode accept-edits --sandbox` lets headless writes and subagent dispatch through | P07 | not yet confirmed |
| A hook shipped with `enabled: false` stays silent, and an enabled one fires | P08 | not yet confirmed |
| A headless run in a new folder runs a workspace plugin's enabled hooks without asking first | P08 | not yet confirmed |
| Hooks run with the plugin folder as the working directory | P08 | not yet confirmed |
| A Stop payload's termination reason and idle flag: a normal finish arrives as one the desks check | P03 | not yet confirmed |
| The event stream carries subagents' tool steps | P09 | not yet confirmed |
| A `model_decision` plugin rule loads | P10 | not yet confirmed |
| A plugin in a subfolder installs from a GitHub URL | P11 | not yet confirmed; runs after the repository is public |
| A namespaced slash command expands in a headless prompt, bare and with instruction text after it | P13 | not yet confirmed |
| What happens when a hook outlives its timeout | P14 | not yet confirmed |
| What happens when a hook exits non-zero, prints invalid JSON or has a syntax error | P15 | not yet confirmed |
| Each desk passes `agy plugin validate --strict` | validate | not yet confirmed |
| The app loads plugins from a workspace's `.agents/plugins/` | P12 | **check on your build** |
| Which python3 the app's hooks resolve to | P12 | **check on your build** |
| The app runs a workspace plugin's hooks | P12 | **check on your build** |
| The app asks before running a workspace plugin's hooks | P12 | **check on your build** |
| A hook's `workspacePaths` value for a folder whose name has a space: a plain path, or a percent-encoded `file://` URI the gate decodes | P12 | **check on your build** |
| The app finds a new plugin folder without a restart | none | **check on your build** |
| The app's Customizations tab lists the desk's skill, agents, rule and hooks | none | **check on your build** |
| Planning mode writes an implementation-plan Artifact and waits for review | none | **check on your build** |
| An inline comment on the plan reaches the agent before any file changes | none | **check on your build** |
| A plan review setting stops the agent on every plan | none | **check on your build** |
| Local mode edits the workspace itself, and New worktree mode edits a separate worktree | none | **check on your build** |
| The subagent panel lists each dispatched agent | none | **check on your build** |
| The app writes a walkthrough Artifact and lists the files changed | none | **check on your build** |
| The app and the CLI read the same global customization folders | none | **check on your build** |
| In the CLI's interactive mode, the `/artifact` picker shows plans and takes comments | none | **check on your build** |

Google Antigravity, Gemini, Google Docs, Google Sheets, Google Slides, and Google Drive are trademarks of Google LLC.
