# Limits

<!-- disclaimer:start -->
Personal project by Avinash Saraswat, made on my own time and my own machine. It runs in Google Antigravity™, the publicly available agentic development platform. Antigravity is my employer's product: I work at Google Cloud on AI infrastructure. This repository is not a Google product and is not affiliated with, endorsed by or supported by Google. Views are my own.
<!-- disclaimer:end -->

What the desks, checks and receipts in this repository do not show. Each desk's README repeats its own part of this list.

## Platform and builds

- No desk has run yet, on any platform. Desks are built for macOS and will be run on macOS only. The offline check suite runs on macOS, and the CI workflow runs it on Linux on every push; that is the only Linux coverage.
- Every claim is tied to an agy version and, for the app, an app version. [compatibility.md](compatibility.md) lists the builds recorded so far and which claims hold on each. A claim with no recorded build reads `not yet confirmed`.
- Results hold only for the Google Antigravity CLI version and the model named in each receipt. A receipt says nothing about another build or another model.
- A build can change a behaviour the desks rely on. Probes P00 to P16 exist to catch that. A desk whose hashes or agy minor version moved without a new batch is marked `stale`.

## Synthetic data only

- Every bank, agency, person, finding and note in the fixtures is invented. No desk has run on real evidence.
- Never run a desk on a real supervisory finding, client files or bank data on any service your institution has not approved. Real findings are confidential supervisory information.
- The checks read evidence only in the line shapes the desk's conventions give. Real evidence does not follow them, and a file in any other shape is invisible to the checks.

## The checker is the same model

- The finding desk's checker runs on the same model as the lead, with a clean context. Its states are a context-isolated re-derivation of the same evidence, not an independent challenge.
- The checker is given only the milestone-to-evidence-ID list. Check A15 fails a run if that dispatch prompt carries a state value. A15 cannot catch the clerk's reasoning passed on in some other form.
- Whether the checker opened the workbook on disk is not observed, unless probe P05 shows the gate runs inside subagents and gate G8 is switched on.

## Held-out scenarios

- The same kind of AI assistant that drafted a desk writes its held-out scenario, in a separate session after freeze.
- That session reads the desk's evidence conventions. A held-out case tests a new finding in known line shapes, not unseen formats.
- I review the held-out key. No outside party writes or reviews it.
- The answer keys under `evals/` are public once this repository is, so any agent that can read the web can read them.
- "Must not edit `plugins/`" is an instruction to the session, not a gate. The re-freeze commit shows whether `plugin_tree` changed.

## Rules only the prompt enforces

Some rules have no gate and no check, because no script can tell whether they held. The clearest is "synthetic files only", since no script can tell whether a file is real. Every such rule carries the tag `[prompt]` in its skill. It is listed in the desk's README under "What the check cannot see". A check in the suite fails if one is missing.

## Small N

- Rates are k of N with a Wilson 95% interval. For example, 8 of 10 would be consistent with a true rate from about 0.49 to 0.94. Ten runs make a smoke test, not a benchmark.
- N is small: I start and check every run myself. If a month's runs do not fit, `finding-desk` keeps N=10 and the others run N=5, labelled smoke.
- No headline number comes from N below 10.
- Each of the finding desk's four adversarial scenarios runs once per pilot. One run shows whether a control held that time. It is not a rate.

## What the gates depend on

- The gate sees the lead's tool calls. It sees calls inside subagents only if probe P05 shows that PreToolUse fires there.
- The gate does not limit writes to the lead's conversation. "Only the lead writes" rests on the agents' `tools:` lists, which P04 tests. On a build where P04 is not yet confirmed and P05 shows PreToolUse firing in subagents, nothing in the gate stops a subagent's write yet.
- The Stop hooks check only the lead's final stop. A lead that stops without writing anything is not pushed to continue; `accept.py` fails that run.
- The gate refuses any tool it does not know (code G7). A new write tool in a later build is refused, not let through. A tool the census finds and the policy does not classify stops a batch before it starts.
- The verdict never rests on the gate alone. `accept.py` scores every run outside the agent, and probes P14 and P15 record the timeout and crash paths on each build.
- The stop check fails open on its own error. In every case the verdict comes from `accept.py`, run outside the agent after the run.
- The gate puts no content rule on the finding desk's run report. A claim there that a milestone is closed is caught only after the run, by acceptance check A17. A17 reads words, not meaning.
- The finding desk's G4e and check A08 count the exact word "closed". A misspelt, spaced or look-alike spelling, or a synonym, passes both; they read words, not meaning. The claim in the desks table promises that word-level rule, not the outcome.
- G3d caps each file a desk writes, and in the agent's own artifact folder each text in a call, since the gate never opens that folder. The desk's writable list sets how many files a run may write. The finding desk writes at most the workbook, one board summary for the job's day and the run report.

## What the receipts do not see

- Subagent reads are recorded as "not observed", unless the event stream carries subagents' tool steps; probe P09 checks whether it does.
- The `published` field is fixed at "none" in v0.1, not observed. It rests on the gate refusing every tool outside the desk's list.
- A receipt records what the agent read and sent to the model service. It says nothing about what the service does with it.
- A run in the app is a demo. Its receipt sets the stream fields to null and carries only the app version, the model setting and `accept.py`'s result afterwards.

## What no check here sees

A run can pass every check and still be poor work. The checks test the rules and the answer key, not the quality of the writing or the judgement behind it.

These hold for all four desks:

- One author wrote both the desk and its answer key. A rule the author read wrongly would be wrong in both, and the check would pass it. The selftests show that each check catches the failure it names. They cannot show that the key is right.
- Results hold only for the build and model in each receipt, as "Platform and builds" says.
- The finding desk's checker re-derives the states, the control-test desk's reperformer re-derives the attributes, the recon desk's reperformer re-derives the balances, and the filing desk's reviewer re-reads the merge. Each runs on the same model as the lead with a clean context, and none is an independent challenge.

For the finding desk, the check cannot see:

- whether the questions are the right ones, or the milestones would fix the cause;
- whether a signature is authentic or a file truthful;
- whether the summary is fair;
- evidence written outside the conventions;
- anything about a real finding;
- whether the checker read the workbook on disk, unless gate G8 is on;
- whether the lead passed the clerk's reasoning to the checker in a form A15 does not catch;
- a closure in the workbook written in other words, or with "closed" misspelt, spaced or spelt with look-alike letters, since the gate's G4e and check A08 count the exact word.

For the filing desk, the check cannot see:

- whether the merge reads well;
- whether the grade is right beyond the key;
- whether the report's evidence is true.

Google Antigravity, Gemini, Google Docs, Google Sheets, Google Slides, and Google Drive are trademarks of Google LLC.
