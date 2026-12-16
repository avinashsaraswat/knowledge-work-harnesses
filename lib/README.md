# lib

Shared code for the desks. A plugin is installed on its own and cannot import from this folder. Each plugin carries byte-identical copies in its `scripts/` folder instead. `tools/checks/sync.py` fails the build when a copy differs from its source here.

| File | Copied to | What it does |
|---|---|---|
| `wire.py` | `plugins/*/scripts/_wire.py` and `recipes/*/agents-bundle/scripts/_wire.py` | Normalizes structured `toolCall` JSON envelopes and flat CLI `tool_input` JSON envelopes (`Write`, `Edit`, `Read`, `Glob`, `Grep`, `Bash`, `Task`, `cwd`, `session_id`), emitting stdout JSON on structured calls and `stderr` exit code `2` / `"block"` on flat CLI calls. |
| `gate.py` | `plugins/*/scripts/_gate.py` | The hook engine. `main(content_check, on_pass)` is the PreToolUse entry, `session_main()` the SessionStart entry and `is_lead(payload, state_dir)` the lead test. It applies codes G0 to G9 from the `policy.json` beside the calling script. |
| `md.py` | `plugins/*/scripts/_md.py` | `parse_frontmatter`, `tables`, `section` and `headings` for the Markdown the desks read. |
| `stop.py` | `plugins/*/scripts/_stop.py` | `final_stop(payload)` tells a desk's Stop hook whether a stop is one it checks, from the documented `terminationReason` and `fullyIdle` fields. `log_stop(state_dir, payload, enforced)` keeps one uncounted line per Stop call in `.desk/state/stop-events.jsonl`. |
| `linkcheck.py` | `plugins/filing-desk/scripts/_linkcheck.py` | `scan(root, include_inbox=False)` lists the wikilinks and relative links that do not resolve. It is derived from the link checker in a demo set of notes I wrote earlier. |
| `ledger.py` | `plugins/*/scripts/_ledger.py` and multi-session recipes | `inputs_fingerprint`, `parse_rulings`, `apply_rulings`, `write_checkpoint`, `verify_resume_pin` and `rotate_if_paused` for jobs that pause on human rulings and resume across sessions. |
| `office.py` | desks and recipes that read Office or CSV exports | Standard-library readers (`read_csv_rows`, `read_docx`, `read_pptx`, `read_xlsx`, `read_text_any`) with zero third-party packages. |
| `recipe_gate.py` | `recipes/*/agents-bundle/scripts/_gate.py` | The shared hook engine for the starter recipes, with disk-backed stop refusal caps, lead-only workspace writes, and multi-session pause-and-resume rotation. |
| `artpack.py` (`artpack_codec.py`, `artpack_bounds.py`, `artpack_md.py`, `artpack_sanitize.py`, `artpack_html.py`, `artpack_io.py`, `artpack_ws.py`) | imported by `tools/art.py` and `tools/checks/artpack.py` (standalone-ready) | Packages bounded workspaces and Markdown deliverables into air-gapped `.artifact.html` bundles (`artifact-pack-v1`), hashes and signs whole payloads, verifies byte-for-byte HTML page parity, treats blank sign-off sections across every desk and recipe as open rulings, sanitizes HTML after placeholder restoration, scrubs paths and scans secrets across all strings, and unpacks with `trust: external` quarantine. |

## How the gate decides

- With no opt-in file at a workspace root, the gate prints nothing (G0). It does nothing in a workspace until a person runs the desk's `new_job.py`, which writes that file.
- With the opt-in file present, it refuses every tool the policy does not list. Any error is a refusal (G9).
- A refusal is one JSON object with a deny decision and a reason that starts with the code in brackets, such as `[G3a]`. When the gate has no objection it prints nothing.
- The gate never grants a permission and never changes a tool call.
- A write into the agent's own artifact folder (its plan, task list or walkthrough) gets no opinion (G1a), only when that folder lies outside every workspace root. The gate compares the two paths and never opens the folder. Those files are the agent's own account, never evidence, and no check reads them. The size cap below still holds there. Since the gate never opens that folder, it refuses any text in the call over the cap (G3d).
- `invoke_subagent` passes (G2) only when every agent it names is on the desk's list. The gate reads a flat `TypeName` and the documented `Subagents` list of `{TypeName, ...}` entries.
- A `write_file` that would leave its file over the policy's `max_write_bytes` (1,000,000 when absent) is refused with G3d. An append counts the bytes already on disk. The gate decides from sizes alone, before it reads the target or runs a content rule. The cap is per file; a desk's writable list sets how many files a run can write. In the offline hook case, the gate refuses a 20 MB write well inside the desk's 10-second hook timeout. Whether the host passes such a payload to the hook in time is probe P14's question.
- Rules about file contents belong to the desk. Its `content_check` sees the file before and after the write and returns a code or nothing.

## Limits

- The gate sees one tool call at a time. It cannot see what the model takes from a file that the policy lets it read.
- The phase-read rule (G8) ships off. It depends on hooks firing inside subagents, which probe P05 checks.
- What the host does when a hook times out or crashes is outside the engine. It is unknown until probes P14 and P15 run.
- A desk's Stop hook checks only a final stop: not while work is still running, and not after a cancel, an error, a budget stop or a pause for review. A build that sends neither Stop field is checked on every stop.
- `md.py` reads `#` headings only and a subset of frontmatter. Frontmatter outside the subset raises `ValueError`.

Python 3.9 or later, standard library only, no network.
