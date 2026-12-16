# Contributing

In v0.x this repository takes issues only, so that it keeps a single author.

## Open an issue

There are two issue templates.

- **A check is wrong.** A gate, tie-out or acceptance check passed or failed when it should not have. Give the desk, the scenario, what you saw and your receipt as text.
- **Propose a job.** A job that could become a desk. Give the job and who does it every week. Then give the rule that must hold, how a script could tell, a synthetic fixture idea and what the check cannot see.

Use synthetic files only. Never paste real client material, bank data or anything confidential into an issue.

## Pull requests

I close outside pull requests with this note:

> Thank you for this. In v0.x the repository takes issues only, so that every file has a single author. I am closing the pull request without merging it. If it fixes a check, please open an issue with the scenario and your receipt, and I will work from that.

At v1.0 I will decide whether to accept fixture-only contributions.

## How a desk gets added

A proposal becomes a desk through the steps in `template/DESK-CHECKLIST.md`. A new desk starts as `unmeasured`. It has a row in the README desks table from the start, with no number. It gets a number only after a declared batch on frozen hashes.
