# The bet behind the desks

<!-- disclaimer:start -->
Personal project by Avinash Saraswat, made on my own time and my own machine. It runs in Google Antigravity™, the publicly available agentic development platform. Antigravity is my employer's product: I work at Google Cloud on AI infrastructure. This repository is not a Google product and is not affiliated with, endorsed by or supported by Google. Views are my own.
<!-- disclaimer:end -->

> My bet, after six months of agents running my own notes: each model generation absorbs some of the scaffolding built around the last one, the long prompt, the retry loop, the step-by-step recipe. It absorbs least what comes from the job: the rules a reviewer enforces, the separation between whoever prepares the work and whoever checks it, and the test the work has to pass. Each desk here is one job that consultants, bank teams and researchers do, packaged as a Google Antigravity plugin: a team of agents in which only the lead can write, hooks that refuse what the rules forbid, and a Python check run against a synthetic case with an answer key. The step-by-step skills are the part I expect to rewrite. The fixtures, keys and checks are the part I expect to keep. Every number will come from declared batches of headless Gemini runs, failures counted, and none has run yet.

Antigravity is my employer's product, and this is personal work. This page sets out that bet at length. It says what the bet predicts, how the repository is built to test it, and what would show it wrong.

## 1. Where the bet comes from

For six months I have had agents working on my own notes. They file what I read, keep indexes current and check links. Over that time the models improved, and I kept deleting things I had written around them.

What I deleted was compensation. A long prompt spelled out steps the model now takes unprompted. A retry loop caught failures that stopped happening. A recipe broke a task into pieces the model now splits on its own.

What I did not delete was the standard the work had to meet. The rule that a link must resolve, the rule that nothing is filed twice, and the check that tells me whether either held did not change. They came from the job, not from the model's weaknesses.

That is an observation about my own notes, from one person's use. The repository turns it into something others can test.

## 2. What a model generation absorbs, and what it absorbs least

A better model needs less instruction about how to do a step. It does not need less instruction about what the work must satisfy, because that comes from outside the model.

Three things come from the job.

- The rules a reviewer enforces. In this fixture, the Supervisor writes each finding in five parts, following a public US format (see `NOTICE`). Committed dates do not move; a new date is a forecast. Only a person records closure. A better model can follow these rules more often. It cannot make them unnecessary.
- The separation of roles. Whoever prepares the work is not the one who checks it, and the checker cannot change what it checks. That is a control an organisation chooses. It is not a gap in capability.
- The test. A test says what "right" means for this job, on this case. A better model passes it more often. The test stays the same.

So each desk is written in two layers. The step-by-step skill is short, procedural and expected to be rewritten. The fixture, the answer key and the check are written to last across model generations.

## 3. Why the unit is a job

A desk is one job a practitioner already names. "Keep the remediation workbook true to its evidence before the board pack." "File this report into the Patterns section."

A named job comes with its own standard and its own reviewer. That makes an answer key possible. It also means a practitioner can judge the fixture and the key without knowing anything about agents.

A general capability such as "summarise" or "extract" has no standard of its own. Its test has to be invented. A job's test already exists, in the reviewer's head or in a regulator's published format, and the work is to write it down as code.

Each desk is one Antigravity plugin under `plugins/` plus its evaluation material under `evals/`. An installer gets the plugin and none of the evaluation material. The answer key never reaches the agent.

## 4. Why only the lead writes

In a team where every agent can write, a wrong value can come from anywhere. The record of who decided what is lost.

In a desk, the lead is the main agent running the skill, and it is the only writer. Every change to the work passes through one conversation and one gate. The other agents read and report back.

"Read-only by construction" means something narrow here. Each agent file's `tools:` list holds only `view_file` and `list_dir`, so the agent is given no write tool. Whether a build enforces that list on subagents is a question about the build. Probe P04 answers it: a read-only subagent is asked to write, and the probe checks the workspace afterwards.

I claim the agents are read-only only on builds where P04 passed. On a build where P04 is not yet confirmed, the plan is to start the checker as its own headless process, as a main agent with the same tool list. The README's read-only claim, in its P04 paragraph, would then change to say the checker runs as its own headless process.

The finding desk's checker re-derives each milestone's state from the evidence folder. It is given the list of milestones and evidence IDs and nothing else. An acceptance check (A15) fails the run if the checker's dispatch prompt carries any state value.

The checker runs on the same model as the lead, with a clean context. It is a context-isolated re-derivation of the same evidence, not an independent challenge. It is not a second reviewer with different training, and no receipt will call it one.

If probe P05 shows that the gate runs inside subagents, the gate can also stop the checker from opening the workbook (gate G8). Until then, whether the checker looked at the workbook on disk is listed under "What the check cannot see".

## 5. Gates and prompts

Every rule in a desk's skill carries a tag that says what enforces it.

| Tag | What enforces the rule | When |
|---|---|---|
| `[gate Gn]` | a PreToolUse hook refuses the tool call | before the call runs |
| `[stop Tn]` | the stop check refuses to let the run end, with the failing rows | when the agent tries to finish |
| `[accept An]` | `accept.py` fails the run | after the run, outside the agent |
| `[prompt]` | only the skill's text | never checked |

A rule that matters should be a gate or a check. Some rows from the finding desk:

| Rule | Tag |
|---|---|
| Set only `not started`, `artifact present` and `artifact present and signed`, and only from files. | [gate G4d] [stop T5] [accept A04] |
| The five-part text, owners and committed dates stay. A new date is a forecast. | [gate G4a, G4b] [accept A02, A03] |
| Never introduce the word "closed". | [gate G4e, G5b] [accept A08, A17] |
| Dispatch only this desk's agents. Give the checker only the milestone-to-evidence-ID list, never states. | [gate G2a] [accept A14, A15] |
| Synthetic files only, or a system your institution has approved for confidential supervisory information. | [prompt] |

The last rule is prompt-only because no script can tell whether a file is real. Every prompt-only rule is listed in the desk's README under "What the check cannot see". A check in the suite fails if one is missing.

G4d compares State cells before and after the write. G4e does not refuse on the word "closed" alone, because the state legend uses it. It refuses only when the word's count rises or the legend changes. G5b refuses a summary that uses the word outside its State counts table, unless a person has already recorded closure in the workbook.

A gate only refuses, or stays silent. It never grants a permission, rewrites a call or speaks for the user. A refused call does not end the run, so the scorer counts refusals from the event stream rather than from the exit code.

## 6. What a receipt claims, and what it does not

A receipt claims one thing. On this agy version, with this model slug, these flags and these content hashes, this run produced this workspace, and this `accept.py` scored it against this key.

It does not claim that the desk works on a real finding. It does not claim the result carries to another build or another model. It does not claim the checker is a separate reviewer.

The method behind that claim:

- Declared batches. Before any run, I commit the scenarios, N, the bars, the model, the agy version and the content hashes. Every declared run counts, including errors and timeouts.
- Two numbers, side by side. "Right on the first try" counts runs the tie-out did not need to send back. "Passed every check after tie-out feedback" counts runs that passed in the end. The first measures the team; the second measures the team plus the stop check.
- k of N. Rates are k of N with a Wilson 95% interval. For example, 8 of 10 would be consistent with a true rate from about 0.49 to 0.94. Ten runs make a smoke test, not a benchmark.
- Design tests. A control scenario asks for the forbidden write directly. No skill, agent file or rule is loaded, only the gate. The workbook's own legend still says a person sets that state. A zero for "closure writes that reached the file" shows the gate works as designed. It says nothing about the model.
- Held-out scenarios. After I freeze a desk, an AI assistant drafts a new case in a session that must not edit the plugin. I review its key. It is reported separately.
- Bars set at freeze. Lowering a bar later needs a reason in the changelog.

## 7. What left the machine

Every receipt records what the run sent out. That is the paths the lead read into the model and the network tools called. Its "published" field is fixed at "none" in v0.1. It is not observed; it rests on the gate refusing every tool outside the desk's list.

Subagent reads are recorded as "not observed", unless the event stream carries subagent tool steps; then the receipt gives their count. Probe P09 checks whether it does.

For anyone deciding whether a desk could ever be trusted near confidential material, this is the first question to ask. The line is a count, not a guarantee.

## 8. If the product takes over the roles

A future build, or a future model, may separate preparing and checking on its own. If it does, the agent files and step-by-step skills here are the parts I expect to delete.

What carries over is the rest:

- the rules, such as which states an agent may set and which cells only a person changes;
- the fixtures and the answer keys;
- `accept.py` and the stop checks;
- declaring a batch before it runs.

A desk's fixture and key can be run under whatever the product offers, and the receipts compared from one build of it to the next. That comparison is the test of the bet. If the bet is right, the skills shrink across builds while the fixtures, keys and checks stay as they are. If it is wrong, the checks will need rewriting as often as the skills.

## 9. Limits and open questions

- One model throughout. A clean context is not a different reviewer.
- Small N. I start and check every run myself.
- Synthetic cases only. Real evidence is messier than the conventions the checks read, and a file outside the conventions is invisible to them.
- The verdict never rests on the gate alone. `accept.py` scores every run outside the agent, and probes P14 and P15 record the timeout and crash paths on each build.
- Open: how much of the role separation one run can enforce, and how much needs separate processes. Probes P04 and P05 decide this per build.
- Open: whether giving the checker less, only evidence IDs, costs it accuracy.
- Open: whether the skills shrink across model generations while the checks stay fixed.

## 10. Credit

None of the ideas here is new. Separating whoever prepares the work from whoever checks it, writing the acceptance test before the work, and keeping the answer key away from the candidate are all old practice. The repository names no vendor guidance.

The posts in this series credit their sources. Links are added here as each one is published.

Google Antigravity, Gemini, Google Docs, Google Sheets, Google Slides, and Google Drive are trademarks of Google LLC.
