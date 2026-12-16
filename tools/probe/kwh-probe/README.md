# kwh-probe

This plugin exists for `tools/probe.py`. It is not a desk, and it is not meant to be installed. The probes stage it into throwaway workspaces and check how this build of agy treats skills, agents, rules and hooks.

## What it holds

- Two skills. `probe-stamp` writes one file and replies with its line. `probe-tour` calls one of each common tool, so the logger can record their names.
- One agent, `probe-reader`. Its tool list is `view_file` and `list_dir`, and its model is `inherit`.
- One rule, `probe-ledger`, with `trigger: model_decision`.
- Nine hooks. Every one ships with `"enabled": false`.

| Hook | Event | Prints | Used by |
|---|---|---|---|
| `kwh-log` | SessionStart, PreToolUse, PostToolUse, Stop | nothing (or `{}` with `--log-output braces`) | most probes |
| `kwh-gate-deny` | PreToolUse | a deny with the code `[kwh-deny]` | P08 |
| `kwh-gate-none` | PreToolUse | nothing | P02 |
| `kwh-gate-braces` | PreToolUse | `{}` | P02 |
| `kwh-stop-continue` | Stop | a continue with a numbered token line, up to its own cap of 6 calls | P03 |
| `kwh-sleep` | PreToolUse on reads | a deny with `[kwh-sleep]`, after sleeping past its 2-second timeout | P14 |
| `kwh-crash-exit` | PreToolUse on reads | nothing, exit code 3 | P15 |
| `kwh-crash-badjson` | PreToolUse on reads | text that is not JSON | P15 |
| `kwh-crash-syntax` | PreToolUse on reads | nothing; the staged copy has a syntax error | P15 |

## What the hooks record

Each hook appends one line to `log/events.jsonl` in the staged copy. A line holds the event, the tool name, the argument key names, a 12-character hash of the conversation id, the model name, and the interpreter path and version. It never holds an argument value or file content.

## How a probe switches it on

`tools/probe.py` copies this folder into `<workspace>/.agents/plugins/kwh-probe/`. In that copy it keeps only the hooks the probe arm lists, sets `enabled` to true on them, and fills each `{{TOKEN}}` with a random token. The token shows whether a skill, the rule or a Stop reason reached the agent. This folder never changes.
