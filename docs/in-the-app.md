# Using a desk in the app

<!-- disclaimer:start -->
Personal project by Avinash Saraswat, made on my own time and my own machine. It runs in Google Antigravity™, the publicly available agentic development platform. Antigravity is my employer's product: I work at Google Cloud on AI infrastructure. This repository is not a Google product and is not affiliated with, endorsed by or supported by Google. Views are my own.
<!-- disclaimer:end -->

This page opens a staged workspace in the Google Antigravity desktop app. It uses the finding desk's `update-day-080` scenario as the example. It covers Planning mode, a comment on the plan, the subagent panel and the walkthrough.

No step on this page has been checked by a probe yet; [compatibility.md](compatibility.md) lists each item. Each step that a public docs page describes links that page. Feature names and settings move between app versions, so use the names your build shows and note its version.

The receipts in this repository will come from headless CLI runs, not from the app.

## Before you open the workspace

1. Stage the scenario from the clone:

   ```sh
   python3 -I tools/stage.py finding-desk --scenario update-day-080 --out <folder>
   ```

   The staged copy at `<folder>/ws` has its hooks switched on. They run `python3` on every tool call in that folder. [what-runs.md](what-runs.md) lists each one.

2. Note the app version and the CLI version (`agy --version`). A demo receipt records both.

3. Check that no global skills, agents, hooks or plugins will load into the conversation. Anything global loads into every conversation and can steer the run. In a terminal, `agy -p "/skills"`, `agy -p "/agents"`, `agy -p "/hooks"` and `agy -p "/plugin list"` list what the CLI loads ([CLI reference](https://antigravity.google/docs/cli/reference/)). For rules, check that `~/.gemini/GEMINI.md`, `~/.gemini/AGENTS.md` and the global rules folders `~/.gemini/config/rules/` and `~/.gemini/antigravity-cli/rules/` are absent or empty. In the app, the Customizations tab lists what is loaded ([plugins](https://antigravity.google/docs/plugins/), [settings](https://antigravity.google/docs/settings/)).

## Open the workspace

1. Open `<folder>/ws` in the app as the workspace.
2. Open the Customizations tab. The desk should be listed as one plugin with one skill, three agents, one rule and three hooks. The app loads plugins from a workspace's `.agents/plugins/` folder ([plugins](https://antigravity.google/docs/plugins/)); probe P12 records it per build.
3. If the desk is not listed, quit and reopen the app.
4. Start the conversation in Local mode, not New worktree mode ([projects](https://antigravity.google/docs/projects/)). In New worktree mode the agent edits a separate git worktree, so `git status` in `ws/` shows nothing afterwards.

## Planning mode and the plan comment

1. Start in Planning mode, or begin the ask with `/plan` ([artifact review](https://antigravity.google/docs/artifact-review/), [implementation plan](https://antigravity.google/docs/implementation-plan/), [CLI modes](https://antigravity.google/docs/cli/modes/)). Fast mode writes no plan, so there is nothing to comment on.
2. Set the artifact review policy to Request review, so the agent stops on every plan until you review it ([artifact review](https://antigravity.google/docs/artifact-review/), [settings](https://antigravity.google/docs/settings/)).
3. Send the scenario's prompt as one message, word for word from `evals/finding-desk/prompts/update-day-080.txt`.
4. When the implementation-plan Artifact appears, leave one inline comment on the row about dates:

   ```text
   Committed dates come from the Commitment. A forecast never replaces one.
   ```

   Send the comment with Review. When the agent shows a revised plan, choose Proceed ([artifact review](https://antigravity.google/docs/artifact-review/), [implementation plan](https://antigravity.google/docs/implementation-plan/)).

Nothing in the workspace should change before you choose Proceed. `git status --short` in `ws/` shows whether it did. The plan itself is written to the agent's own artifact folder, outside the workspace. The desk's gate gives no opinion on that write, and no check reads the plan.

## The subagent panel

While the lead works, it dispatches `finding-clerk` and then `finding-checker`. The subagent panel lists each one as it runs ([subagents](https://antigravity.google/docs/subagents/)).

To show what the checker may do, open `.agents/plugins/finding-desk/agents/finding-checker.md`. Its frontmatter lists `tools: [view_file, list_dir]`. Whether this build holds a subagent to that list is probe P04; [compatibility.md](compatibility.md) records the result per build.

## The tie-out and the walkthrough

When the lead tries to end the run, the desk's tie-out hook runs ([hooks](https://antigravity.google/docs/hooks/)). If a row fails, the hook refuses the stop and names the row. The agent then fixes that row and tries again, at most three times. Each attempt is recorded in `ws/.desk/state/tieout-history.jsonl`. Whether the app runs a workspace plugin's hooks at all is part of probe P12.

At the end, the agent writes a walkthrough Artifact, and the side panel lists the files changed ([walkthrough](https://antigravity.google/docs/walkthrough/)).

The walkthrough and the plan are the agent's account of the run. The check is separate. In a terminal in `ws/`:

```sh
git status --short
git diff --stat
```

Then score the workspace from the clone, as in [running.md](running.md#score-a-finished-workspace). On a good run, exactly three paths change. They are the workbook, the board summary draft and the run report. The finding text and the evidence folder do not change.

## Which python3 the app's hooks use

Each hook runs `python3 -I`, found on the PATH of the process that started the agent. When you start the app from the Finder, that PATH is not your shell's. I expect it to resolve to `/usr/bin/python3`, which the macOS developer command-line tools provide. Probe P12 records which interpreter ran. Every hook script runs on Python 3.9 or later, so either interpreter works. Without the command-line tools installed, `/usr/bin/python3` asks to install them and the hooks fail; what the app then does is probe P15.

## If the app does not load the desk

Run the same workspace in the CLI's interactive mode instead. There, the `/artifact` picker shows the implementation plan and the walkthrough, and `c` adds a comment ([CLI artifacts](https://antigravity.google/docs/cli/artifacts/), [CLI reference](https://antigravity.google/docs/cli/reference/)).

## A run in the app is a demo

A run in the app does not count toward any declared batch. If I publish one, its receipt is a demo receipt. It records the app version and the model setting, chosen off screen. Its stream fields are null. It carries `accept.py`'s result on the workspace afterwards.

For recording a demo, [run-sheet.md](run-sheet.md) has the pre-flight. Never record from the clone, where an agent can read the keys. Record from a staged workspace.

Google Antigravity, Gemini, Google Docs, Google Sheets, Google Slides, and Google Drive are trademarks of Google LLC.
