# The work-hours continuum and higher-order architecture

<!-- disclaimer:start -->
Personal project by Avinash Saraswat, made on my own time and my own machine. It runs in Google Antigravity™, the publicly available agentic development platform. Antigravity is my employer's product: I work at Google Cloud on AI infrastructure. This repository is not a Google product and is not affiliated with, endorsed by or supported by Google. Views are my own.
<!-- disclaimer:end -->

Coding scaled to multi-hour autonomous runs ahead of other knowledge work because code ships with a compiler and a test suite. Every edit gets a fast, mechanical verdict before the next step builds on top of it. Regulated and analytical knowledge work in Google Antigravity faces a different landscape: as an agent run stretches from a five-minute triage to a multi-hour workpaper, a multi-day service review or a recurring schedule, the dominant failure mode shifts from syntax to semantics.

![The knowledge-work horizon continuum](figures/fig3-work-hours-continuum.png)

## 1. Syntactic durability beside semantic verification

Durable execution keeps a long-running process alive across retries, timeouts and restarts. Keeping a process alive solves crash recovery and leaves semantic drift untouched. An agent loop that retries cleanly after a network drop can still mix nine-month year-to-date revenue into a three-month quarterly table, double count ticket state transitions as separate incidents, overwrite a human conclusion cell, or exit with code `0` after an expired token produced zero output.

This repository separates those two concerns across every desk and starter recipe:

| Concern | Question answered | Mechanism | Failure when absent |
|---|---|---|---|
| **Syntactic durability** | Did the loop finish its steps and persist state on disk? | Staged workspace git baselines, `.desk/state/` and `.agents/state/checkpoint.json` | Lost progress when a session closes or times out |
| **Role isolation** | Could a reader or checker alter the deliverable it checks? | Read-only subagent `tools: [view_file, list_dir]` plus lead-only write gate (`G2b`) | Silent edits with no accountable single writer |
| **In-run semantic tie-out** | Do the numbers, dates, links and state transitions match primary inputs? | Deterministic Python `PreToolUse` gates and `Stop` tie-outs (`Decimal`, CSV grain, ISO-8601 UTC) | Compounding calculation, period and citation drift |
| **Cross-session integrity** | Did raw inputs move while the job waited on a human decision? | SHA-256 `inputs_files` pin in `lib/ledger.py` checked on resume (`LEDGER-DRIFT`) | Stale analysis signed off against mutated underlying data |
| **Human decision boundary** | Did a person make the judgement call the institution assigns to a person? | Locked sign-off blocks and human-only `pack/rulings.md` with `#8hex` content marks | Premature closure, unapproved ratings or silent policy waivers |
| **Post-run independent score** | Did the finished workspace satisfy an answer key the agent never saw? | Offline `evals/<desk>/accept.py` run outside the agent after termination | Unobserved prompt-level shortcuts or unattempted writes |

```mermaid
flowchart LR
    subgraph Inputs["1. Immutable Workspace Inputs"]
        RAW["Evidence, CSV, XBRL, JSONL, Office files"]
        DEF["Rules & definitions.json"]
    end
    subgraph Team["2. Role-Separated Agent Team"]
        SCAN["Read-only Scanner (Gemini 3.8 Flash)"]
        LEAD["Single-Writer Lead (Gemini 4 Argon)"]
        COLD["Cold Reperformer / Refuter (Gemini 4 Argon)"]
    end
    subgraph Gates["3. Deterministic Python Harness"]
        PRE["PreToolUse Gate (scope, full-file, sign-off lock)"]
        STOP["Stop Tie-Out (recompute math, grain, UTC, links)"]
        PIN["Checkpoint & SHA-256 Pin (lib/ledger.py)"]
    end
    subgraph Human["4. Human Governance"]
        RUL["Typed rulings.md lines (#8hex) & Final Conclusion"]
        ACC["Offline accept.py (hidden answer key)"]
    end
    RAW --> SCAN --> LEAD
    DEF --> LEAD
    LEAD --> PRE --> STOP
    RAW --> COLD --> LEAD
    STOP -->|"agent error (max 3)"| LEAD
    STOP -->|"human conflict"| PIN --> RUL -->|"Session 2 resume"| PIN
    STOP -->|"clean workspace"| ACC
```

## 2. Four horizon bands of knowledge work

Different task horizons break in different places and therefore need different verification blocks. Adding a multi-session ledger to a ten-minute morning standup is unnecessary weight, whereas running a multi-day IT operations assessment without input-hash pinning invites silent drift.

| Horizon band | Typical human effort | State lifetime | Mapped desks and recipes | Primary failure mode | Required verification block |
|---|---|---|---|---|---|
| **Band 1: Single-turn assist** | 5 to 30 minutes | Ephemeral chat reply or single pass | `02-readonly-standup`, `04-adversarial-critic` | Scope creep into live project boards; unbacked figures or `[TBD]` placeholders left in prose | Default-deny `PreToolUse` write block (`RO-GATE`) or source-figure check (`CRIT-UNBACKED`) |
| **Band 2: Single-session bounded desk** | 1 to 5 hours | One workspace session with up to 3 Stop retries | `finding-desk`, `filing-desk`, `control-test-desk`, `01`, `03`, `05`, `06` | Period mix-ups (`9M` in `Q3`), unordered UTC timelines, broken wikilinks, or agent self-signing human conclusions | Cold re-derivation subagent, full-file `write_file` gate without `Append`, and deterministic `Stop` recomputation |
| **Band 3: Multi-session checkpointed desk** | 8 to 40 hours across days | Multiple sessions bridged by `checkpoint.json` and `paused` | `recon-desk`, `07-multisession-itops`, `lib/ledger.py`, `lib/office.py` | Cross-account netting, event-row double counting, Office/CSV edits while paused, or agent clearing policy conflicts | Agent-error separation from human rulings, SHA-256 input pinning (`LEDGER-DRIFT`), lead rotation on resume, and typed human lines in `rulings.md` |
| **Band 4: Continuous scheduled fleet** | Weeks to months | Recurring unattended runs writing logs and artifacts | `08-fleet-assurance` | Green status boards hiding `exit 0` runs that wrote zero landed output, or failed dispatches advancing `last_run` timestamps | Trace-and-vouch join from `scheduler-runs.jsonl` to hashed `landed-outputs.json` and `scheduler-ui.json` |

## 3. Multi-session state and the human-rulings calculus (`lib/ledger.py`)

When an engagement spans several days, two distinct classes of discrepancy appear in the working pack:

1. **Agent-owned draft errors (`owner == "agent"`)**: calculation slips, deduplication grain mistakes (counting 10 ticket transition rows instead of 6 unique `incident_id` records), or clock selection errors (using administrative `closed_hours` in place of restoration `resolved_hours`). A human reviewer should never be asked to waive a calculation bug, so `lib/ledger.py` refuses any `rulings.md` entry targeting an `owner == "agent"` finding.
2. **Human-owned judgement calls (`owner == "human"`)**: genuine conflicts across source documents, such as a draft internal policy specifying a 4.0-hour P1 target while a vendor's monthly report measures attainment against a legacy 8.0-hour schedule. An agent has no authority to pick which contract governs, so `itops_gate.py` blocks every agent write to `pack/rulings.md` (`ITOPS-RULINGS`).

![Multi-session checkpoint handoff and fleet trace-and-vouch](figures/fig5-multisession-state-machine.png)

Each human-owned exception receives an 8-character SHA-256 mark (`#8hex`) computed over its exact discrepancy summary. If underlying numbers change in a later run, the summary text changes, its `#8hex` mark changes, and any prior ruling automatically fails as stale rather than silently carrying across a new discrepancy. A ruling is a line of text a person types in `rulings.md`. The script checks its format, mark, role name and date, and it cannot tell who typed it.

```mermaid
stateDiagram-v2
    [*] --> Session1_Drafting: SessionStart records lead-1
    Session1_Drafting --> Session1_Drafting: Stop refuses agent grain/clock bugs (max 3)
    Session1_Drafting --> Paused_For_Human: Zero agent bugs; open human rulings pinned in checkpoint.json
    Paused_For_Human --> Human_Review: Person inspects readout.md and types #8hex lines in rulings.md
    Human_Review --> Session2_Resumed: SessionStart sees paused, rotates lead to lead-2, clears stop-count
    Session2_Resumed --> Refused_Drift: Stop detects SHA-256 mismatch on pinned inputs (LEDGER-DRIFT)
    Session2_Resumed --> Refused_No_Ruling: Stop sees a missing or invalid ruling line (ITOPS-AWAITING-RULING)
    Session2_Resumed --> Completed: Pins match and all human rulings verified cleared
    Completed --> [*]
```

## 4. Continuous fleet assurance (`08-fleet-assurance`)

Scheduled background agents introduce an assurance trap familiar to audit teams that test system-generated reports: **process completion is treated as output completion**. A recurring job can return `exit_code: 0` when an OAuth connector token expires and skips fetching, when a model turn returns zero bytes, or when a rate-limit fallback exits cleanly before writing its target file. Meanwhile, a scheduler dashboard can advance a job's `last_run` timestamp on a dispatch that failed before mounting its workspace.

Recipe `08-fleet-assurance` enforces a two-way trace-and-vouch check in `fleet_stop.py`:

```mermaid
sequenceDiagram
    participant UI as scheduler-ui.json (Board)
    participant LOG as scheduler-runs.jsonl (12 Runs)
    participant OUT as landed-outputs.json (7 Artifacts)
    participant HOOK as fleet_stop.py (Stop Check)

    UI->>HOOK: Claims 10 of 12 (83.3%) succeeded; board-digest last_run = 09:30Z
    LOG->>HOOK: Lists 10 exit-0 runs (RUN-001..010) and 2 nonzero exits (RUN-011..012)
    OUT->>HOOK: Lists 7 non-empty SHA-256 outputs (OUT-001..007)
    HOOK->>HOOK: Joins exit-0 runs to landed outputs -> flags RUN-008, RUN-009, RUN-010 as silent exits
    HOOK->>HOOK: Joins UI last_run to RUN-012 (exit_code 2) -> flags false timestamp advance
    HOOK-->>UI: Refuses memo until 7 of 12 (58.3%), all 3 silent IDs, and RUN-012 are reported
```

## 5. What compresses across model generations, and what compounds

As models improve over successive releases, prompt compensations decay in value while domain specifications appreciate:

| Layer | Expected trajectory as models improve | Why |
|---|---|---|
| Step-by-step decomposition prompts | Shrinks and gets rewritten | Stronger models plan sub-steps without micro-instruction |
| Generic retry and parsing wrappers | Absorbed by platform runtimes | Tool-call formatting and transient retries standardize in the host |
| Metric dictionaries (`definitions.json`) and state rules | Compounds across releases | Deduplication grain, SLA clocks and regulatory state transitions come from the business domain |
| PreToolUse authority boundaries (`G4c`, `ITOPS-RULINGS`, `FLEET-CONCLUDE`) | Permanent governance requirement | Separating preparer from approver is an institutional control, independent of model accuracy |
| Synthetic cases, hidden answer keys and `accept.py` | Primary durable benchmark asset | Lets an operator measure two builds or models on the exact same job with Wilson intervals |

Read [review-guide.md](review-guide.md) next for the complete desk-by-desk and recipe-by-recipe verification matrix and terminal runbook.

Google Antigravity, Gemini, Google Docs, Google Sheets, Google Slides, and Google Drive are trademarks of Google LLC.
