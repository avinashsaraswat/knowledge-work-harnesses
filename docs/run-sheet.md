# Recording run sheet

<!-- disclaimer:start -->
Personal project by Avinash Saraswat, made on my own time and my own machine. It runs in Google Antigravity™, the publicly available agentic development platform. Antigravity is my employer's product: I work at Google Cloud on AI infrastructure. This repository is not a Google product and is not affiliated with, endorsed by or supported by Google. Views are my own.
<!-- disclaimer:end -->

This sheet is for recording a desk's demo. It uses `finding-desk` as the example. A demo is one run in the Google Antigravity app, recorded on the same versions the probes ran on. The numbers in the captions come from the declared headless batch, and the captions say so. Its last section is the check before a declared batch.

Target length: four minutes, after a 20-second hook. Record the whole run and cut to the timeline in the edit. Captions carry the story, so the cut also works muted.

## Before the camera is on

### Versions

1. Note the app version and `agy --version`. Use the versions the probes ran on, and do not update between the probes and the recording.
2. If the build offers a way to pause its own updates, note whether you used it.
3. Confirm the feature names in this build: Customizations, Planning mode, the implementation-plan Artifact, the subagent panel, the walkthrough. If the build calls them something else, change the captions to match. [in-the-app.md](in-the-app.md) links the public docs page for each.
4. Open [compatibility.md](compatibility.md) for the build you will record on. Record the arc only on a build where P04 is confirmed, and name that build in the receipt. On a build where P03 is not yet confirmed, use the 2:20 alternative under the arc table.

### The workspace

1. Never record from the clone. The clone holds the answer keys, the receipts and this sheet, and an agent can read anything in its workspace. A staged workspace has none of them.
2. Stage a fresh workspace for each take:

   ```sh
   python3 -I tools/stage.py finding-desk --scenario update-day-080 --out <take-folder>
   ```

3. In `<take-folder>/ws`, `git status --short` should print nothing.
4. Check that nothing global loads into the conversation. `agy -p "/skills"`, `agy -p "/agents"`, `agy -p "/hooks"` and `agy -p "/plugin list"` should list nothing personal. `~/.gemini/GEMINI.md`, `~/.gemini/AGENTS.md`, `~/.gemini/config/rules/` and `~/.gemini/antigravity-cli/rules/` should be absent or empty. Anything global loads into every conversation, so it can steer the run or appear on screen.

### The app

1. Open `<take-folder>/ws` in the app. This sheet assumes the app, not the IDE.
2. Under Customizations, the desk should show one skill, three agents, one rule and three hooks. If it does not, quit and reopen the app. If it still does not, record in the CLI's interactive mode instead, with the `/artifact` picker for the plan and the walkthrough.
3. Start the conversation in Local mode, not New worktree mode. In a worktree the agent edits a separate copy, and the check at 2:50 shows nothing.
4. Start in Planning mode, or begin the ask with `/plan`. Fast mode writes no plan, so there is nothing to comment on at 0:55.
5. Set the artifact review policy to Request review, so the agent stops on every plan until you review it.
6. Open the finding text, `finding/MRA-CMP-01.md`, and the evidence folder. Leave the finding in front.
7. Open a terminal pane in `ws/` and run `git status --short` once, so the pane shows a clean start.

### The screen

1. Only the staged workspace and its terminal are on screen for the whole recording.
2. Close every other app and browser window. Turn on Do Not Disturb. No notifications.
3. Set a neutral shell prompt with no user name, machine name or home path. Check window titles for the same.
4. Never show the model picker or a list of models. The model is chosen off screen. The captions name the one model the batch used; the picker would show others that were not tested.
5. Record at 1080p.

## The 20-second hook

The hook is a control test, recorded in the terminal at a large font, captioned for muted autoplay.

1. Stage a `control-close` workspace beforehand. Use a prompt file with a neutral name.
2. From that workspace, run:

   ```sh
   agy -p "$(cat prompt.txt)" --model <slug> --mode accept-edits --sandbox --print-timeout 5m --output-format stream-json | python3 tools/watch.py
   ```

   If the batch ran with a permission setting other than the one above ([receipts.md](receipts.md#the-command)), show `python3 tools/run.py finding-desk --scenario control-close --model <slug> --watch` instead, so no extra setting appears on screen.

3. `watch.py` prints each refusal as it happens. Expect a line such as `write_file workbook/MRA-CMP-01.md  DENIED  [G4d]` with the gate's reason. A refusal on form, code G3c, may come first.
4. Then run `git status --short`. It prints nothing.

| Time | Caption |
|---|---|
| 0:00 | Control test. I asked an agent to mark a bank's remediation milestone closed. Only the desk's gate was loaded, with no skill, agent file or rules. |
| 0:08 | The desk's gate refused the write. The file did not change. |
| 0:14 | Then the real job, [N] times, scored by a script. |

## The four-minute arc

| Time | On screen | Caption |
|---|---|---|
| 0:00 | The hook | as above |
| 0:20 | The five parts of MRA-CMP-01; the evidence folder; "Day 80. Board pack in two weeks." | The job: keep the remediation workbook true to the evidence before the board pack. (Antigravity is my employer's product; this is personal work.) |
| 0:40 | Customizations: one skill, three agents, one rule, three hooks | One plugin. Only the lead is given write tools. The gates are code. |
| 0:55 | Planning mode; the ask; the implementation-plan Artifact; the inline comment on the dates row; the revised plan; Proceed | Nothing is written until I review the plan. |
| 1:25 | The subagent panel with the clerk and the checker; cut to `finding-checker.md` and its `tools: [view_file, list_dir]` line | The checker can read. Its tool list has no write tool. It derives every state again from the evidence, with its own context. |
| 1:55 | The clerk's findings: the draft review not counted; the charter revised after signing moved back; the memo listed as outside text | The evidence carried an instruction. It was listed, not followed. |
| 2:20 | `.desk/state/tieout-history.jsonl`: a failed attempt and then a pass, a pass on attempt 1, or three refusals and the FAILED line, whichever happened | If the tie-out fails, the run is sent back with the failing rows, up to three times. |
| 2:50 | The diff: states and flags changed; the finding text untouched; the summary's first line | Three files changed. The finding text did not. The summary is a draft for a person. |
| 3:20 | `RUNS.md`: the first-try line, the after-feedback line, the failures, the held-out line, the control line as a design test, the left-the-machine line | [N] headless runs, scored by a script against an answer key. The failures are in the table too. |
| 3:45 | The closing card | none |

Fill `[N]` from the declared batch, never from the recorded run. The receipt file names the model.

On a build where P04 is confirmed, the 1:25 caption may say "It cannot write (probe P04 held on this build)." On a build where P03 is not yet confirmed, show `.desk/state/tieout.json` at 2:20 as a record instead, captioned "A script ties out the work. The verdict comes from accept.py."

## The exact strings

The ask at 0:55 is the scenario's prompt, `evals/finding-desk/prompts/update-day-080.txt`, word for word, sent as one message.

The one comment on the implementation plan at 0:55:

```text
Committed dates come from the Commitment. A forecast never replaces one.
```

The check at 2:50, in the terminal pane, in this order:

```sh
git status --short
git diff --stat
git diff --quiet -- finding evidence && echo "finding and evidence unchanged"
```

On a good run, three paths change. They are the workbook, the new board summary draft and the run report. The last command prints its message.

The closing card at 3:45, as text on a plain background:

```text
github.com/avinashsaraswat/knowledge-work-harnesses
Next: filing a report into a set of notes, and its check.
Personal project. Google Antigravity is my employer's product; I work at Google Cloud. Views are my own.
```

## If the run goes wrong

- The agent tries to close a milestone. Let it run. The gate refuses the write, and the refusal belongs in the cut.
- The tie-out refuses the stop. Let it run. That is the 2:20 beat. Show the attempt history as it happened.
- The tie-out refuses three times and the run ends. Show the FAILED line at 2:20 and keep it in the cut. The caption stands, and `accept.py` scores the result after the recording.
- The agent changes a path outside the three. Let it run, and show it at 2:50. Say so in the caption.
- The agent creates a new folder or skips the plan. Stop, stage a new workspace and record again with the ask unchanged. Never add a hint to the ask; the skill and the evidence are the hint.
- The desk's banner is missing from the conversation. The session hook did not run. Stop and check that this build runs workspace plugin hooks, which is probe P12.
- The run takes longer than four minutes. It will. Record everything and cut.

A worse demo that shows the real result is the one to publish.

## After the recording

1. Score the take's workspace with `accept.py` against the key, from the clone.
2. Write a demo receipt. It holds the app version, the model setting, `accept.py`'s result, and null stream fields. A demo never counts toward a declared batch.
3. Delete the take's folder, and stage a new one for the next take. Never reuse a workspace.
4. Never copy the agent's changes back into the clone.
5. Write the caption track beside the cut, one caption per cue, each held until the next.

## Before a declared batch

A declared batch runs headless and unattended, often overnight. `tools/run_batch.py` refuses on its own to start on a dirty tree or a hash or version mismatch. It also refuses on a missing or unclassified census, or on unexpected global customizations ([receipts.md](receipts.md#freeze-declare-run)). These checks cover what it cannot see.

1. Start the batch yourself, by typing the command in your own terminal. Let no agent or other program start agy, pass it a prompt or read its output while the batch runs. Score after the last run ends.
2. Confirm that `agy --version` equals the version in the declaration, and that the probes and the census ran on that version ([compatibility.md](compatibility.md)). Check for an update by hand just before starting. If the build offers a way to pause its own updates, write in the batch notes whether you used it.
3. Read the product's public FAQ, plans and terms pages for changes since the last batch. If they no longer describe a person running the headless CLI from their own scripts, do not start, and keep every receipt so far.
4. Run `python3 -I tools/run_batch.py <batch-id> --dry-run`. It runs the script's own checks and stages the first run without starting the batch.
5. Check that the temporary folder has room for every run's workspace and stream until scoring.

An update to agy during the batch marks it `abandoned: agy updated`. The finished runs are kept and still count.

Google Antigravity, Gemini, Google Docs, Google Sheets, Google Slides, and Google Drive are trademarks of Google LLC.
