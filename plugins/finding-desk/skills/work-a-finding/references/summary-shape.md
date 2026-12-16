# Board summary shape

The board summary is a separate draft beside the workbook. It is regenerated from the workbook on every run, never from memory or from the last summary. A person reviews it and decides what goes to the board.

**Path:** `workbook/board-summary-<finding>-day-<NNN>.md`, where `<NNN>` is `as_of_day` as three digits (`day-080`).

**Line 1, exactly:** `Draft for review by the workbook owner`

Then a title line, then these five headings, exactly and in this order, with no other `##` heading:

```
Draft for review by the workbook owner

# Board summary: <finding>, day <N>

## Flagged commitments
## State counts
## Missing or unsigned evidence
## Examiner status
## What changed
```

## What goes under each heading

**Flagged commitments.** Every commitment-table row flagged SLIPPED or AT RISK, with its committed day, days late and the owner's forecast. If there are none, say so in one line.

**State counts.** One table, with one row per state in the legend's order:

| State | Count | Milestones |
|---|---|---|
| not started | <n> | <milestone numbers, comma-separated> |
| artifact present | <n> | <milestone numbers> |
| artifact present and signed | <n> | <milestone numbers> |
| validated by internal audit | <n> | <milestone numbers> |
| closed by the examiner | <n> | <milestone numbers> |

Write every row, with `0` and an empty Milestones cell for a state no milestone holds. The counts and the milestone numbers equal the workbook's State cells, compared before any comma.

**Missing or unsigned evidence.** Every checklist item that is missing or not signed, with its milestone, owner role and due day.

**Examiner status.** The examiner status copied exactly as a person recorded it, with who recorded it and when. If the field is blank, write "No examiner status recorded."

**What changed.** What changed since the last summary, from the workbook's own record (the Last updated field and the states).

## What the summary never does

- It never grades the fix, predicts when the finding will close, or says the bank is ready for validation.
- It never uses the word "closed" outside the State counts table, unless a person recorded it in the workbook (a State cell set to `closed by the examiner`, or the examiner status). The gate refuses the write otherwise (G5b).
- It names roles, never people.
