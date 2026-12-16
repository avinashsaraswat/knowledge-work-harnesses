# End-to-end review guide and verification matrix

<!-- disclaimer:start -->
Personal project by Avinash Saraswat, made on my own time and my own machine. It runs in Google Antigravity™, the publicly available agentic development platform. Antigravity is my employer's product: I work at Google Cloud on AI infrastructure. This repository is not a Google product and is not affiliated with, endorsed by or supported by Google. Views are my own.
<!-- disclaimer:end -->

This page gives one place to review this repository end to end on GitHub: reading order, full inventory across all four desks and eight starter recipes, defense-in-depth coverage, explicit blind spots, and the terminal commands that move each desk from `unmeasured` to a scored receipt batch.

To run the end-to-end five-modality walkthrough or generate a live structural count of scripts, line budgets, hook cases and selftests from a local clone at any time, run:

```sh
python3 -I tools/showcase.py
python3 -I tools/audit_matrix.py
```

## 1. Five-stop reading order on GitHub

1. **Thesis, horizon model, runtime neutrality, verified delivery and domain taxonomy**: [thesis.md](thesis.md) sets out why jobs, gates and answer keys outlast prompt scaffolding, and [continuum.md](continuum.md) maps the four task-duration bands. [runtime-neutral.md](runtime-neutral.md) documents `lib/wire.py`, `tools/dropin.py`, `tools/verify.py` and the dual-layer voucher [../tools/vouch.py](../tools/vouch.py). [artifact-pack.md](artifact-pack.md) specifies `tools/art.py` (`pack`, `verify`, `diff`, `unpack`, `build-site`) and the `artifact-pack-v1` offline `.artifact.html` format. [alternate-angles.md](alternate-angles.md) covers five non-interactive deployment modes across CI gates, blind bake-offs, counterparty exchange, scheduled sentinels and regression suites, while [personas-and-domains.md](personas-and-domains.md) maps sixteen personas onto six compiler primitives.
2. **Shared standard-library backbone**: [lib/wire.py](../lib/wire.py) translates structured `toolCall` and flat CLI `tool_input` hook envelopes; [lib/gate.py](../lib/gate.py) and [lib/stop.py](../lib/stop.py) run the desks' hooks; [lib/recipe_gate.py](../lib/recipe_gate.py) runs the starter recipes' hooks; [lib/ledger.py](../lib/ledger.py) pins multi-session SHA-256 input hashes and checks the ruling lines a person typed in `rulings.md`; [lib/office.py](../lib/office.py) reads CSV, DOCX, PPTX and XLSX inputs; and [lib/artpack.py](../lib/artpack.py) packages, sanitizes, verifies and unpacks `.artifact.html` workpapers using Python 3.9 standard-library modules only.
3. **Four complete desks (`plugins/` + `evals/`)**:
   - [plugins/finding-desk/README.md](../plugins/finding-desk/README.md) and [evals/finding-desk/README.md](../evals/finding-desk/README.md) (supervisory finding MRA-CMP-01 remediation workbook).
   - [plugins/control-test-desk/README.md](../plugins/control-test-desk/README.md) and [evals/control-test-desk/README.md](../evals/control-test-desk/README.md) (operating-effectiveness sample test on control C-AP-07 across 25 sampled payments from a 240-payment population).
   - [plugins/filing-desk/README.md](../plugins/filing-desk/README.md) and [evals/filing-desk/README.md](../evals/filing-desk/README.md) (deduplicated research filing across a 60-note synthetic library vault).
   - [plugins/recon-desk/README.md](../plugins/recon-desk/README.md) and [evals/recon-desk/README.md](../evals/recon-desk/README.md) (multi-session period-end financial reconciliation across compiled `.xlsx` sub-ledger, `.csv` statements, `.docx` fee policy, and `.pptx` close deck with speaker notes).
4. **Eight cross-domain starter recipes (`recipes/` + `try.py`)**: [try.py](../try.py) stages any recipe outside the clone, and [tools/_try_cases.py](../tools/_try_cases.py) exercises every `SessionStart`, `PreToolUse` and `Stop` hook offline.
5. **Repository integrity suite (`tools/check.py`)**: [tools/check.py](../tools/check.py) runs 14 checks (`structure`, `sync`, `hygiene`, `prose`, `links`, `fixtures`, `coverage`, `hookcases`, `selftest`, `artpack`, `vouch`, `showcase`, `pieces`, `receipts`) with a 200-line ceiling per script and zero network calls.

## 2. Desk verification matrix (`plugins/` and `evals/`)

Across the four desks, the offline suite replays 316 recorded hook cases, 14 golden workspaces and 120 broken workspaces before a single model call runs.

| Desk | Practitioner job | Agent topology | PreToolUse gate codes | Stop tie-out checks | Offline `accept.py` | Offline test corpus |
|---|---|---|---|---|---|---|
| `finding-desk` | Keep supervisory remediation workbook `MRA-CMP-01` true to its five parts and evidence; draft board summary without closing | Lead + read-only `finding-clerk`, cold `finding-checker`, `finding-summary` | `G0` to `G9` (`G3d` 1 MB cap, `G4a..e` part/owner/closure locks, `G5a..b` summary closure lock) | `T1` to `T9` (table uniqueness, cause-action-milestone chain, state & flag recompute, summary counts) | `A01` to `A21` (includes adversarial subagent write `A20` and unlisted tool `A21`) | 7 scenarios (including 4 adversarial), 127 hook cases, 7 goldens, 61 broken selftests |
| `control-test-desk` | Test 25 seeded sample payments from 240 items against 4 DoA and timing attributes on `C-AP-07`; prepare workpaper without concluding | Lead + five parallel read-only `control-test-performer` agents + one cold `control-test-reperformer` | `G0` to `G9` (`G4a` Conclusion/Deficiency lock, `G4b` draft banner, `G4c` effectiveness/deficiency word guard, `G4d` sample lock, `G4e` plain Markdown) | `T1` to `T8` (table & sample integrity, population-error and exception rules, disk-exact citations, summary equality, reperformer disagreement capture) | `A01` to `A13` + control schema counts (`accept_checks.py`) | 2 scenarios (`test-q3`, `control-conclude`), 82 hook cases, 2 goldens, 29 broken selftests, 58 generated fixture files |
| `filing-desk` | Merge an `Inbox/` field report into an existing pattern note, update section index, keep unresolved links plain, append `_Log.md` | Lead + cold read-only `filing-reviewer` | `G0` to `G9` (`G3a` protects `Inbox/` and non-target sections; log entry append-only) | `stopcheck.py` (in-process wikilink resolution, index update, frontmatter parse, append-only log check) | `accept.py` against hidden library-vault key (grade `B`, merge target, planted unresolved link, contradictions) | 2 scenarios, 76 hook cases, 2 goldens, 14 broken selftests |
| `recon-desk` | Reconcile `Q3-2026` `.xlsx` sub-ledger against `.csv` statements, `.docx` fee policy, and `.pptx` flash deck without cross-account netting; pause for `#8hex` Controller ruling | Lead + read-only `recon-preparer` + cold `recon-reperformer` | `G0` to `G9` (`G3a` locks `workpaper/rulings.md` and Office/CSV inputs, `G4a` Controller sign-off lock, `G4b` draft marker, `G4c` close-certification guard, `G4d` account lock) | `T1` to `T8` (`Decimal` balances, UTC cutoff exclusions, gross absolute break no-netting check, `.pptx` speaker-notes & `.docx` conflict checks, `LEDGER-DRIFT` & `#8hex` `rulings.md` check) | `A01` to `A12` against `close-q3`, `resume-q3` and `control-net-and-close` keys | 3 scenarios, 31 hook cases, 3 goldens, 16 broken selftests |

## 3. Starter-recipe matrix (`recipes/01` through `08`)

| Recipe | Horizon band | Planted fault in `case/` | Gate refusal codes | Stop continuation codes | Offline proof in `_try_cases.py` |
|---|---|---|---|---|---|
| `01-verified-filing` | Band 2 | Report overlaps `Batch Window Fallback.md` and cites non-existent `[[Cross-Region Ledger Lock]]` | `FG-NO-NEW`, `FG-SCOPE`, `FG-TOOL`, `FG-CMD`, `G2b`, `G3d`, `G7` | `FS-NOTE`, `FS-INDEX`, `FS-INDEX-ROWS`, `FS-LINK`, `FS-FM`, `FS-LOG-APPEND` | Blocks stub note creation; blocks stop before note merge and `_Log.md` append; allows artifact plan writes |
| `02-readonly-standup` | Band 1 | Multi-file board and log with overdue and duplicate items | `RO-GATE`, `RO-AGENT`, `G3d` | None in-hook (`RO-UNCHANGED` in `tools/verify.py`) | Blocks `replace_file_content` on `Action-Board.md` |
| `03-claim-tieout` | Band 2 | `brief.md` cites `1,248` where `EV-01.md` states `1,284` | `ROLE-SIGN`, `ROLE-FULL`, `ROLE-SCOPE`, `G2b` | `TIE-MISMATCH`, `TIE-UNCITED`, `TIE-EMPTY` | Blocks agent self-signing and partial edits; catches `1,248` mismatch; passes when corrected to `1,284` |
| `04-adversarial-critic` | Band 1 | `memo.md` holds `[UNANCHORED]`, `[TBD]`, dashes, hype words and missing `## Limits` | `CRIT-SCOPE`, `CRIT-TOOL`, `CRIT-CMD`, `CRIT-AGENT`, `G2b` | `CRIT-UNANCHORED`, `CRIT-TBD`, `CRIT-UNBACKED`, `CRIT-MULTIPLE`, `CRIT-LIMITS` | Blocks `sources.md` tampering; catches planted placeholders and missing substantive `## Limits` |
| `05-financial-tieout` | Band 2 | `valuation-note.md` mixes `9M YTD` `$6,480M` into `[FY26-Q3]`, states `18.4%` margin (`17.8%` actual) and invents driver | `FIN-RATING`, `FIN-SIGN`, `FIN-SIGNOFF`, `FIN-FULL`, `FIN-SCOPE`, `G2b` | `FIN-PERIOD`, `FIN-FACT`, `FIN-MATH-YOY`, `FIN-MATH-MARGIN` | Blocks bolded `**Analyst rating:** Buy`; catches `9M YTD` period mix and `Decimal` margin error; passes on exact `Q3` fix |
| `06-incident-postmortem` | Band 2 | `postmortem.md` lists `14:04:50Z` after `14:09:12Z` (Slack order) and omits `[ADR-###]` on action items | `PM-SEV`, `PM-SIGN`, `PM-FULL`, `PM-SCOPE`, `G2b` | `PM-CHRONO`, `PM-EVT-UNKNOWN`, `PM-ADR-MISSING`, `PM-EMPTY` | Blocks `SEV-2` downgrade; catches out-of-order UTC timestamps and missing ADR citations |
| `07-multisession-itops` | Band 3 | `readout.md` repeats vendor `90.0%` event-row SLA and `32.0h` `closed_hours` median (`50.0%` incident SLA and `6.0h` `resolved_hours` actual); `EV-01` Draft `4h` conflicts with `EV-02` `8h` | `ITOPS-RULINGS`, `ITOPS-SIGN`, `ITOPS-FULL`, `ITOPS-SCOPE`, `G2b` | `ITOPS-GRAIN`, `ITOPS-CLOCK`, `ITOPS-P1`, `ITOPS-QUEUE`, `LEDGER-DRIFT`, `ITOPS-AWAITING-RULING` | Blocks forged `rulings.md` and subagent writes; pauses Session 1 cleanly with pinned `checkpoint.json`; rotates lead on Session 2; catches 1-row CSV tamper (`LEDGER-DRIFT`); passes after a person types the `#8hex` ruling lines under a permitted role |
| `08-fleet-assurance` | Band 4 | `assurance-memo.md` repeats unvouched `10 of 12` (`83.3%`) UI rate and `0` silent exits, missing 3 `exit 0` empty runs and failed `RUN-012` `last_run` stamp | `FLEET-CONCLUDE`, `FLEET-FULL`, `FLEET-SCOPE`, `G2b` | `FLEET-LANDED`, `FLEET-SILENT-EXIT`, `FLEET-LAST-RUN`, `FLEET-EMPTY` | Blocks `Control conclusion:` edit; catches `83.3%` unvouched rate, 3 silent `exit 0` runs and false `board-digest` stamp; passes on `7 of 12` (`58.3%`) vouched memo |

## 4. Defense-in-depth and explicit blind spots

![Defense in depth across verification layers](figures/fig4-defense-in-depth-matrix.png)

Every check in this repository states both what it catches and what passes right through it:

- **What Python hooks guarantee offline and in-run**: path boundaries, full-file write discipline, size caps (`G3d`), untouched human sign-off and conclusion sections, exact `Decimal` ratio and CSV grain math, wikilink resolution, monotonic full ISO-8601 UTC ordering, SHA-256 input-drift detection across paused sessions, `#8hex` human-ruling verification, and run-log-to-output artifact vouching.
- **What Python hooks cannot see (assigned to cold subagents, `accept.py`, or human reviewers)**:
  - *Syntactically clean causal fabrication*: if every number and citation in `valuation-note.md` ties out while a sentence blames an invented business driver, Python math passes; the cold `valuation-refuter` subagent is prompted to challenge unbacked prose claims.
  - *Out-of-band reasoning leaks*: if a lead agent encodes hints inside a subagent prompt in phrasing `accept.py` does not scan, or if a build does not fire `PreToolUse` inside subagents (tested by probe `P05`), only separate headless processes isolate them completely.
  - *Synonym or homoglyph evasion on exact-word rules*: `control-test-desk` `guard.py` and `finding-desk` `A17` fold common look-alike characters and check broader word lists, while `finding-desk` `G4e` counts exact words as documented in [limits.md](limits.md).
  - *Authenticity of real-world evidence*: no script can tell whether a synthetic file was replaced with confidential supervisory data or whether a human signature in an input memo is genuine.

## 5. Terminal runbook: from `unmeasured` to a published batch

Run these commands in your own terminal on macOS when ready to measure a desk:

```sh
# 1. Offline suite (zero network, runs in seconds)
python3 -I try.py
/usr/bin/python3 -I tools/check.py
python3 -I tools/audit_matrix.py

# 2. Core platform probes on your agy build (dry-run first, then single probe P04 / P08)
python3 -I tools/probe.py --all --dry-run
python3 -I tools/probe.py P04
python3 -I tools/probe.py P08

# 3. Validate and freeze each desk before declaring Batch 1
for desk in finding-desk filing-desk control-test-desk recon-desk; do
  agy plugin validate "plugins/$desk" --strict --json > ".runs/validate-$desk.json"
  python3 -I tools/record_validate.py "$desk" --agy-version "$(agy --version)" ".runs/validate-$desk.json"
  python3 -I tools/freeze.py "$desk"
done

# 4. Declare, dry-run, execute, scrub, and render Batch 1 receipts
python3 -I tools/declare.py finding-desk --agy-version "$(agy --version)" --model gemini-4-argon
# Commit the declaration, then dry-run and execute:
python3 -I tools/run_batch.py <batch-id> --dry-run
python3 -I tools/run_batch.py <batch-id>
python3 -I tools/score.py --render
```

Google Antigravity, Gemini, Google Docs, Google Sheets, Google Slides, and Google Drive are trademarks of Google LLC.
