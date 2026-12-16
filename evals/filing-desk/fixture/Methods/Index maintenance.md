---
type: method
status: solid
updated: 2026-06-14
tags: [index, maintenance, vault]
synthetic: true
---

# Index maintenance

Each section's index is a table, one row per note. It is the contract between the folder and whoever reads it. If the folder and the index disagree, the index is wrong and gets fixed first.

## The row

| Column | Holds |
|---|---|
| Note | The link, `[[Title]]`, nothing else |
| What it holds | One line, under twenty words, written for someone deciding whether to open it |
| Evidence | Patterns index only. The letter from the note's header |
| Status | The note's status field, copied |
| Updated | The note's updated field, copied |

## Rules

- A note is added to its index the same day it is created. The [[Filing routine]] has this as a step so it does not depend on memory.
- A note that is merged into another loses its row. The surviving note's row is updated.
- Rows are in alphabetical order by title, except the Sources index, which is by date, newest first.
- The index note carries no commentary. Commentary goes in the notes.

## The weekly check

Part of the [[Weekly review routine]]. For each section, list the folder and compare with the index. Any file without a row, or row without a file, is fixed on the spot. The check takes under five minutes and has caught something about one week in four.

## Related

- [[Note conventions]]
