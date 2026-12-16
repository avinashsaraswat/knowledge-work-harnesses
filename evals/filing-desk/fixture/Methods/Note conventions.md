---
type: method
status: solid
updated: 2026-08-19
tags: [conventions, vault]
synthetic: true
---

# Note conventions

Every note in this vault is plain Markdown with a short YAML header. The header is what the index notes and the link checker read, so it stays small and the fields stay fixed.

## Header fields

- `type`: one of `pattern`, `case`, `source`, `method`, `index`, `report`. An index is a section's `00 - <Section> Index.md`. A report is a document that arrived from outside and has not been filed yet. Reports live in `Inbox/` only.
- `status`: `draft` (I would not quote it), `working` (I quote it with a caveat), `solid` (I quote it as is).
- `evidence`: pattern notes only. A letter from the [[Evidence grading scale]].
- `updated`: the last date the body changed. Not the last date I opened it.
- `tags`: lower case, hyphenated, three to six of them.

## Sections

Each top-level folder has an index note named `00 - <Section> Index.md`. The index holds one table row per note: the link, one line on what the note holds, its status and its `updated` date. The index is the first thing anyone, person or agent, reads before working in a section. A note that is not in its index does not exist as far as the practice is concerned.

## Links

Links are `[[Note title]]` on first mention. The title is the filename without `.md`. I do not use aliases, so the link checker in `tools/linkcheck.py` can resolve every link against a filename. Before writing a link, look the filename up. A link that does not resolve is a defect, and the checker exits non-zero on any.

## What goes where

- A pattern is a claim that held across more than one library system. It lives in `Patterns/`.
- A case is one library system, anonymized under the [[Anonymization rules]]. It lives in `Cases/`.
- A source is an interview record, a set of visit notes, or notes from a talk or a panel. It lives in `Sources/`.
- A method is how the practice itself works. It lives in `Methods/`.

Nothing lives at the top level except the sections, `_Log.md`, `Inbox/` and the tooling.

## Related

- [[Filing routine]]
- [[Index maintenance]]
- [[Case note template]]
- [[Pattern note template]]
