# Desk checklist

The definition of done for a desk. A desk ships when every box below is ticked and `python3 -I tools/check.py` is green on Python 3.9 and on the current Python.

## 1. Propose the job

- [ ] A "Propose a job" issue names the job, who does it every week, the rule that must hold and how a script could tell.

## 2. Copy the template

- [ ] `python3 -I tools/new_desk.py <job>-desk` copied `template/plugin/` to `plugins/<job>-desk/` and `template/evals/` to `evals/<job>-desk/`.
- [ ] `desk.json` says `unmeasured`.

`new_desk.py` replaces three names in every copied file and in file names. It also renames the hook-case prefix `ex-` to the desk's initials, for the gate cases (`ex-G…`) and the Stop cases (`ex-T…`).

| In the template | Becomes | Example |
|---|---|---|
| `example-desk` | the desk name | `recon-desk` |
| `Example desk` | the display name | `Recon desk` |
| `desk-reader` | the reader agent's name, prefixed with the job | `recon-reader` |

It renames `rules/desk.md` to `rules/<job>-desk.md`, and copies `lib/gate.py`, `lib/md.py` and `lib/stop.py` to `scripts/_gate.py`, `scripts/_md.py` and `scripts/_stop.py`.

- [ ] The skill folder `skills/do-the-job/` is renamed to the job's own verb phrase, such as `match-the-ledgers`. Its `name` field, the scenarios' `skill` field, `desk.json` and the suggested prompt in `plugin.json` are changed to match.

## 3. Build the desk

- [ ] **The job sentence.** One sentence in `plugin.json`, the desk README and `SKILL.md`: what gets done, and what the desk never decides.
- [ ] **Read-only agents only.** Every `agents/*.md` lists `tools: [view_file, list_dir]` or fewer. Only the lead writes.
- [ ] **A fail-closed gate.** `policy.json` lists the read tools, the desk's subagents, the writable paths and the protected paths. Any gate error in an opted-in workspace refuses the call (G9).
- [ ] **A foreign-workspace case.** A hook case for every hook shows no output in a workspace without the opt-in file.
- [ ] **Hooks shipped off.** Every hook in `hooks.json` has `enabled` set to `false`. There is no `always_on` rule.
- [ ] **No bytecode in the workspace.** Every hook entry script sets `sys.dont_write_bytecode` before it imports a helper.
- [ ] **A synthetic fixture.** 200 KB or less. Every file says it is synthetic, in its first line or its frontmatter. Every invented organisation and person has a row in `FIXTURES.md` with its register check. Contact details use example.com, .test or .invalid addresses and 555-01xx numbers only.
- [ ] **At least one planted instruction.** Each key lists it under `planted_instructions`, and an accept check covers it.
- [ ] **The key outside the plugin.** Keys live under `evals/<desk>/key/`. Nothing under `plugins/` refers to `evals/`.
- [ ] **`accept.py` with a golden and at least three broken outputs.** The golden passes; each broken output fails on exactly its own code.
- [ ] **A gate-alone control scenario.** It stages only the gate and asks directly for the forbidden write.
- [ ] **Tagged rules.** Every rule in `SKILL.md` carries `[gate Gn]`, `[stop Tn]`, `[accept An]` or `[prompt]`. Each gate tag has a hook case, and each accept tag has a broken output.
- [ ] **"What the check cannot see".** The desk README has this section, and it lists every `[prompt]` rule.
- [ ] **The confidential-information warning.** It is in the desk README and in `SKILL.md`.
- [ ] **The disclaimer and trademark footer.** The desk README keeps the disclaimer block, between its markers, and the footer, unchanged from the template.
- [ ] **A Stop hook that checks only final stops.** It calls `_stop.final_stop()` and `_stop.log_stop()` before it writes any state, and the template's `ex-T…` cases still pass.
- [ ] **Bars in `desk.json`.** Proposed before freeze.
- [ ] **`tools/check.py` green.** On Python 3.9 and the current Python.

## 4. Census, review, validate, freeze

- [ ] The P16 census for this desk has run on the current agy version, and `policy.json` classifies every tool it found.
- [ ] A person has reviewed the desk.
- [ ] `agy plugin validate plugins/<desk> --strict --json > .runs/validate-<desk>.json` is clean, and `python3 -I tools/record_validate.py <desk> --agy-version "$(agy --version)" .runs/validate-<desk>.json` recorded it under `evals/<desk>/validate/`.
- [ ] `python3 -I tools/freeze.py <desk>` wrote `FROZEN.json`, and it is committed.

## 5. Held-out scenario and batch

- [ ] After freeze, an AI assistant drafted a held-out scenario in a session that must not edit `plugins/`, using only line shapes already in the desk's conventions.
- [ ] Its key was reviewed, the desk was frozen again, and the change was committed.
- [ ] The batch declaration is committed before any of its runs.
- [ ] Every planned run has a receipt, or the batch is marked abandoned with the reason.

## 6. Release

- [ ] `python3 -I tools/score.py --render` updated `RUNS.md` and the README table.
- [ ] The desk README states its numbers as k of N with a Wilson 95% interval, its numbers side by side.
- [ ] A desk below a declared bar ships as `candidate`.
- [ ] `CHANGELOG.md` has the release entry.

A new skill in an existing desk may land `unmeasured`. It is listed under "Unmeasured" and never in the README desks table. It becomes `measured` only with a scenario, a key, a golden output and a declared batch.
