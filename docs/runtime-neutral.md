# Runtime-independent and model-independent execution

<!-- disclaimer:start -->
Personal project by Avinash Saraswat, made on my own time and my own machine. It runs in Google Antigravity™, the publicly available agentic development platform. Antigravity is my employer's product: I work at Google Cloud on AI infrastructure. This repository is not a Google product and is not affiliated with, endorsed by or supported by Google. Views are my own.
<!-- disclaimer:end -->

Every desk under `plugins/` and every starter recipe under `recipes/` separates **deterministic domain verification** (Python 3.9 standard-library scripts, JSON policies, SHA-256 input pins, and human sign-off ledgers) from the **agent runtime and model** that edits the workspace.

The same check script runs in each of three runtime modes, whichever model edits the workspace. Moving between modes changes no rule or check file.

## 1. One-command drop-in staging (`tools/dropin.py`)

Stage any of the four desks or eight starter recipes into a clean directory outside this clone:

```sh
# List all 4 desks (with scenarios) and all 8 starter recipes
python3 -I tools/dropin.py --list

# Drop in a desk scenario
python3 -I tools/dropin.py finding-desk --out ~/kwh-finding

# Drop in a multi-session starter recipe
python3 -I tools/dropin.py 07-multisession-itops --out ~/kwh-itops
```

`dropin.py` creates `<out>/ws` (an isolated git-baselined workspace with `.agents/` or `.desk/` opt-in files enabled in that copy only) and writes two companion files in `<out>/` **beside** `ws/` so `ws/` stays byte-clean against its baseline manifest:

- `<out>/TASK.md`: a self-contained, model-neutral operator brief naming the workspace path, the `SKILL.md` procedure, capability-tier guidance, the task prompt, and the standalone verification command.
- `<out>/hooks-flat-cli.json`: a ready-to-merge hook configuration pointing at the staged Python scripts with absolute paths for terminal and IDE CLI hook runners.

## 2. Dual-protocol hook wire adapter (`lib/wire.py`)

Agent runtimes serialize hook stdin and interpret hook exit codes in two main wire shapes. `lib/wire.py` (synced byte-for-byte into every desk and recipe as `scripts/_wire.py`) inspects each stdin JSON payload at runtime and translates both shapes into one canonical check path:

| Lifecycle event | Structured `toolCall` envelope (for example, Google Antigravity) | Flat `tool_input` CLI envelope (terminal and IDE CLI hook runners) |
|---|---|---|
| **SessionStart** | Reads `workspacePaths` and `conversationId`; emits `{"injectSteps": [{"systemMessage": ...}]}` on stdout (`exit 0`). | Reads `cwd` and `session_id`; records or rotates lead session state; emits the plain-text banner on stdout (`exit 0`). |
| **PreToolUse** | Reads `toolCall.name` and `toolCall.args`; emits `{"decision": "deny", "reason": "[CODE] ..."}` on stdout (`exit 0`). | Maps `Write`, `Edit`, `MultiEdit`, `NotebookEdit`, `apply_patch`, `Read`, `View`, `Glob`, `LS`, `Grep`, `Bash`, `exec_command`, `Task`, and `Agent` (resolving relative `file_path` against `cwd`); writes `[CODE] ...` to `stderr` and exits `2` on denial. |
| **Stop** | Reads `terminationReason` and `fullyIdle`; emits `{"decision": "continue", "reason": "..."}` up to three times (`exit 0`). | Emits `{"decision": "block", "reason": "..."}` on stdout (`exit 0`), bounded by the same on-disk three-attempt `stop-count` cap so a failing session never loops without bound. |

Because lead ownership, paused checkpoint markers, and stop-refusal counters live in `.desk/state/` or `.agents/state/` on disk rather than inside an agent vendor's memory format, one session can pause in a desktop runtime (such as `07-multisession-itops` waiting for a person to type the `#8hex` line in `pack/rulings.md`) and resume cleanly in a terminal or batch runtime with full SHA-256 drift verification.

## 3. Hookless standalone CLI verification (`tools/verify.py`)

Enterprise batch pipelines, custom Python orchestrators, CI jobs, and local model loops often run without interactive editor hooks. `tools/verify.py` runs the exact same desk tie-out (`T1` to `T9`, `T1` to `T8`, `FS1` to `FS5`) or starter-recipe integrity check directly from the command line:

```sh
# Human-readable report (exits 0 on PASS or PAUSED_FOR_HUMAN, 1 on FAIL)
python3 -I tools/verify.py ~/kwh-finding/ws

# Machine-readable JSON for custom orchestrators or CI loops
python3 -I tools/verify.py ~/kwh-itops/ws --json
```

`verify.py` saves and restores `.agents/state/stop-count` around recipe probes, so an external orchestrator or operator can call it repeatedly without consuming the in-session three-refusal cap.

## 4. Model-independent capability tiers

No gate, tie-out, checkpoint, or acceptance script calls an LLM or depends on a model identifier. Skills specify two capability roles that map onto whatever approved models an enterprise or personal environment provides:

1. **Fast read-only scanner tier**: low-latency, read-only sweeps over indexes, CSV rows, XBRL periods, or JSONL run logs (`index-scanner`, `board-sweeper`, `filing-scanner`, `log-correlator`, `telemetry-scanner`, `log-tracer`).
2. **Primary reasoning tier**: full-file synthesis by the single writer lead session, paired with a fresh-context reperformer or refuter (`finding-checker`, `control-test-reperformer`, `filing-reviewer`, `claim-refuter`, `memo-critic`, `valuation-refuter`, `postmortem-skeptic`, `grain-challenger`, `ipe-voucher`).

When a smaller or local model misses a calculation, grain rule, or citation on its first draft, the deterministic Stop check (or `tools/verify.py`) returns the exact failing code and line so the loop corrects the output or halts visibly rather than letting a silent error pass.

Google Antigravity, Gemini, Google Docs, Google Sheets, Google Slides, and Google Drive are trademarks of Google LLC.
