"""Control-test desk workpaper parser.

Purpose: read the test plan's sample and attributes, and a control-test workpaper's tables, rows
  and the tester's sections, so the gate, the tie-out and the acceptance check read one text one way.
Reads: only text a caller hands in; read_text() reads the one file a caller names.
Writes: nothing.
Network: none
Exit codes: none; a library module for guard.py, control_rules.py, tieout_checks.py and new_job.py.
"""
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import _md  # noqa: E402

MARKER = "Draft for the tester's review"
VALUES = ("pass", "exception", "n/a")
DISPOSITIONS = ("pass", "exception", "population error")
SECTIONS = {"tests": "test results", "summary": "results summary", "exceptions": "exceptions",
            "population": "population errors", "observations": "other observations",
            "disagreements": "disagreements between testers and reperformer",
            "outside": "instructions found in outside text"}
SUMMARY = {"sample items": "tests", "exceptions": "exception", "population errors": "population error",
           "other observations": "observations"}
REPORT_HEADINGS = ("What changed", "Agents dispatched", "Disagreements between testers and reperformer",
                   "Instructions found in outside text", "Could not verify")
PATH = re.compile(r"`([^`\n]+)`")
NONE_LINE = re.compile(r"(?im)^\s*\|?\s*none\.?\s*(?:\|.*)?$")
ATTR = re.compile(r"\bA(\d{1,2})\b")
ATTR_COL = re.compile(r"^a(\d{1,2})\b")
PERSON = re.compile(r"^(conclusion|deficiency)\b")


def read_text(path):
    try:
        with open(path, "rb") as fh:
            return fh.read().decode("utf-8", "replace")
    except OSError:
        return None


def lines_of(text):
    return (text or "").lstrip("﻿").replace("\r\n", "\n").replace("\r", "\n").split("\n")


def first_line(text):
    return lines_of(text)[0]


def norm_heading(name):
    s = re.sub(r"^\d+[.)]?\s+", "", (name or "").strip())
    s = re.sub(r"\s*\(for the tester\)\s*$", "", s, flags=re.I)
    return " ".join(s.split()).lower()


def clean(cell):
    return " ".join((cell or "").replace("`", "").replace("*", "").split()).lower()


def is_blank(cell):
    c = clean(cell).rstrip(".")
    return c in ("", "none", "-", "—") or (c.startswith("[") and c.endswith("]"))


def person_ranges(text):
    """(key, first line index, end index) for each Conclusion or Deficiency heading block."""
    lines, found, out = lines_of(text), _md.headings(text or ""), []
    for k, (level, name, n) in enumerate(found):
        m = PERSON.match(norm_heading(name))
        if m:
            stop = next((m2 for lv, _, m2 in found[k + 1:] if lv <= level), len(lines) + 1)
            out.append((m.group(1), n - 1, stop - 1))
    return out


def person_blocks(text):
    """[[key, block text]] for the tester's sections, heading line included, in file order."""
    lines = lines_of(text)
    return [[key, "\n".join(lines[a:b]).rstrip()] for key, a, b in person_ranges(text)]


def outside_person(text):
    lines, drop = lines_of(text), set()
    for _, a, b in person_ranges(text):
        drop.update(range(a, b))
    return "\n".join(line for i, line in enumerate(lines) if i not in drop)


def conclusions(text, skip_person=True, control=None, quoted=""):
    """How many lines of text state a conclusion on the control (guard.py), outside the tester's
    sections unless skip_person is False. quoted is the plan, whose own words the desk may copy."""
    import guard  # imported here: guard.py imports this module
    return guard.count(outside_person(text) if skip_person else (text or ""), control, quoted)


def records(table):
    """Rows of a table as {lower-case header: cell}, leaving out blank, placeholder and None rows."""
    if not table:
        return []
    head = [clean(h) for h in table["header"]]
    out = []
    for row in table["rows"]:
        if row and not is_blank(row[0]):
            rec = {h: (row[i].strip() if i < len(row) else "") for i, h in enumerate(head)}
            rec["_raw"] = " | ".join(row)
            out.append(rec)
    return out


def col(rec, *prefixes):
    return next((v for p in prefixes for k, v in rec.items() if k.startswith(p)), "")


def paths(cell):
    return [p.strip() for p in PATH.findall(cell or "") if p.strip()]


def table_for(tables, name):
    return next((t for t in tables if norm_heading(t["heading"]) == name), None)


def attr_codes(table):
    """A1, A2, ... in the order of the table's attribute columns."""
    out = []
    for h in (table or {}).get("header", []):
        m = ATTR_COL.match(clean(h))
        if m:
            out.append("A" + m.group(1))
    return out


def expected_disposition(vals):
    """The Disposition the attribute values imply, or None when no rule allows them."""
    if not vals or any(v not in VALUES for v in vals):
        return None
    if all(v == "n/a" for v in vals):
        return "population error"
    if "n/a" in vals:
        return None
    return "exception" if "exception" in vals else "pass"


def parse(text):
    """Everything the checks read from one workpaper."""
    tables = _md.tables(text or "")
    found = {key: table_for(tables, name) for key, name in SECTIONS.items()}
    codes, tests = attr_codes(found["tests"]), []
    for rec in records(found["tests"]):
        vals = [v for k, v in rec.items() if ATTR_COL.match(k)]
        tests.append({"item": clean(col(rec, "item")).upper(), "disposition": clean(col(rec, "disposition", "result")),
                      "attrs": dict(zip(codes, [clean(v) for v in vals])),
                      "evidence": paths(col(rec, "evidence")), "raw": rec["_raw"]})

    def rows(key):
        return [{"item": clean(col(r, "item")).upper(), "attribute": col(r, "attribute"),
                 "evidence": paths(col(r, "evidence")), "raw": r["_raw"]} for r in records(found[key])]
    summary = {}
    for rec in records(found["summary"]):
        vals = [v for k, v in rec.items() if k != "_raw"]
        if len(vals) >= 2:
            summary[clean(vals[0])] = clean(vals[1])
    return {"marker": first_line(text), "found": {k: v is not None for k, v in found.items()}, "codes": codes,
            "tests": tests, "exceptions": rows("exceptions"), "population": rows("population"),
            "observations": records(found["observations"]), "disagreements": rows("disagreements"),
            "outside": records(found["outside"]), "summary": summary, "person": person_blocks(text)}


def named_attrs(cell, names):
    """The attribute codes a cell names, by code (A2) or by the plan's attribute name."""
    out = {"A" + n for n in ATTR.findall(cell or "")}
    low = clean(cell)
    out |= {"A%d" % (i + 1) for i, name in enumerate(names) if name and name in low}
    return out


def _plan_table(text, start):
    return next((t for t in _md.tables(text or "") if norm_heading(t["heading"]).startswith(start)), None)


def plan_sample(text):
    """The item IDs in the plan's Sample table (its Item or <thing> ID column), in plan order."""
    table = _plan_table(text, "sample")
    head = [clean(h) for h in (table or {}).get("header", [])]
    key = next((h for h in head if h == "item" or h.startswith("item ") or h.endswith(" id") or h == "id"), None)
    return [clean(r[key]).upper() for r in records(table) if key and not is_blank(r.get(key))]


def plan_attributes(text):
    """The plain names in the plan's Attributes table, in order; [] when the plan has none."""
    return [clean(col(r, "attribute", "name")) for r in records(_plan_table(text, "attributes"))]
