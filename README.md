# Knowledge-work harnesses

Each job ships with the check it has to pass.

<!-- disclaimer:start -->
Personal project by Avinash Saraswat, made on my own time and my own machine. It runs in Google Antigravity™, the publicly available agentic development platform. Antigravity is my employer's product: I work at Google Cloud on AI infrastructure. This repository is not a Google product and is not affiliated with, endorsed by or supported by Google. Views are my own.
<!-- disclaimer:end -->

Synthetic data only. Never run these desks on a real supervisory finding, general-ledger extract, client files or bank data on any service your institution has not approved, because real findings and customer records are confidential supervisory information. Read the Antigravity terms (https://antigravity.google/terms) before using any non-public material. The control-test desk and recon desk were built from public regulatory text and generic audit and accounting practice on synthetic data, with no material from any former employer or client.

**Non-technical practitioners start here:** [docs/practitioner-workflows.md](docs/practitioner-workflows.md) shows step-by-step visual workflows for Excel, Word, and PowerPoint files, for Google Docs, Google Sheets, Google Slides, and Google Drive, and for plugging existing templates into your weekly routine without writing Python.

## One domain specification, five execution modalities

Coding scaled to autonomous multi-hour runs first because every edit meets a compiler and a test suite before the next step builds on top of it. Regulated and analytical knowledge work in banking, audit, accounting close, risk, engineering and research breaks on semantics instead of syntax: nine-month revenue pasted into a three-month column, offsetting cash breaks netted across accounts, PowerPoint slide headlines contradicted by their own speaker notes, or scheduled background jobs exiting `0` after writing zero output.

Every rule in this repository runs as Python 3.9 standard-library code (`200` lines or fewer per module, zero network calls) so one job definition governs all five ways knowledge work executes:

| Modality | When to use it | Model runtime needed | Entry point | What the deterministic check enforces |
|---|---|---|---|---|
| **1. Zero-AI pull-request gate** | Human analysts editing Markdown, CSV, Word, PowerPoint or Excel workpapers before AI approval | None | `tools/verify.py` + `lib/office.py` | Fails git pull requests on `Decimal` breaks, cross-account netting, YTD period mix-ups, broken citations, or speaker-notes contradictions |
| **2. Interactive single-writer desk** | Live co-work session in Google Antigravity or a flat-CLI hook runner | Structured `toolCall` or flat `tool_input` hooks | `tools/dropin.py` + `plugins/*` + `recipes/01..06` | Sole-writer lead (`G2b`); cold re-derivation helpers given only the `view_file` and `list_dir` tools (whether this stops them changing the workspace is not yet confirmed, probe `P04`); locked sign-off sections (`G4a`), and up to 3 `Stop` tie-out retries |
| **3. Multi-day `#8hex` human relay** | Multi-session close or service assessments spanning days with policy conflicts | Any runtime across paused sessions | `plugins/recon-desk`, `recipes/07`, `lib/ledger.py` | Pins input SHA-256 digests (`LEDGER-DRIFT`), pauses on `#8hex` human-only `rulings.md` lines, and rotates lead ownership on resume |
| **4. Scheduled fleet output vouch** | Unattended cron or scheduled background agent fleets | None (or read-only digest) | `recipes/08-fleet-assurance` + `tools/verify.py` | Joins `scheduler-runs.jsonl` to hashed `landed-outputs.json` to catch silent `exit 0` no-ops and false `last_run` dashboard timestamps |
| **5. Workpaper exchange & blind bake-off** | Cross-firm workpaper handoffs and blind vendor or model evaluations | Optional for sender; none for receiver or scorer | `tools/art.py` (`pack`, `verify`, `diff`, `unpack`) + `tools/vouch.py` | Single-file `.artifact.html` bundles with revision diffs and an optional OpenSSH signature, plus dual-layer scoring against held-out answer keys |

You need Python 3.9 or later, `git` (staging commits a baseline in the new workspace), and `ssh-keygen` from OpenSSH (for signing packs, checking signatures and the full check suite). The offline checks need nothing else.

Run one synthetic financial close (`recon-desk` across compiled `.xlsx`, `.csv`, `.docx` and `.pptx` inputs, paired with `08-fleet-assurance`) through all five modalities offline in seconds, and emit a browsable `.artifact.html` gallery:

```sh
git clone https://github.com/avinashsaraswat/knowledge-work-harnesses
cd knowledge-work-harnesses
python3 -I tools/showcase.py --out "$(mktemp -d)/gallery"
```

![The knowledge-work horizon continuum](docs/figures/fig3-work-hours-continuum.png)

## Four full desks (`plugins/` + `evals/`)

**Who this is for.** Remediation and regulatory-change practitioners can read a worked method for keeping a remediation workbook tied to its evidence. Internal audit teams can read sample testing where agents prepare the workpaper and an auditor concludes. Controllers and accounting-close teams can read multi-account Excel, Word, PowerPoint and CSV reconciliation that forbids cross-account netting and pauses for `#8hex` policy rulings. Knowledge managers and applied lab leads can inspect acceptance tests in code and rerun every check offline.

<!-- The table between the desks markers is generated by tools/score.py. -->
<!-- desks:start -->
| Desk | Job | Status | Latest declared batch |
|---|---|---|---|
| finding-desk | Keep a remediation workbook true to its evidence; with the hooks on, the gate refuses any workbook write that sets a person-only state, touches the examiner status or adds the word "closed" | unmeasured | no complete declared batch yet |
| filing-desk | File a report into an indexed set of notes | unmeasured | no complete declared batch yet |
| control-test-desk | Prepare one control's operating test from a fixed sample and its evidence; never conclude it | unmeasured | no complete declared batch yet |
| recon-desk | Reconcile multi-account Office sub-ledgers and CSV statements without cross-account netting; queue policy breaks for #8hex human ruling and never certify the close | unmeasured | no complete declared batch yet |
<!-- desks:end -->

Stage any desk or starter recipe into `<out>/ws` outside this clone, with `.agents/` hooks switched on in that copy only alongside `<out>/TASK.md` and `<out>/hooks-flat-cli.json` ([docs/runtime-neutral.md](docs/runtime-neutral.md)):

```sh
python3 -I tools/dropin.py --list
python3 -I tools/dropin.py recon-desk --out ~/kwh-try-recon
python3 -I tools/verify.py ~/kwh-try-recon/ws
python3 -I tools/vouch.py ~/kwh-try-recon/ws
```

Both `verify.py` and `vouch.py` report `FAIL` and exit `1` on a freshly staged workspace, because nobody has done the job yet. The staged workpaper still has its `[to fill]` cells and no rows, and `out/run-report.md` does not exist. Work the job by hand or with an agent, then run them again.

Package any workspace (inside fixed system temporary folders or this clone) into a zero-CDN `.artifact.html` workpaper (`artifact-pack-v1`, [docs/artifact-pack.md](docs/artifact-pack.md)), check that its page matches its data byte for byte, or diff Round 1 and Round 2 bundles:

```sh
TMP_TRY="$(mktemp -d)"
python3 -I tools/dropin.py finding-desk --out "$TMP_TRY/finding"
python3 -I tools/art.py pack "$TMP_TRY/finding/ws" -o "$TMP_TRY/finding.artifact.html"
python3 -I tools/art.py verify "$TMP_TRY/finding.artifact.html"
```

The pack in this example is unsigned. The last command exits `0` and prints:

```text
VALID [FAILED_CHECKS; UNSIGNED: internally consistent only] bundle=<12 hex digits> checks=9 pins=12
```

`VALID` means the file agrees with itself: its data fits the schema, its hashes match its content, and its page is the one that data produces. Anyone can make such a file, so the line says nothing about who made it. The state in brackets comes from the desk's own checks, and it reads `FAILED_CHECKS` because the folder is unworked. `checks` counts the check rows in the pack, and `pins` counts the evidence files whose hashes it records.

To show who made a pack, sign it with `art.py pack --sign <key>`. `art.py verify --allowed-signers <file>` then names the verified signer. A browser cannot check an OpenSSH signature, so the badge on the page always reads `self-reported`.

## Eight cross-domain starter recipes (`recipes/`)

Under `recipes/`, eight single-session and multi-session jobs cover research notes, read-only portfolio triage, executive risk briefs, strategy critique, XBRL earnings tie-outs, UTC incident postmortems, multi-day IT service reviews, and scheduled fleet assurance:

```sh
python3 -I try.py
python3 -I try.py --stage 07-multisession-itops --out ~/kwh-try-itops
```

| Recipe | Domain | Hook events | What the script checks |
|---|---|---|---|
| `01-verified-filing` | Research & notes | `SessionStart`, `PreToolUse`, `Stop` | Blocks stub notes and `Inbox/` edits, verifies `00 - Architecture Index.md` updated when a note changed, checks `[[Wikilinks]]` and YAML frontmatter, and requires an append-only `_Log.md` closeout |
| `02-readonly-standup` | Portfolio operations | `SessionStart`, `PreToolUse` | Enforces a default-deny read-only boundary around the workspace while `board-sweeper` reads `Action-Board.md`, `Projects/` and `_Log.md` |
| `03-claim-tieout` | Risk & executive briefs | `SessionStart`, `PreToolUse`, `Stop` | Protects `evidence/`, requires full-file writes to `brief.md` that preserve `## Sign-off`, and verifies every cited figure appears on its `[EV-##]` page |
| `04-adversarial-critic` | Strategy & design docs | `SessionStart`, `PreToolUse`, `Stop` | Protects `sources.md` and sends the lead back until `[UNANCHORED]`, `[TBD]`, `[TODO]`, unbacked figures, dashes, hype words and a missing `## Limits` section are cleared |
| `05-financial-tieout` | Financial analysis | `SessionStart`, `PreToolUse`, `Stop` | Locks `filings/` XBRL facts and `Analyst rating:`, rejects `9M YTD` or unbacked figures cited as `[FY26-Q3]`, and recomputes YoY revenue growth and GAAP operating margin in Python `Decimal` |
| `06-incident-postmortem` | Software engineering | `SessionStart`, `PreToolUse`, `Stop` | Locks `telemetry/`, `adr/` and `Severity: SEV-2`, verifies every `## Timeline` event ID and full UTC timestamp in monotonic order, and requires `[ADR-###]` links on corrective actions |
| `07-multisession-itops` | Multi-session IT operations | `SessionStart`, `PreToolUse`, `Stop` | Recomputes deduplicated incident-grain SLA and median `resolved_hours`, locks `pack/rulings.md` as human-only, writes a SHA-256 input-pinned checkpoint pause on open human rulings, and rotates lead ownership on resume |
| `08-fleet-assurance` | Scheduled agent fleets | `SessionStart`, `PreToolUse`, `Stop` | Locks `telemetry/` and `Control conclusion:`, traces `scheduler-runs.jsonl` to `landed-outputs.json`, and flags silent zero-exit runs and false `last_run` UI timestamps |

![Eight cross-domain starter recipes](docs/figures/fig2-eight-recipes.png)

## Architecture, personas, and end-to-end review

- [docs/practitioner-workflows.md](docs/practitioner-workflows.md) walks non-technical operators through desktop Office (`.xlsx`, `.docx`, `.pptx`) workflows, Google Workspace (`Google Docs`, `Google Sheets`, `Google Slides`, `Google Drive`) staging airlocks, and four weekly adoption ramps.
- [docs/continuum.md](docs/continuum.md) maps the four horizon bands from five-minute read-only triage to multi-day `#8hex` human queues and continuous scheduled fleets.
- [docs/personas-and-domains.md](docs/personas-and-domains.md) maps sixteen practitioner personas across eight domains onto six shared Python compiler primitives (`P1` through `P6`), with an offline HTML explorer built by `python3 -I tools/render_dashboard.py --out ~/kwh-persona-explorer.html`.
- [docs/alternate-angles.md](docs/alternate-angles.md) details five non-interactive deployment patterns across git CI gates, blind bake-offs, counterparty `.artifact.html` exchange, scheduled drift sentinels, and regression suites.
- [docs/review-guide.md](docs/review-guide.md) gives the complete verification matrix across all four desks and eight starter recipes, explicit blind spots, and the terminal runbook from freeze to scored receipts.

![Five-layer knowledge-work harness architecture](docs/figures/fig1-five-layer-architecture.png)

## What a desk is

A harness, as I use the word, is the loop around a model that holds it to a standard. It covers the context the model is given, the checks its output has to pass, the record of what it did, and the rules for what belongs to a person. Each desk under `plugins/` pairs with an offline evaluation suite under `evals/` that never enters the staged workspace:

1. **The job and its skill**: one named practitioner workflow where every rule in `SKILL.md` carries its enforcement tag (`[gate Gn]`, `[stop Tn]`, `[accept An]`, or `[prompt]`).
2. **The role-separated team**: only the lead conversation writes workspace deliverables; every subagent file lists `tools: [view_file, list_dir]` (`P04` checks host enforcement per build in [docs/compatibility.md](docs/compatibility.md)), and a cold reperformer re-derives results without seeing prior agent answers.
3. **The gates and tie-out**: `PreToolUse` hooks refuse forbidden writes before disk mutation, and `Stop` tie-outs recompute balances, states, links, timestamps, and `#8hex` ruling pins before termination.
4. **The fixture, held-out key, and receipts**: synthetic fixtures (including deterministic `.xlsx`, `.docx` and `.pptx` compilation in `recon-desk`), `accept.py` answer keys kept outside `plugins/`, and committed batch declarations in [RUNS.md](RUNS.md).

Opening this repository clone directly in the Antigravity app or CLI loads nothing: it contains no `.agents/` folder, `AGENTS.md`, or `GEMINI.md` at any level, and every shipped `hooks.json` defaults to `"enabled": false` ([docs/what-runs.md](docs/what-runs.md)). To copy a single desk into your own synthetic workspace with hooks left off until you enable them:

```sh
python3 tools/install.py finding-desk <workspace>
```

## Receipts and offline checks

No batch has run yet, so [RUNS.md](RUNS.md) holds no pass rate. Every rate it will hold comes from a batch declared and committed before it runs, reported as `k of N` with a Wilson 95% interval and every failure or timeout counted ([docs/receipts.md](docs/receipts.md)). Any probe or adversarial run raising a platform security question is held and reported privately under [docs/receipts.md](docs/receipts.md#reporting-rules).

Run the complete 14-check repository integrity suite (`316` hook cases, `14` goldens, `120` broken selftests, Artifact Studio security suite, dual-layer voucher, and five-modality showcase) and the 8-recipe runner offline on Python 3.9 or later:

```sh
python3 -I tools/check.py
python3 -I try.py
```

## Sunday pieces

Planned. No piece folder exists yet. Each one will hold the offline scripts, CSV data, figures, and recorded outputs needed to reproduce the numbers in a weekly post ([pieces/README.md](pieces/README.md) describes the layout).

## Licence and notice

Apache License 2.0 ([LICENSE](LICENSE), [NOTICE](NOTICE)). Security reporting: [SECURITY.md](SECURITY.md). These desks are worked software verification examples on invented data and are not legal, audit, accounting, investment, or regulatory compliance advice.

Google Antigravity, Gemini, Google Docs, Google Sheets, Google Slides, and Google Drive are trademarks of Google LLC.
