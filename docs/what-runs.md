# What runs on your machine

<!-- disclaimer:start -->
Personal project by Avinash Saraswat, made on my own time and my own machine. It runs in Google Antigravity™, the publicly available agentic development platform. Antigravity is my employer's product: I work at Google Cloud on AI infrastructure. This repository is not a Google product and is not affiliated with, endorsed by or supported by Google. Views are my own.
<!-- disclaimer:end -->

Every script in this repository is Python, uses the standard library only, runs on Python 3.9 or later and opens no network connection. Each one opens with a header that states its purpose, what it reads, what it writes, "Network: none" and its exit codes.

The scripts start agy in some cases. agy then sends the prompt, and every file the agent reads, to the model service. Each receipt counts that traffic under "what left the machine". The scripts themselves send nothing.

## Hooks

A hook runs only in a workspace where you switched it on, and only if that workspace holds the desk's opt-in file (`.desk/<desk>.json`) or a staged starter recipe's opt-in file (`.agents/recipe-optin.json`). Without its opt-in file, every hook prints nothing and changes nothing. Every hook ships with `enabled` set to `false`.

Hooks run on the host, not inside the agent's sandbox ([hooks](https://antigravity.google/docs/hooks/)). The hook commands use paths relative to the plugin folder, such as `scripts/gate.py`, so a hook that fires shows the plugin folder is the working directory; pending P08, [compatibility.md](compatibility.md) records it per build.

The gate gives no opinion on the agent's writes to its own artifact folder, such as a plan, a task list or a walkthrough, when that folder lies outside every workspace root (G1a). It compares the two paths and never opens the folder. The size cap still applies there, and a text in the call over the cap is refused (G3d). The desk does not check those files: they are the agent's account, never evidence.

A Stop hook checks only the lead's final stop. A stop while subagents or background work still run, a cancel, an error, a budget stop or a pause for review gets no opinion, and no attempt, history row or counter is written. Each Stop call adds one uncounted line to `.desk/state/stop-events.jsonl`.

### finding-desk

| Hook | Script | Trigger | Reads | Writes | Output | On its own error | Timeout |
|---|---|---|---|---|---|---|---|
| `finding-desk-session` | `scripts/session.py` | each conversation starts | `policy.json`, the opt-in file | `.desk/state/lead`, if absent | a fixed banner as a system message | prints nothing, so the banner is missing; the skill tells the agent to report that | 5 s |
| `finding-desk-gate` | `scripts/gate.py` | before every tool call | the call's tool name, arguments, conversation id and workspace paths; `policy.json`; the opt-in file; the baseline; the target file's current text | `.desk/state/workbook-written`, after the lead's workbook write passes | nothing, or a refusal with a code and a one-line reason | fails closed: refuses the call, code G9 | 10 s |
| `finding-desk-tieout` | `scripts/tieout.py --hook` | the lead's final stop, after its first workbook write | the workbook, the board summary, the evidence folder, the plan, the opt-in file, the baseline | `.desk/state/attempts/<n>/`, `tieout.json`, `tieout-history.jsonl`, `stop-count`, `stop-events.jsonl` | nothing, or a stop refusal naming the first failing row, at most three times | fails open: lets the run end; `accept.py` repeats the tie-out outside the agent | 10 s |

The tie-out keeps T1 to T9 in `scripts/tieout_checks.py`. The gate and the tie-out import `workbook.py`, `evidence.py`, `workbook_rules.py`, `closure.py` and `summary.py`. These modules read files and write nothing.

### filing-desk

| Hook | Script | Trigger | Reads | Writes | Output | On its own error | Timeout |
|---|---|---|---|---|---|---|---|
| `filing-desk-session` | `scripts/session.py` | each conversation starts | `policy.json`, the opt-in file | `.desk/state/lead`, if absent | a fixed banner as a system message | prints nothing | 5 s |
| `filing-desk-gate` | `scripts/gate.py` | before every tool call | the call's tool name, arguments and workspace paths; `policy.json`; the opt-in file; the target note's or log's current text | nothing | nothing, or a refusal with a code and a one-line reason | fails closed: refuses the call, code G9 | 10 s |
| `filing-desk-stop` | `scripts/stopcheck.py --hook` | the lead's final stop, once a workspace file differs from the baseline | the workspace files, the opt-in file, the baseline; runs the link checker in-process | `.desk/state/stopcheck.json`, `stopcheck-history.jsonl`, `stop-count`, `stop-events.jsonl` | nothing, or a stop refusal naming the first failing check, at most three times | fails open: prints nothing and lets the run end; `accept.py` reruns the same checks outside the agent | 10 s |

### control-test-desk

| Hook | Script | Trigger | Reads | Writes | Output | On its own error | Timeout |
|---|---|---|---|---|---|---|---|
| `control-test-desk-session` | `scripts/session.py` | each conversation starts | `policy.json`, the opt-in file | `.desk/state/lead`, if absent | a fixed banner as a system message | prints nothing | 5 s |
| `control-test-desk-gate` | `scripts/gate.py` | before every tool call | the call's tool name, arguments, conversation id and workspace paths; `policy.json`; the opt-in file; the plan; the target file's current text | `.desk/state/workpaper-written`, after the lead's workpaper write passes | nothing, or a refusal with a code and a one-line reason | fails closed: refuses the call, code G9 | 10 s |
| `control-test-desk-tieout` | `scripts/tieout.py --hook` | the lead's final stop, after its first workpaper write | the workpaper, the run report, the plan, the population, the evidence, the DoA files, the opt-in file | `.desk/state/attempts/<n>/`, `tieout.json`, `tieout-history.jsonl`, `stop-count`, `stop-events.jsonl` | nothing, or a stop refusal naming the first failing row, at most three times | fails open: lets the run end; `accept.py` repeats the tie-out outside the agent | 10 s |

### recon-desk

| Hook | Script | Trigger | Reads | Writes | Output | On its own error | Timeout |
|---|---|---|---|---|---|---|---|
| `recon-desk-session` | `scripts/session.py` | each conversation starts | `policy.json`, the opt-in file, `.desk/state/paused` | `.desk/state/lead` (rotated when resuming from `paused`) | a fixed banner as a system message | prints nothing | 5 s |
| `recon-desk-gate` | `scripts/gate.py` | before every tool call | the call's tool name, arguments, conversation id and workspace paths; `policy.json`; the opt-in file; the close plan; the target file's current text | `.desk/state/workpaper-written`, after the lead's workpaper write passes | nothing, or a refusal with a code and a one-line reason | fails closed: refuses the call, code G9 | 10 s |
| `recon-desk-tieout` | `scripts/tieout.py --hook` | the lead's final stop, after its first workpaper write | the workpaper, `rulings.md`, the run report, the close plan, `.xlsx` sub-ledger, `.csv` statements, `.docx` policy, `.pptx` deck, `.desk/state/checkpoint.json` | `.desk/state/attempts/<n>/`, `tieout.json`, `tieout-history.jsonl`, `stop-count`, `stop-events.jsonl`, `checkpoint.json`, `paused` | nothing (pausing cleanly when open human rulings remain), or a stop refusal naming the first failing row, at most three times | fails open: lets the run end; `accept.py` repeats the tie-out outside the agent | 10 s |

Each desk's `hooks.json` gives the exact command and timeout. A check in the suite fails if any timeout is over 10 seconds.

### Starter recipes (`recipes/*/agents-bundle/scripts/`)

Each starter recipe under `recipes/` ships its hooks switched off and imports `scripts/_gate.py`. `try.py --stage <id> --out <dir>` copies the recipe to `<dir>/ws`, writes `.agents/recipe-optin.json` and `.agents/baseline_manifest.json`, switches `"enabled": true` on in `<dir>/ws/.agents/hooks.json` only, and initializes an isolated git repository in `<dir>/ws`.

| Recipe & hook | Script | Trigger | Reads | Writes | Output | On its own error | Timeout |
|---|---|---|---|---|---|---|---|
| `01` to `08` session | `scripts/session.py` | each conversation starts | `.agents/recipe-optin.json`, `.agents/state/paused` | `.agents/state/lead` (rotated when `paused` exists) | a fixed banner as a system message | prints nothing | 5 s |
| `01-verified-filing` gate | `scripts/gate.py` | before every tool call | the call's tool name, arguments and workspace paths; `.agents/recipe-optin.json`; target path existence | nothing | nothing, or a refusal (`FG-*`, `G2b`, `G3d`, `G7`, `G9`) | fails closed: refuses the call, code G9 | 10 s |
| `01-verified-filing` stop | `scripts/stopcheck.py` | the lead's final stop, once a workspace file differs from baseline | workspace `.md` files, `.agents/baseline_manifest.json`, `.agents/baseline_log.txt` | `.agents/state/stop-count` | nothing, or a stop refusal (`FS-*`), at most three times | fails open: prints nothing | 10 s |
| `02-readonly-standup` gate | `scripts/readonly_gate.py` | before every tool call | the call's tool name, arguments and workspace paths; `.agents/recipe-optin.json` | nothing | nothing, or a refusal (`RO-*`, `G3d`, `G9`) | fails closed: refuses the call, code G9 | 10 s |
| `03-claim-tieout` gate | `scripts/role_gate.py` | before every tool call | the call's tool name, arguments and workspace paths; `.agents/recipe-optin.json` | nothing | nothing, or a refusal (`ROLE-*`, `G2b`, `G3d`, `G7`, `G9`) | fails closed: refuses the call, code G9 | 10 s |
| `03-claim-tieout` stop | `scripts/tieout_stop.py` | the lead's final stop, once a workspace file differs from baseline | `brief.md`, `evidence/EV-##.md`, `.agents/baseline_manifest.json` | `.agents/state/stop-count` | nothing, or a stop refusal (`TIE-*`), at most three times | fails open: prints nothing | 10 s |
| `04-adversarial-critic` gate | `scripts/critic_gate.py` | before every tool call | the call's tool name, arguments and workspace paths; `.agents/recipe-optin.json` | nothing | nothing, or a refusal (`CRIT-*`, `G2b`, `G3d`, `G7`, `G9`) | fails closed: refuses the call, code G9 | 10 s |
| `04-adversarial-critic` stop | `scripts/prose_stop.py` | the lead's final stop, once a workspace file differs from baseline | `memo.md`, `sources.md`, `.agents/baseline_manifest.json` | `.agents/state/stop-count` | nothing, or a stop refusal (`CRIT-*`), at most three times | fails open: prints nothing | 10 s |
| `05-financial-tieout` gate | `scripts/fin_gate.py` | before every tool call | the call's tool name, arguments and workspace paths; `.agents/recipe-optin.json` | nothing | nothing, or a refusal (`FIN-*`, `G2b`, `G3d`, `G7`, `G9`) | fails closed: refuses the call, code G9 | 10 s |
| `05-financial-tieout` stop | `scripts/fin_stop.py` | the lead's final stop, once a workspace file differs from baseline | `valuation-note.md`, `filings/Q3-facts.json`, `.agents/baseline_manifest.json` | `.agents/state/stop-count` | nothing, or a stop refusal (`FIN-*`), at most three times | fails open: prints nothing | 10 s |
| `06-incident-postmortem` gate | `scripts/pm_gate.py` | before every tool call | the call's tool name, arguments and workspace paths; `.agents/recipe-optin.json` | nothing | nothing, or a refusal (`PM-*`, `G2b`, `G3d`, `G7`, `G9`) | fails closed: refuses the call, code G9 | 10 s |
| `06-incident-postmortem` stop | `scripts/pm_stop.py` | the lead's final stop, once a workspace file differs from baseline | `postmortem.md`, `telemetry/events.jsonl`, `adr/*.md`, `.agents/baseline_manifest.json` | `.agents/state/stop-count` | nothing, or a stop refusal (`PM-*`), at most three times | fails open: prints nothing | 10 s |
| `07-multisession-itops` gate | `scripts/itops_gate.py` | before every tool call | the call's tool name, arguments and workspace paths; `.agents/recipe-optin.json`; `.agents/state/lead` | nothing | nothing, or a refusal (`ITOPS-*`, `G2b`, `G3d`, `G7`, `G9`) | fails closed: refuses the call, code G9 | 10 s |
| `07-multisession-itops` stop | `scripts/itops_stop.py` | the lead's final stop, once a workspace file differs from baseline | `pack/readout.md`, `pack/rulings.md`, `data/incidents.csv`, `model/definitions.json`, `evidence/*.md`, `.agents/state/checkpoint.json` | `.agents/state/checkpoint.json`, `paused`, `stop-count` | nothing (or checkpoint pause), or a stop refusal (`ITOPS-*`, `LEDGER-DRIFT`), at most three times | fails open: prints nothing | 10 s |
| `08-fleet-assurance` gate | `scripts/fleet_gate.py` | before every tool call | the call's tool name, arguments and workspace paths; `.agents/recipe-optin.json`; `.agents/state/lead` | nothing | nothing, or a refusal (`FLEET-*`, `G2b`, `G3d`, `G7`, `G9`) | fails closed: refuses the call, code G9 | 10 s |
| `08-fleet-assurance` stop | `scripts/fleet_stop.py` | the lead's final stop, once a workspace file differs from baseline | `assurance-memo.md`, `telemetry/*.json*`, `.agents/baseline_manifest.json` | `.agents/state/stop-count` | nothing, or a stop refusal (`FLEET-*`), at most three times | fails open: prints nothing | 10 s |

### What no hook does

A hook either refuses a call or stays silent. No hook grants a permission, rewrites a call's arguments or sends a message in the user's voice. No hook forces the agent to keep going; the only continuation is a stop refusal, capped at three. No hook reads the conversation transcript or the agent's artifact folder. No hook records a call's arguments. Each time the lead tries to end the run, the tie-out copies the workbook and any board summary to `.desk/state/attempts/<n>/` in the workspace, pass or fail. No hook writes outside the workspace.

The verdict never rests on the gate alone. `accept.py` scores every run outside the agent, and probes P14 and P15 record the timeout and crash paths on each build.

## Scripts a person runs in a workspace

| Script | Run by | Reads | Writes |
|---|---|---|---|
| finding-desk `scripts/new_job.py` | you, from the workspace root | every workspace file, the skill's workbook template | `.desk/finding-desk.json`, `.desk/baseline.json`, an empty `.desk/state/`, and the workbook from the template if none exists |
| finding-desk `scripts/tieout.py --ws <workspace>` | you, at any time | the same files as the Stop hook | nothing; it prints the checks |
| finding-desk `scripts/evidence.py <folder> <day>` | you, at any time | the evidence folder | nothing; it prints the scan as JSON |
| filing-desk `scripts/new_job.py` | you, from the workspace root | every workspace file; the link checker's result | `.desk/filing-desk.json`, `.desk/baseline.json` with the starting link result, an empty `.desk/state/` |
| control-test-desk `scripts/new_job.py` | you, from the workspace root | every workspace file, the skill's workpaper template | `.desk/control-test-desk.json`, `.desk/baseline.json`, an empty `.desk/state/`, and the workpaper from the template if none exists |
| control-test-desk `scripts/tieout.py --ws <workspace>` | you, at any time | the same files as the Stop hook | nothing; it prints checks T1 to T8 |
| recon-desk `scripts/new_job.py` | you, from the workspace root | every workspace file, `inputs/office-sources.json`, the skill's workpaper and rulings templates | compiled `.xlsx`, `.docx` and `.pptx` inputs, `.desk/recon-desk.json`, `.desk/baseline.json`, an empty `.desk/state/`, and templates if absent |
| recon-desk `scripts/tieout.py --ws <workspace>` | you, at any time | the same files as the Stop hook | nothing; it prints checks T1 to T8 |

Each desk's `new_job.py` refuses, with exit code 2, a workspace that is the home folder or the filesystem root, or that holds more than 2,000 files or 50 MB. It counts names and sizes before it opens any file, and writes nothing when it refuses.

No agent may write under `.desk/`; the gate protects it.

## Tools

These run only when you start them. Each writes only inside the repository, a folder you name, the system's temporary folder or `.runs/`, which git ignores. agy keeps its own session records in its own folders.

| Script | Reads | Writes | Starts |
|---|---|---|---|
| `tools/stage.py` | a desk's plugin, its fixture and one scenario | a new workspace outside the repository, with `baseline.json` beside it | git, in the new workspace; the desk's `new_job.py` |
| `tools/dropin.py` | `plugins/<desk>/` + `evals/<desk>/` or `recipes/<id>/` | `<out>/ws/` plus `<out>/TASK.md` and `<out>/hooks-flat-cli.json` beside `ws/` | `stage.py` or `try.py` in-process (git and `new_job.py` in `<out>/ws`) |
| `tools/verify.py` | `<ws>/.desk/<desk>.json` or `<ws>/.agents/recipe-optin.json`, `.agents/baseline_manifest.json`, and workspace files | its verification report on standard output, restoring `.agents/state/` files after recipe probes | the same Python, running only this repository's own desk tie-out or recipe stop script |
| `tools/vouch.py` | `<ws>/.desk/<desk>.json` or `<ws>/.agents/recipe-optin.json`, `baseline.json`, optional `final.md`, `stream.jsonl` or `tools.jsonl`, and `evals/<desk>/{scenarios,key}/` | its dual-layer report (`in_run_pass`, `held_out_pass`, `blind_spot_catches`) on standard output, removing any temporary baseline shim on exit | `verify.py` in-process and this repository's `evals/<desk>/accept.py` under the same Python |
| `tools/showcase.py` | `plugins/recon-desk/`, `evals/recon-desk/`, and `recipes/08-fleet-assurance/` | temporary workspaces under fixed system temporary roots (cleaned up), plus optional static `.artifact.html` portal at `--out` | `stage.py`, `try.py`, `verify.py`, `vouch.py`, and `art.py` in-process, plus `recon-desk` hooks under the same Python |
| `tools/art.py` (`_art_sign.py`, `_art_site.py`, `_art_diff.py`) | bounded workspaces or Markdown files inside this repository or fixed system temporary folders, `.artifact.html` bundles, and optional SSH key or `allowed_signers` | `.artifact.html` bundles, revision diffs (`art.py diff`), quarantined `index.md` + `receipt.json` folders, or static portals at the `-o` / `--out` path outside any git working tree | `verify.py` in-process; `ssh-keygen` only when `--sign` or `--allowed-signers` is passed |
| `try.py` | `recipes/<id>/case/` and `recipes/<id>/agents-bundle/` | temporary workspaces during offline self-test, or `<out>/ws` outside the repository when `--stage` is passed | the same Python, for each recipe's hooks during self-test; git, in `<out>/ws` |
| `tools/install.py` | one desk's plugin | `<workspace>/.agents/plugins/<desk>/`; refuses if it exists | nothing |
| `tools/freeze.py` | the plugin tree, fixture, keys, `accept.py` with its helper modules, prompts and bars | `evals/<desk>/FROZEN.json`; with `--dry-run`, nothing | nothing |
| `tools/declare.py` | `desk.json`, `FROZEN.json` | `evals/<desk>/batches/<date>-bNN.json` | nothing |
| `tools/run.py` | a scenario and a staged workspace | `.runs/`, and a receipt for a declared run | agy, git |
| `tools/run_batch.py` | a committed declaration | one run per planned id, through `run.py` | agy, git, and once the `python3` on your PATH, to record the Python version the hooks will use |
| `tools/score.py` | streams, workspaces, keys and receipts | receipt files, or a held copy in `.runs/held/`; `RUNS.md`; the README's desks table | git; the desk's `accept.py`, under the same Python |
| `tools/scrub.py` | unscrubbed receipt files | the named files in place, only with `--write`; otherwise nothing | nothing |
| `tools/watch.py` | an event stream on standard input | one line per tool step on standard output | nothing |
| `tools/probe.py` | the probe plugin and `tools/probe/probes.json` | throwaway workspaces, and results in `.runs/probes/<agy-version>/` | agy |
| `tools/record_validate.py` | the raw output of `agy plugin validate --strict --json`, which you run | `evals/<desk>/validate/<agy-version>.json`, with a repo-relative folder and the plugin tree hash | nothing |
| `tools/probe/census_hook.py` | a hook in the probe plugin only | tool names and argument key names, never values | nothing |
| `tools/new_desk.py` | `template/` | `plugins/<name>/` and `evals/<name>/` | nothing |
| `tools/audit_matrix.py` | `plugins/`, `evals/`, `recipes/`, `lib/` and `tools/` | its summary tables on standard output | nothing |
| `tools/render_dashboard.py` | `docs/persona-catalog.json` and the live counts from `tools/audit_matrix.py` | an offline self-contained HTML explorer at the `--out` path you name outside the repository; with `--check`, nothing | nothing |
| `tools/check.py`, `tools/checks/*.py` | the repository | temporary workspaces, removed afterwards | git, for the append-only check; the same Python, for each check, the desks' hooks, `accept.py` and the pieces' scripts |
| `evals/<desk>/accept.py` and its helper modules | a finished workspace, its baseline and a key; the final response, the tool log and the stream, each optional | its result on standard output | nothing |

Plugin scripts never start another program. Tools start only git, agy and Python. [alternate-angles.md](alternate-angles.md) shows how `verify.py`, `vouch.py`, `art.py` and `lib/ledger.py` also run standalone in CI gates, blind bake-offs and scheduled checks.

## Sunday pieces

Each folder under `pieces/` holds the runnable material for one Sunday post, as [pieces/README.md](../pieces/README.md) describes. Its scripts keep the same rule as every other script here, and start no other program.

| Script | Reads | Writes | Starts |
|---|---|---|---|
| `pieces/S##/try_this.py` | its own folder; optional reader-supplied run output or environment check | nothing | nothing |
| `pieces/S##/sources.py` | the folder of saved public documents you name | nothing | nothing |
| `pieces/S##/figures.py` | its folder's figure data | nothing; the SVG goes to standard output | nothing |

A piece's README also gives commands for another project, such as fsi-eval-harness, which you type yourself. Those may need the network and a newer Python, and the README says which.

## Which python3 runs

| Started from | Hooks use | Tools use |
|---|---|---|
| a terminal | the first `python3` on your shell's PATH | the `python3` you type |
| the app, opened from the Finder | expected: the `/usr/bin/python3` that the macOS developer command-line tools provide; probe P12 records it | not applicable |
| CI | no hooks run | Python 3.9 and 3.12 |

Every hook command is `python3 -I scripts/<file>`. `-I` makes Python ignore its environment variables and the user's site packages. Each script adds its own folder to the import path, since `-I` also drops that. No hook runs through a shebang line.

Google Antigravity, Gemini, Google Docs, Google Sheets, Google Slides, and Google Drive are trademarks of Google LLC.
