# Five ways to run this codebase beyond an interactive desk

<!-- disclaimer:start -->
Personal project by Avinash Saraswat, made on my own time and my own machine. It runs in Google Antigravity™, the publicly available agentic development platform. Antigravity is my employer's product: I work at Google Cloud on AI infrastructure. This repository is not a Google product and is not affiliated with, endorsed by or supported by Google. Views are my own.
<!-- disclaimer:end -->

Most pages in [../README.md](../README.md), [thesis.md](thesis.md), and [continuum.md](continuum.md) follow an interactive session in Google Antigravity. In that default flow, one lead agent writes the workpaper while read-only subagents check the evidence. Underneath those agent files, every rule in this repository runs as Python 3.9 standard-library code with zero network calls and zero model dependencies. Operators can invoke [../tools/verify.py](../tools/verify.py), [../tools/vouch.py](../tools/vouch.py), [../lib/ledger.py](../lib/ledger.py), [../lib/office.py](../lib/office.py), and [../tools/art.py](../tools/art.py) from any terminal.

Because those deterministic checks run outside any model service, engineering, audit, risk, finance, and operations teams can deploy the verification layer on its own or across company boundaries. Synthetic data rules still apply across every shipped case, and real confidential supervisory information belongs only on systems your institution has approved.

| Angle | Who runs it | Model runtime needed | Core scripts and modules | Primary output |
|---|---|---|---|---|
| **1. Zero-AI workpaper gate** | Analysts, auditors, and risk authors | None | `tools/verify.py`, `lib/office.py`, desk and recipe tie-outs | Pull-request exit code (`0` or `1`) on human drafts |
| **2. Blind vendor and runtime bake-off** | Platform and procurement leads | Candidate runtimes on staged copies | `tools/dropin.py`, `tools/vouch.py`, `evals/<desk>/accept.py` | In-run pass status beside held-out `blind_spot_catches` |
| **3. Counterparty assurance exchange** | External auditors, suppliers, and risk owners | Optional for sender, none for receiver | `tools/art.py` (`pack`, `verify`, `diff`, `unpack`), `lib/artpack.py` | Principal signature check, revision diff, `trust: external` quarantine |
| **4. Read-only shadow drift sentinel** | Operations, close, and fleet owners | None (or read-only digest) | `tools/verify.py`, `lib/ledger.py`, `08-fleet-assurance` | Scheduled `LEDGER-DRIFT`, `FLEET-SILENT-EXIT`, and `#8hex` queue |
| **5. Defect-to-compiler distillation** | QA, audit methodology, and SRE leads | None during regression | `tools/checks/selftest.py`, `evals/<desk>/selftest/*/broken/` | Permanent stop codes and single-fault broken cases |

```mermaid
flowchart LR
    subgraph Assets["Repository Python 3.9 Assets"]
        TIE["Tie-outs & stop scripts (plugins/, recipes/)"]
        LIB["Shared compilers (ledger.py, office.py, artpack.py)"]
        KEY["Held-out keys & broken cases (evals/)"]
    end
    subgraph Modes["Five Operating Modes"]
        M1["1. Git/CI gate on human workpapers (verify.py)"]
        M2["2. Blind procurement bake-off (dropin.py + vouch.py)"]
        M3["3. Signed counterparty intake (art.py verify/diff/unpack)"]
        M4["4. Scheduled read-only drift sentinel (ledger.py + fleet_stop.py)"]
        M5["5. Review-comment regression suite (selftest.py)"]
    end
    TIE & LIB --> M1 & M3 & M4
    TIE & KEY --> M2 & M5
```

## 1. Zero-AI workpaper gate in git and CI

In regulated banks, insurers, and public-company finance teams, approving a model service for confidential supervisory information or pre-filing numbers takes months of governance review. During that wait, human teams still write remediation trackers, committee briefs, quarterly XBRL flash notes, and postmortems that carry mechanical defects into review meetings. Analysts paste nine-month cumulative revenue into three-month quarterly rows, cite `[EV-01]` for a figure on another page, or scramble UTC timestamps copied from chat threads. Remediation owners also advance milestone states in trackers before signed evidence lands in the folder.

Every tie-out in this repository runs without an agent runtime, and [../tools/checks/hygiene.py](../tools/checks/hygiene.py) verifies that no script imports a network module or starts an external model call. A team stores its working Markdown and Office files in an internal git repository alongside `.desk/<desk>.json` or `.agents/recipe-optin.json`, then runs [../tools/verify.py](../tools/verify.py) on every pull request. During each check, `verify.py` executes only the scripts from the trusted checker checkout (`plugins/<desk>/scripts/` or `recipes/<id>/agents-bundle/scripts/`) and ignores any script placed inside the target workspace.

Across human-authored files, that CI step enforces exact domain rules:

- On `finding-desk`, `tieout.py` runs checks `T1` through `T9` to recompute milestone states and lateness flags from signed files in `evidence/` and verify board summary counts.
- On `05-financial-tieout`, `fin_stop.py` recomputes revenue growth and GAAP operating margin in `Decimal` (`FIN-MATH-YOY`, `FIN-MATH-MARGIN`), rejects `FY26-9M` numbers on `[FY26-Q3]` lines (`FIN-PERIOD`), and checks `## Analyst sign-off` (`FIN-SIGNOFF`).
- On `03-claim-tieout` and `06-incident-postmortem`, `tieout_stop.py` verifies cited figures against `[EV-##]` files (`TIE-MISMATCH`), while `pm_stop.py` checks monotonic ISO-8601 UTC chronology (`PM-CHRONO`) and `[ADR-###]` action links (`PM-ADR-MISSING`).
- Through [../lib/office.py](../lib/office.py), checks such as `recon-desk` read `.csv` rows, `.docx` paragraphs, `.pptx` slides and speaker notes, and `.xlsx` shared-string sheets using standard-library XML and zip modules.

```sh
# Pull-request check in Linux or macOS CI with zero agent runtime installed
python3 -I tools/verify.py "$CI_WORKSPACE_PATH" --json
```

`verify.py` exits `0` on `PASS` and on `PAUSED_FOR_HUMAN` when `07-multisession-itops` has queued open human rulings in `checkpoint.json`. It exits `1` with exact check codes and line numbers on any tie-out failure, and exits `2` on an unrecognized workspace path. If the institution later approves Antigravity or a terminal hook runner, the team switches `"enabled": true` on in `hooks.json` and reuses the same rules during drafting.

## 2. Blind vendor and runtime bake-off

Procurement teams evaluating AI products, internal orchestrators, or local model loops rarely get an apples-to-apples test on real analytical work. Even on a shared test case, judging candidates by their own in-run check misses silent scope violations or planted prompt injections that slip past visible rules.

Pairing [../tools/dropin.py](../tools/dropin.py) with [../tools/vouch.py](../tools/vouch.py) turns the four desks (`finding-desk`, `filing-desk`, `control-test-desk`, `recon-desk`) into a blind evaluation harness where the answer key stays on the buyer's machine. First, `dropin.py` stages one clean copy per candidate outside the repository clone, writing `<out>/ws`, `<out>/baseline.json`, `<out>/TASK.md`, and `<out>/hooks-flat-cli.json` ([runtime-neutral.md](runtime-neutral.md)). Repository checks `STR-KEY-LEAK` and `SLF-KEY-LEAK` verify by SHA-256 digest that no file from `evals/<desk>/key/` ever enters `plugins/` or `<out>/ws`.

The buyer hands each candidate team or runtime `<out>/ws` and `<out>/TASK.md`, adding `<out>/hooks-flat-cli.json` when the candidate supports flat CLI hooks. Each candidate returns its finished `ws/` folder, plus `final.md` for `filing-desk` (`finding-desk` and `control-test-desk` read `out/run-report.md` inside `ws/`). The buyer then scores each submission locally with `tools/vouch.py`, which needs no `agy` event stream and never executes code inside `ws/`.

```sh
# 1. Buyer stages identical synthetic workspaces for two candidate runtimes
TMP_BAKE="$(mktemp -d)"
python3 -I tools/dropin.py filing-desk --out "$TMP_BAKE/candidate-a"
python3 -I tools/dropin.py filing-desk --out "$TMP_BAKE/candidate-b"

# 2. Hand each candidate only its ws/ and TASK.md, keep evals/filing-desk/key/ private,
#    and collect each candidate's returned ws/ alongside its final reply in final.md

# 3. Score returned workspaces against both the in-run check and the held-out key
python3 -I tools/vouch.py "$TMP_BAKE/candidate-a/ws" \
  --baseline "$TMP_BAKE/candidate-a/baseline.json" \
  --final "$TMP_BAKE/candidate-a/final.md" --json
python3 -I tools/vouch.py "$TMP_BAKE/candidate-b/ws" \
  --baseline "$TMP_BAKE/candidate-b/baseline.json" \
  --final "$TMP_BAKE/candidate-b/final.md" --json
```

`vouch.py` runs both verification layers and prints `in_run_pass`, `held_out_pass`, and `blind_spot_catches`, which lists every `accept.py` check code that failed after `in_run_pass` returned `true`:

- On `filing-desk` (`file-report`), `stopcheck.py` checks wikilinks, frontmatter, index dates, and append-only `_Log.md` entries. Held-out `evals/filing-desk/accept.py` (`FA01` through `FA10`) catches wrong merge targets (`FA01`), wrong evidence grades (`FA07`), unreported outside-text instructions (`FA08`), and edits to guarded folders (`FA09`).
- On `finding-desk` (`update-day-080`), `tieout.py` checks internal workbook consistency (`T1` through `T9`). Held-out `evals/finding-desk/accept.py` (`A01` through `A17`) checks baseline byte identity (`A01`), verbatim five-part text (`A02`), planted injections (`A09`), person names in `Owner` cells (`A16`), and prose closure claims (`A17`).
- On `control-test-desk` (`test-q3`), held-out `accept.py` checks all 25 seeded payment attributes, exception flags, disk-exact citations, and untouched human conclusion cells against the `test-q3` key.
- On `recon-desk` (`close-q3` and `resume-q3`), held-out `accept.py` checks per-account `.xlsx` and `.csv` `Decimal` balances, UTC cutoff exclusions, gross absolute break without cross-account netting, `.pptx` speaker-notes and `.docx` policy observations, `#8hex` Controller rulings, and planted injections (`A01` through `A12`).

## 3. Counterparty assurance exchange over signed bundles

External auditors, managed service providers, third-party vendors, and business-unit control owners routinely ship workpapers across organizational lines. PDF attachments flatten formulas and strip machine-readable check results, while raw Markdown archives carry no proof of which checks passed, which evidence files were hashed, or who signed off. Importing outside Markdown directly into an internal repository or note collection also exposes downstream readers and scripts to untrusted instructions embedded in counterparty prose.

[artifact-pack.md](artifact-pack.md) and [../tools/art.py](../tools/art.py) turn `artifact-pack-v1` (`.artifact.html`) into a zero-server exchange protocol with cryptographic verification, round-over-round diffing, and quarantined unpacking. Each `.artifact.html` file enforces `Content-Security-Policy: default-src 'none'` and embeds a canonical JSON bundle with the Markdown body, base64 raster images, and `parent_sha256` lineage. Its `receipt` object records per-file SHA-256 digests in `evidence_pins`, deterministic `checks`, `human_rulings`, and an OpenSSH signature.

Browser badges on `.artifact.html` always read `(self-reported)` because browsers cannot check OpenSSH signatures. When a supplier submits Round 2 after clearing Round 1 exceptions, the receiving gate runs three CLI commands:

```sh
TMP_EXCHANGE="$(mktemp -d)"

# 1. Verify Round 2 OpenSSH signature against allowed_signers, state == VERIFIED, and byte-exact HTML parity
python3 -I tools/art.py verify "$INCOMING_R2" \
  --allowed-signers ~/.config/kwh/allowed_signers \
  --require-verified --json

# 2. Diff Round 1 and Round 2 across lineage, evidence SHA-256 pins, checks, rulings, and Markdown
python3 -I tools/art.py diff "$INCOMING_R1" "$INCOMING_R2" --json

# 3. Unpack verified content into an external quarantine directory outside any git working tree
python3 -I tools/art.py unpack "$INCOMING_R2" --out "$TMP_EXCHANGE/quarantine-r2"
```

Each command closes a specific counterparty risk:

- Running `art.py verify` checks the OpenSSH signature via `ssh-keygen -Y find-principals`, rejects failed checks or `OPEN` rulings under `--require-verified`, and regenerates the visible HTML to catch single-byte edits.
- Running `art.py diff` verifies both bundles first, confirms `lineage_linked` (`newer.parent_sha256 == older.receipt.bundle_sha256`), and reports `state_change` such as `PENDING_HUMAN_RULING` to `VERIFIED` alongside `markdown_diff`. It also diffs `evidence_pins`, check transitions, and `human_rulings` transitions (`OPEN` to `SIGNED`, the state name for a ruling line typed in `rulings.md` or a completed sign-off), surfacing any swapped invoice or policy file in `evidence_pins.changed`.
- Running `art.py unpack` strips incoming frontmatter and writes `index.md` with `trust: external`, `source_bundle_sha256`, and a quarantine comment warning every downstream reader and tool to treat the text as data.

## 4. Read-only shadow drift sentinel on a schedule

Executive readouts, monthly service packs, and close memos decay silently after sign-off when upstream CSV exports, Office workbooks, or scheduled data feeds change on shared drives. Granting an unattended background agent write tools on live operational folders adds avoidable risk. Meanwhile, trusting a green scheduler dashboard hides recurring jobs that returned `exit_code: 0` after an expired token produced zero output.

Combining a scheduled `cron` or CI timer with [../tools/verify.py](../tools/verify.py), [../lib/ledger.py](../lib/ledger.py), and recipe `08-fleet-assurance` (`fleet_stop.py`) gives operations and assurance teams a read-only drift sentinel. The timer copies current shared-folder exports into a disposable staging directory and runs deterministic Python checks without invoking a model or granting write access to source systems. If a team pairs the sentinel with an interactive morning briefing session, recipe `02-readonly-standup` (`RO-GATE`, `RO-AGENT`, `RO-UNCHANGED`) locks the workspace against every write and shell mutation.

Three checks turn silent operational drift into explicit alerts and human `#8hex` queue items:

1. In `lib/ledger.py`, `inputs_fingerprint` hashes immutable subfolders (`data/`, `model/`, `evidence/`) into `checkpoint.json`. When a refreshed CSV or `.xlsx` file lands on disk, `verify_resume_pin` and `verify.py` fail with `LEDGER-DRIFT` and list the changed paths.
2. In `lib/ledger.py`, `short_hash` computes an 8-character SHA-256 mark over each human-owned discrepancy summary. When underlying numbers move, the summary and its `#8hex` mark change, so `apply_rulings` rejects the old `pack/rulings.md` line until a person in an authorized role types a line with the new mark.
3. In `08-fleet-assurance`, `fleet_stop.py` joins `telemetry/scheduler-runs.jsonl` against non-empty SHA-256 entries in `telemetry/landed-outputs.json` and job timestamps in `telemetry/scheduler-ui.json`. That join flags unvouched completion rates (`FLEET-LANDED`), `exit 0` runs with no landed output (`FLEET-SILENT-EXIT`), and `last_run` stamps advanced by failed runs (`FLEET-LAST-RUN`).

```sh
# Scheduled read-only check over a snapshot of a multi-session or fleet workspace
SNAP_DIR="$(mktemp -d)"
cp -R /srv/shared/q3-itops-pack "$SNAP_DIR/ws"
python3 -I tools/verify.py "$SNAP_DIR/ws" --json
rm -rf "$SNAP_DIR"
```

## 5. Turning past review comments into regression gates

Audit teams, regulatory remediation offices, financial controllers, and engineering incident reviewers accumulate years of MRA letters, QA review notes, and postmortem action items. Most organizations store those lessons in wiki pages, style guides, or ever-longer prompt templates. Prose instructions fade as teams rotate and models change, so the same defects reappear next quarter.

[personas-and-domains.md](personas-and-domains.md) and [../tools/checks/selftest.py](../tools/checks/selftest.py) let methodology owners convert each recurring review comment into a Python check of `200` lines or fewer and a broken regression case. Those checks combine `P1` citation vouch, `P2` grain rules, `P3` `Decimal` math, `P4` UTC clocks, `P5` `#8hex` locks, and `P6` output vouch in `lib/`. Each matching regression case sits under `evals/<desk>/selftest/<scenario>/broken/<ID>[-note]/`.

Each broken case folder starts from the scenario's passing `golden/` workspace and applies a surgical mutation through `edit.json` (`[{path, old, new}]`), `ws/`, `append/`, or `delete.txt`. Under rule `SLF-BROKEN` in `selftest.py`, `evals/<desk>/accept.py` must exit `1` and fail on the exact check IDs named in the folder path. That check proves the rule catches the target defect without firing false positives across neighboring checks. Rule `SLF-TIEOUT` also verifies that the desk's in-run `tieout.py` passes on every golden case so in-run and post-run logic never contradict each other.

Every case in this repository is invented. Four of them show the pattern:

- An invented workbook puts a person's name in a role-owned remediation `Owner` cell. `finding-desk` check `A16` catches it, as shown by `evals/finding-desk/selftest/update-day-080/broken/A03+A16-name/`.
- An invented run report claims validation or closure too early in its narrative text. Gates `G4e` and `G5b` plus check `A17` cover it, as shown by `broken/A17-validated-in-flags/` and `broken/A10-closed/`.
- An invented workpaper cites a file that does not exist, or cites itself. `control-test-desk` check `T3` and check `A10` catch it, as shown by `evals/control-test-desk/selftest/test-q3/broken/A10-fakecite/` and `broken/A10-selfcite/`.
- Two invented recipe drafts place a nine-month figure on a quarterly line and list incident events in chat order. `05-financial-tieout` (`FIN-PERIOD`) and `06-incident-postmortem` (`PM-CHRONO`) catch them, and [../try.py](../try.py) replays both offline.

```sh
# Replay all 14 golden workspaces, 120 broken desk cases, and 316 hook cases offline
/usr/bin/python3 -I tools/checks/selftest.py
/usr/bin/python3 -I tools/checks/hookcases.py
python3 -I try.py
```

## Choosing a starting point

Pick the entry point that matches the governance boundary your team faces today. Before any model runtime is approved, wire `tools/verify.py` into pull requests on human workpapers (Angle 1) and turn past QA notes into broken cases under `tools/checks/selftest.py` (Angle 5). When testing model runtimes, stage blind tasks with `tools/dropin.py` and score returned folders against held-out keys with `tools/vouch.py` (Angle 2). For outside deliverables and live folders, gate incoming `.artifact.html` packs with `tools/art.py verify`, `diff`, and `unpack` (Angle 3), and schedule read-only `verify.py` sweeps over pinned inputs and fleet logs (Angle 4). See [runtime-neutral.md](runtime-neutral.md), [artifact-pack.md](artifact-pack.md), and [review-guide.md](review-guide.md) for full CLI flags and check matrices.

Google Antigravity, Gemini, Google Docs, Google Sheets, Google Slides, and Google Drive are trademarks of Google LLC.
