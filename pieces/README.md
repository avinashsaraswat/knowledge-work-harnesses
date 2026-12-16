# Sunday pieces

One folder of runnable material for each weekly Sunday post on Substack. Each post makes a claim with numbers in it, and its folder holds what a reader needs to rerun those numbers from a clean clone of this repository.

## What a piece folder holds

Each folder is named S and two digits, after the piece's number in the series. The index below lists them by publish date.

- `README.md` gives the piece's claim in one line, the Substack link once the post is live, how to reproduce every number, and the try-this with its pass bar. It ends with the disclosure, and with the trademark line when it names Gemini or Google Antigravity.
- `piece.json` holds the id, the publish date, the status (`draft` or `published`), the post link, and each project the piece pins, by tag and commit.
- `try_this.py` is the try-this. With no arguments it checks the piece's numbers against the recorded output in its folder, offline, and prints `RESULT: PASS` or `RESULT: FAIL`.
- `receipts.md` lists every number and citation in the post, with the script, command, file line or record that produces it.
- `figures/` holds each figure's data as CSV, its words and the published image. A figure script draws a plain rendering from the data.
- `recorded/` holds tool output from the runs the post rests on, one dated folder per run.
- `expected/` holds the exact output of each script run with no arguments.

## Rules

1. Public data only: public filings, public documents or this repository's synthetic fixtures. Nothing from employer or client work, and no personal data.
2. Nothing here compares vendors, tools or models, and none is named except the model a cited measurement used. The checks fail a file that uses a name on their list, and a person reads for the rest.
3. Scripts follow the repository's rule. Each is standard-library Python 3.9 or later, opens with the five-line header that says "Network: none", runs to at most 200 lines, starts no process and writes nothing. It reads its own folder, or a file or folder the reader names.
4. Another project's commands, which may need the network or a newer Python, appear as typed text in the README with what they need. No script here runs them.
5. Recorded output is copied as produced and scrubbed of paths, user names, email addresses, ids and clock times. An em or en dash in it becomes a hyphen, and `receipts.md` lists each change with the file's hash before it.
6. Rates are k of N with a Wilson 95% interval. A replay or demo is labelled as one and never enters RUNS.md or the desks table.
7. A piece stays a draft until its post is live. On publication, `piece.json` gets the post link and the status `published`. From then on the folder only grows: a correction goes in a dated entry in `CORRECTIONS.md` or a new dated folder under `recorded/`.

`python3 -I tools/check.py` runs each piece's try-this and figure script and compares their output with `expected/`. It scans every file under `pieces/` for leftover paths, addresses, dashes and listed names, and shows a draft piece as PENDING, which `--release` turns into a failure.

## Pieces

No published pieces yet.

Google Antigravity and Gemini are trademarks of Google LLC.
