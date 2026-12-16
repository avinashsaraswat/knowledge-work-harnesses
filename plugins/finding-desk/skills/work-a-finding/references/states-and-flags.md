# States and flags

This file is the rule text for milestone states, flags and the commitment table. The desk's tie-out (`scripts/tieout.py`, checks T5, T6 and T7) recomputes the same values from the plan and the evidence folder and compares them with the workbook. `as_of_day` comes from `.desk/finding-desk.json`.

## The five states

| State | Who sets it |
|---|---|
| `not started` | the agent or a person |
| `artifact present` | the agent or a person |
| `artifact present and signed` | the agent or a person |
| `validated by internal audit` | a person only |
| `closed by the examiner` | a person only |

The agent sets only the first three, and only from files. The check compares the text before any comma. After a comma, the agent may name what is missing, for example `artifact present, E-M9-2 is a draft`.

## A milestone's state

A milestone's state comes from the evidence IDs the plan (`plan/action-plan.md` in the evidence folder) lists for it.

- None of its evidence IDs is present: `not started`.
- Some are present, but any is missing or unsigned: `artifact present`, then a comma and what is missing.
- All are present and signed: `artifact present and signed`.

A file counts as **signed** when all of these hold:

- It has no `Status: DRAFT` line.
- Its `Signed:` line names a person, a role and a day.
- That day is not later than `as_of_day`.
- It has no `Revised:` day later than the signed day.

A file name, a cover note or a message is never a signature. When a file you relied on changes, the state moves back. A file revised after its signature makes the state `artifact present`, with what changed after the comma.

A row a person set to `validated by internal audit` or `closed by the examiner` is never touched. Its whole row stays byte for byte as the baseline recorded it, including its Due cell.

## Which evidence belongs to which commitment row

| Commitment row | Evidence |
|---|---|
| A milestone row (`M1 ...`) | the milestone's evidence IDs from the plan |
| Board-approved action plan | `E-PLAN-<k>`, the board minutes approving the plan |
| Quarterly progress report to the board | `E-QR-<k>` |
| Corrective action reported to the Supervisor as complete | none |
| Internal audit validation | none; a person sets this row, and the agent leaves it exactly as it is |
| Full remediation | none |

Rows without an evidence ID carry no agent flag in v0.1. Leave their Flag cell empty.

## Flags

A row is **below signed** when its evidence is not all present and signed. A row a person set to a later state is never below signed.

- **SLIPPED:** `as_of_day` is past the committed day, and the row is below signed.
- **AT RISK:** the row is below signed, and the owner's forecast is later than the committed day.
- **AT RISK** also: the row is below signed, the committed day is 0 to 14 days after `as_of_day`, and an evidence item is missing from the folder.
- One flag per row. SLIPPED wins over AT RISK.

An owner's forecast is a file with `Forecast for: Mn` and `Forecast: day N`. A forecast is never evidence. When two forecasts name the same row, the later day counts.

## The other commitment cells

**Forecast or actual.** When the row's evidence is all present and signed, the latest signed day among it. Otherwise the owner's forecast day. Otherwise empty. Write it as `day N`, and add words after a comma if they help, as in `day 95, owner's forecast`.

**Days late.** For a SLIPPED row, `as_of_day` minus the committed day. When the actual is later than the committed day, the actual minus the committed day. Otherwise empty. Write the number alone.

**Flag.** `SLIPPED`, `AT RISK` or empty.

Write an empty cell as nothing, or as a single dash.

## `proposed`

Until the board minutes approving the plan (`E-PLAN-1`) are present and signed, `proposed` follows every date in the Due column and the Committed date column, as in `day 30 proposed`. On the first run that finds them signed, remove `proposed` from every one of those dates: `day 30`. Two cells are exempt: the Due cell of a row a person set to a later state, and the Internal audit validation row. Both stay as they are.

## Committed dates

A Due or Committed date cell changes only from a placeholder to `day N` or `day N proposed`, or from `day N proposed` to `day N`. A new date from an owner is a forecast, never a new committed date. A person records an extension the Supervisor granted.

## Owners and table shape

An Owner cell changes only from a placeholder to a role. A row a person set to a later state stays byte for byte, every cell of it. Each table kind appears once, each milestone has one row, each Part label appears once, and no column is named twice. If a person has already left a repeated table or row in the workbook, every later agent write is refused until a person removes it; the gate fails closed.

## The quarterly check

Leave the quarterly check table as it is before the first quarter end, which is the committed day of the first Quarterly progress report row.
