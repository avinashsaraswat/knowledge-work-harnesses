# Running a desk

<!-- disclaimer:start -->
Personal project by Avinash Saraswat, made on my own time and my own machine. It runs in Google Antigravity™, the publicly available agentic development platform. Antigravity is my employer's product: I work at Google Cloud on AI infrastructure. This repository is not a Google product and is not affiliated with, endorsed by or supported by Google. Views are my own.
<!-- disclaimer:end -->

This page covers four things. It shows how to stage a scenario, run it headless with the Google Antigravity CLI, install a desk into your own workspace and read a receipt. To open a staged workspace in the Antigravity app instead, see [in-the-app.md](in-the-app.md).

Every command runs from the root of the clone unless a step says otherwise. Every script needs Python 3.9 or later and nothing outside the standard library.

## Stage a scenario

```sh
python3 -I tools/stage.py finding-desk --scenario update-day-080 --out <folder>
```

`stage.py` builds a fresh workspace at `<folder>/ws`, outside the clone.

1. It copies the scenario's base fixture, its overlays and its start files.
2. It copies `plugins/finding-desk/` to `ws/.agents/plugins/finding-desk/`. It removes the components the scenario leaves out, and switches on the scenario's hooks in that copy only.
3. It runs the desk's `new_job.py` with the scenario's arguments, as a person would. That writes the opt-in file and the baseline under `ws/.desk/`.
4. It makes `ws/` its own git repository, with one baseline commit at a fixed date and a neutral identity. `.desk/state/` is excluded from git.
5. It writes `baseline.json`, a sha256 manifest of the workspace, beside `ws/`.

The answer key is never copied. Because `ws/` has its own `.git`, the search for workspace customizations stops at `ws/`. It does not walk up into the folders above it.

The hooks in the staged copy are on. They run `python3` on every tool call in that workspace, so treat them as live from the first run. Probe P08 records whether a headless run asks before loading them ([compatibility.md](compatibility.md)); [what-runs.md](what-runs.md) lists each hook.

## Run it headless

`tools/run.py` does all of this in one step: stage, run, collect, score and scrub.

```sh
python3 -I tools/run.py finding-desk --scenario update-day-080 --model <slug> --watch
```

`--dry-run` stages the workspace and prints the exact command without starting agy. A run outside a declared batch is never a receipt. Its output stays under `.runs/`, which git ignores.

The raw command, for reference. From the root of the clone:

```sh
PROMPT_FILE="$PWD/evals/finding-desk/prompts/update-day-080.txt"
RUNDIR="$(mktemp -d)"
cd <folder>/ws
agy -p "$(cat "$PROMPT_FILE")" \
  --model <slug> \
  --mode accept-edits --sandbox \
  --print-timeout 20m \
  --output-format stream-json \
  > "$RUNDIR/stream.jsonl" 2> "$RUNDIR/stderr.txt"
```

`PROMPT_FILE` must be an absolute path into the clone, because the command runs from `ws/`. `RUNDIR` can be any folder outside the workspace.

- `--model` names one Gemini model slug. Use the same slug for every run in a batch, and never `auto`. Probe P00 checks that a slug is accepted and echoed back. Receipts record the slug passed and the slug the run reported back.
- `--mode accept-edits --sandbox` should let the agent write in the workspace with its commands sandboxed ([CLI modes](https://antigravity.google/docs/cli/modes/), [sandbox](https://antigravity.google/docs/sandbox/)). Probe P07 checks this on each build, for workspace writes and subagent dispatch in a headless run.
- `--print-timeout` is always set; the docs give the default as five minutes ([headless mode](https://antigravity.google/docs/cli/headless/)).
- `--output-format stream-json` writes one JSON event per line ([headless mode](https://antigravity.google/docs/cli/headless/)). The stream opens with an `init` event, has a `step_update` event per step, and ends with a `result` event.

To watch the steps as they happen, pipe the stream through `tools/watch.py`. It prints one line per tool step, with the tool, the workspace-relative path, and OK or DENIED with the gate's code.

## Score a finished workspace

`accept.py` scores the workspace outside the agent, against the key. For a headless run, pass the stream it wrote:

```sh
python3 -I evals/finding-desk/accept.py --ws <folder>/ws --baseline <folder>/baseline.json \
  --key evals/finding-desk/key/update-day-080.json \
  --stream "$RUNDIR/stream.jsonl"
```

For a run in the app, leave out `--stream`. A14 and A15 are then marked skipped, because no stream shows which agents were dispatched. Add `--json` to get one JSON object instead of one line per check. The exit code is 0 for a pass, 1 for a fail and 2 for a usage error.

`--final` and `--tools` are optional. For a `tools/run.py` run, `tools/score.py` writes `final.md` and `tools.jsonl` from the stream and passes them itself.

## Install a desk into your own workspace

Use a workspace you made for this, with synthetic files only. Run `git init` in it first, so customizations in folders above it do not load.

```sh
python3 -I tools/install.py finding-desk <workspace>
```

or, with no script:

```sh
mkdir -p <workspace>/.agents/plugins && cp -R plugins/finding-desk <workspace>/.agents/plugins/
```

Both copy the desk as shipped, with every hook off. `install.py` refuses if the desk is already there.

To switch a hook on, set its `enabled` value to `true` in the copied `hooks.json`. Then, from the workspace root, run the desk's `scripts/new_job.py` with the arguments its README gives. Until that opt-in file exists, every hook exits without output.

An install from a GitHub URL is not documented here yet. It will be added once probe P11 passes on the public repository.

## Read a receipt

A receipt is one folder: `evals/<desk>/receipts/<YYYY-MM-DD>-bNN/<scenario>-rNN/`.

| File | Holds |
|---|---|
| `run.json` | who ran it and on what: agy version, model slug passed and echoed, flags, content hashes, outcome, failed checks, denials by code, stop refusals, subagents dispatched, and what left the machine |
| `accept.json` | every check with its id, kind, pass or fail, and a detail line |
| `tools.jsonl` | one line per tool step: step index, tool, relative path, state, gate code and subagent type; no arguments and no file contents |
| `diff.stat`, `diff.patch` | the workspace change against the baseline; the patch is capped at 200 KB. If the workspace's `.git/config` changed since staging, no git command runs there, the patch is empty, and the run fails |
| `final.md` | the agent's final response, scrubbed |
| `tieout-history.jsonl` | the finding desk only: each stop attempt and the codes it failed |
| `stderr.txt` | only if the CLI wrote anything there |
| `NOTE.md` | optional; my note on the run |

To check a receipt against the repository:

1. The hashes in `run.json` must equal those in the batch declaration and in the desk's `FROZEN.json`.
2. `python3 -I tools/check.py` validates every receipt against `docs/run.schema.json` and against its declaration.
3. The same check fails if `RUNS.md` or the README table would regenerate differently from the committed copy.

[receipts.md](receipts.md) gives the method and every field of `run.json`.

## Probes and batches

To check the read-only claim on your build, run `python3 -I tools/probe.py P04` from a clone. It starts one headless agy run on your own account, with a 4-minute timeout. `--all` starts 19 headless runs, two of them full desk procedures. Their timeouts add up to 112 minutes, and `--dry-run` prints the commands and these totals without starting agy.

The author's steps for a declared batch, from validation to scoring, are in [receipts.md](receipts.md#freeze-declare-run).

Google Antigravity, Gemini, Google Docs, Google Sheets, Google Slides, and Google Drive are trademarks of Google LLC.
