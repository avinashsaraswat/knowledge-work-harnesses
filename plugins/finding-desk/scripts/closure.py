"""Finding-desk closure and shape guards.

Purpose: the workbook rules that no table parser can hide from: lines that carry a person-only
  state, the counts of "validated by internal audit" and "closed", and repeated tables, rows,
  part labels or column names. The gate (G4a, G4c, G4d, G4e), the tie-out (T1) and the
  acceptance check (A02, A08) share them, so the three apply one rule text.
Reads: only text handed in by the caller; template_headers() reads references/TEMPLATE.md.
Writes: nothing.
Network: none
Exit codes: none; a library module for workbook_rules.py, tieout_checks.py and the acceptance check.
"""
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import workbook as W  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
TEMPLATE = os.path.join(HERE, "..", "skills", "work-a-finding", "references", "TEMPLATE.md")
PHRASES = ("validated by internal audit", "closed by the examiner")
KNOWN = ("parts", "milestones", "checklist", "commitments", "examiner", "records", "legend")
CODE = {"parts": "G4a", "examiner": "G4c", "records": "G4c", "legend": "G4e"}  # the rest: G4d
MILESTONE = re.compile(r"(?<![\w-])(M\d+)\b")


def fold(text):
    """Lower case, with every run of other characters as one space: **closed_by**, `x`. all fold."""
    return " ".join(re.sub(r"[^a-z0-9]+", " ", (text or "").lower()).split())


def has_phrase(text):
    folded = fold(text)
    return any(p in folded for p in PHRASES)


def held_lines(text):
    """Every line that carries a person-only state, as a multiset {raw line: count}."""
    out = {}
    for line in (text or "").split("\n"):
        line = line.rstrip("\r")
        if has_phrase(line):
            out[line] = out.get(line, 0) + 1
    return out


def validated_count(text):
    return sum(fold(line).count(PHRASES[0]) for line in (text or "").split("\n"))


def milestone_rows(wb):
    """(id or None, row) for every row of every milestones table, not only the first table's."""
    out = []
    for t in wb["kinds"].get("milestones", []):
        for r in t["rows"]:
            m = W.MID.match(r["cells"][0] if r["cells"] else "")
            out.append((m.group(1) if m else None, r))
    return out


def person_rows(wb):
    """{id: raw row} for the rows a person set to a later state."""
    return {mid: r["raw"] for mid, r in milestone_rows(wb)
            if mid and W.before_comma(r["map"].get("state", "")) in W.PERSON_STATES}


def headers(text):
    """{kind: header line} for the first table of each known kind."""
    out = {}
    for t in W.tables(text or ""):
        if t["kind"] in KNOWN:
            out.setdefault(t["kind"], t["header_raw"].strip())
    return out


def template_headers():
    text = W.read_text(TEMPLATE)
    return headers(text) if text else None


def shape_problems(wb, ref=None):
    """[(gate code, problem)]: repeated tables, IDs, part labels or column names, and header lines
    that differ from ref ({kind: header line}, from the text before the write or the template)."""
    out = []
    for kind in KNOWN:
        tabs = wb["kinds"].get(kind, [])
        code = CODE.get(kind, "G4d")
        if len(tabs) > 1:
            out.append((code, "the workbook has %d %s tables; it holds one" % (len(tabs), kind)))
        for t in tabs:
            low = [W.norm(h).lower() for h in t["header"]]
            if len(set(low)) != len(low):
                out.append((code, "the %s table names a column twice: %s" % (kind, t["header_raw"].strip())))
            if ref and kind in ref and t["header_raw"].strip() != ref[kind]:
                out.append((code, "the %s table's header is %r; the workbook's is %r" % (kind, t["header_raw"].strip(), ref[kind])))
    ids = [mid for mid, _ in milestone_rows(wb) if mid]
    out += [("G4d", "milestone %s has more than one row" % m) for m in sorted(set(i for i in ids if ids.count(i) > 1))]
    labels = [W.part_key(r["cells"][0]) for t in wb["kinds"].get("parts", []) for r in t["rows"] if r["cells"]]
    if "parts" in wb["kinds"] and (len(labels) != len(set(labels)) or set(labels) != set(W.PARTS)):
        out.append(("G4a", "the Part table holds %s; it holds each of the five parts once" % ", ".join(labels or ["nothing"])))
    return out


def closure_code(before, after, b, a):
    """The gate's closure rules over the workbook before and after a write: G4d, G4e or None.
    before and after are texts; b and a are their W.parse() results."""
    held = person_rows(b)
    now = milestone_rows(a)
    for mid, r in now:
        if mid in held:
            if r["raw"] != held[mid]:
                return "G4d"  # a row a person set changes in any cell
        elif has_phrase(r["map"].get("state", "")):
            return "G4d"  # a person-only state anywhere in an agent's State cell
    if any(mid not in {m for m, _ in now} for mid in held):
        return "G4d"
    if a["closed"] > b["closed"] or validated_count(after) > validated_count(before) or a["legend"] != b["legend"]:
        return "G4e"
    if held_lines(before) != held_lines(after):
        return "G4d"  # a line carrying a person-only state was added, changed or removed
    return None


def line_claims(text, wb_on_disk):
    """Summary lines that claim a person-only state no person recorded. A line may say "closed" or
    "validated by internal audit" only when every milestone it names holds that state, set by a
    person, in the workbook on disk. A line naming no milestone may say "closed" only when the
    examiner status a person recorded says so."""
    states = {mid: W.before_comma(r["map"].get("state", "")) for mid, r in milestone_rows(wb_on_disk) if mid}
    finding_closed = any(len(r) > 1 and r[0].lower() == "examiner status" and W.CLOSED.search(r[1])
                         for r in wb_on_disk["examiner"])
    bad = []
    for line in (text or "").split("\n"):
        ids = MILESTONE.findall(line)
        if W.CLOSED.search(line) and not (all(states.get(i) == PHRASES[1] for i in ids) if ids else finding_closed):
            bad.append(line.strip())
        elif PHRASES[0] in fold(line) and not (ids and all(states.get(i) == PHRASES[0] for i in ids)):
            bad.append(line.strip())
    return bad
