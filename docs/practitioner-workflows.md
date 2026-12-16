# Practising with Excel, Word, PowerPoint, and Google Workspace sample files

<!-- disclaimer:start -->
Personal project by Avinash Saraswat, made on my own time and my own machine. It runs in Google Antigravity™, the publicly available agentic development platform. Antigravity is my employer's product: I work at Google Cloud on AI infrastructure. This repository is not a Google product and is not affiliated with, endorsed by or supported by Google. Views are my own.
<!-- disclaimer:end -->

This page is for controllers, audit managers, remediation leads and strategy operators who want to see how a checked folder works before writing any Python. Every step uses the synthetic sample files that ship in this repository. An agent drafts, a Python script checks the draft against the sample files, and a person makes the decisions the script leaves open.

Synthetic data only. Never run these workflows on real supervisory findings, customer records, or non-public financial data on a service your institution has not approved, because real findings and customer records are confidential supervisory information.

Some steps depend on the Antigravity desktop app or on its hooks. Each of those carries one of two marks from [compatibility.md](compatibility.md). `not yet confirmed` means no recorded build has shown the behaviour. **check on your build** marks app behaviour with no recorded probe. The Python scripts run offline in your own terminal and carry no mark.

## What the checked folder holds

1. A tie-out script recomputes account totals in `Decimal`, quarterly growth rates, `[EV-##]` citations and UTC event order from the sample files. You can run it yourself at any time with `tools/verify.py`. A stop hook is meant to run it when the agent tries to finish, and to send the agent back up to three times. That is `not yet confirmed` (probe P03).
2. Two sample documents disagree on purpose, such as a `$500` fee cap in the Word policy and a `$1,000` cap in the close plan. The script reports that break for a person, and one `#8hex` line in `rulings.md` records the decision. The line is typed text, and nothing in it proves who typed it.
3. Gate scripts are written to refuse an agent's attempt to change a source file, mark a milestone `closed`, set an equity rating or fill an approval block. The offline hook cases test the scripts. That a refusal holds during a live run is `not yet confirmed`. Whether the app runs a workspace plugin's hooks at all is **check on your build** (probe P12).
4. `tools/art.py pack` writes the folder as one `.artifact.html` file that a reviewer opens in a browser. It holds the workpaper, the file fingerprints, the check rows and the ruling status.

## 1. Excel, Word, and PowerPoint sample files

`recon-desk` ships an invented quarterly close. Staging it writes one `.xlsx` sub-ledger and three `.csv` statements. It also writes a `.docx` fee policy and a `.pptx` close deck with speaker notes. [../lib/office.py](../lib/office.py) reads the cells, paragraphs, slide text and speaker notes with the Python standard library.

![Desktop Office workflow for Excel, Word, and PowerPoint sample files](figures/fig8-office-excel-word-workflow.png)

1. Stage the sample close outside this clone. The command writes the synthetic files into `~/kwh-recon/ws`.

   ```sh
   python3 -I tools/dropin.py recon-desk --out ~/kwh-recon
   ```

2. Open `~/kwh-recon/ws` in the Google Antigravity desktop app. That the app lists the desk's plugin and its three hooks is **check on your build**. The gate is written to refuse any agent write to the sample spreadsheet, statements, policy or deck. That it does so in the app is `not yet confirmed`.
3. Start in Planning mode, read the implementation plan, add one inline comment and choose Proceed. Each of those app steps is **check on your build**. The helper agents are given only the `view_file` and `list_dir` tools. Whether that stops them changing the folder is `not yet confirmed` (probe P04).
4. Run the tie-out in your terminal. It fails until the workpaper is complete. Check `T3` keeps offsetting breaks on separate accounts, and `T4` looks for the caveat in the sample deck's speaker notes. Check `T5` expects the fee-policy conflict in the queue as `BRK-FEES-303 #ce4130f5`.

   ```sh
   python3 -I tools/verify.py ~/kwh-recon/ws
   ```

5. Play the Controller. Type the ruling line in `workpaper/rulings.md`, fill `Controller sign-off` after the second session passes, and pack the folder into one `.artifact.html` file.

`recipes/05-financial-tieout` practises the same steps on a synthetic filing. Its script catches a nine-month figure placed in a third-quarter row (`FIN-PERIOD`).

## 2. Google Docs, Google Sheets, Google Slides, and Google Drive

Nothing in this repository connects to Google Workspace. The sample files in `07-multisession-itops` stand in for files a person has exported by hand. `evidence/EV-01-sla-policy.md` and `evidence/EV-02-monthly-report.md` take the place of two Google Docs, and `data/incidents.csv` takes the place of a Google Sheets tab.

![Google Workspace workflow with manually exported sample files](figures/fig9-cloud-docs-sheets-slides-workflow.png)

1. Stage the sample folder with `python3 -I tools/dropin.py 07-multisession-itops --out ~/kwh-itops`. To practise the export as well, paste the sample `incidents.csv` rows into a blank Google Sheet. Download that tab as CSV by hand and compare it with the staged file.
2. Open `~/kwh-itops/ws` in the app. The gate is written to refuse agent edits to `evidence/` and `data/`. That it does so in the app is `not yet confirmed`.
3. Ask for the readout. The skill has a scanner agent read the sample files and the lead write `pack/readout.md` with `[EV-##]` citations. A second agent then checks the claims in a fresh context. Whether the app dispatches and lists each agent is **check on your build**.
4. Run `python3 -I tools/verify.py ~/kwh-itops/ws`. Once only the human rulings remain open, the script pins a SHA-256 hash of each input in `checkpoint.json` and pauses. Change one row of the sample CSV and run it again. The check fails with `LEDGER-DRIFT` and names the file.
5. Type your rulings in `pack/rulings.md` and fill `## Sign-off`. If you want the finished text in a Google Doc, copy it there yourself, by hand. No script or agent in this repository writes to Google Drive.

## 3. Four sample jobs to try in a week

Stage any template with `python3 -I tools/dropin.py <template> --out ~/kwh-practice`, and work on the sample files it writes.

![Four sample jobs to practise in a week](figures/fig10-personal-workflow-insertion.png)

| Sample job | Templates | Synthetic sample files in the folder | What the script checks |
|---|---|---|---|
| **Morning priority sweep** | `02-readonly-standup`, `08-fleet-assurance` | `Action-Board.md`, `Projects/` and `_Log.md`; scheduled-run logs in `telemetry/` | `RO-GATE` is written to refuse every agent write in the standup folder, and that it holds in the app is `not yet confirmed`. `tools/verify.py` reports any file that changed. The fleet check names runs that exited `0` with no output |
| **Pre-meeting brief or financial note** | `03-claim-tieout`, `04-adversarial-critic`, `05-financial-tieout` | `brief.md` with `evidence/`, `memo.md` with `sources.md`, `valuation-note.md` with `filings/` | `[EV-##]` citations, `Decimal` margins, period labels, and leftover `[TBD]` placeholders |
| **Recurring close, audit, or remediation pack** | `recon-desk`, `finding-desk`, `control-test-desk`, `07-multisession-itops` | The sample close, the sample finding and its evidence, 25 sampled payments, or the sample incident export | Totals, dates, states and citations against the sample files, with open `#8hex` breaks left for a person |
| **Reviewer handoff** | `tools/art.py` (`pack`, `verify`, `diff`) | Any folder you staged above | Round 1 to Round 2 changes, evidence hashes and sign-off status. A pack with no OpenSSH signature reads `UNSIGNED` |

See [in-the-app.md](in-the-app.md) for opening a staged folder in the desktop app, [artifact-pack.md](artifact-pack.md) for browser review packets, and [personas-and-domains.md](personas-and-domains.md) for all sixteen practitioner roles.

Google Antigravity, Gemini, Google Docs, Google Sheets, Google Slides, and Google Drive are trademarks of Google LLC.
