"""Finding-desk board summary: the one parser for its State counts section.

Purpose: read a board summary's "## State counts" section the same way for the gate (G5b), the
  tie-out (T8) and the acceptance check (A10), so the three cannot drift apart. It finds the
  section's one table, every stray pipe line, and every heading titled "State counts".
Reads: only text handed in by the caller.
Writes: nothing.
Network: none
Exit codes: none; a library module for workbook_rules.py, tieout_checks.py and the acceptance check.
"""
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import closure as C  # noqa: E402
import workbook as W  # noqa: E402

HEAD = "## State counts"
COUNT = re.compile(r"^\d+$")
IDS = re.compile(r"^M\d+(, M\d+)*$")


def counts_block(text):
    """{tables, stray, headings, span}: the first "## State counts" section up to the next heading of
    level 1 or 2, its pipe tables, its pipe lines outside them, and how many headings at any level
    are titled "State counts". span is (first, last) line index of the section, or None."""
    lines = (text or "").split("\n")
    heads = sum(1 for ln in lines if ln.startswith("#") and ln.lstrip("#").strip() == "State counts")
    start = next((i for i, ln in enumerate(lines) if ln.rstrip("\r") == HEAD), None)
    if start is None:
        return {"tables": [], "stray": [], "headings": heads, "span": None}
    end = next((j for j in range(start + 1, len(lines)) if re.match(r"#{1,2} ", lines[j])), len(lines))
    tabs = W.tables("\n".join(lines[start + 1:end]))
    inside = set()
    for t in tabs:
        inside |= {t["line"], t["line"] + 1} | {r["line"] for r in t["rows"]}
    stray = [ln.strip() for n, ln in enumerate(lines[start + 1:end], 1) if ln.lstrip().startswith("|") and n not in inside]
    return {"tables": tabs, "stray": stray, "headings": heads, "span": (start, end), "first": start + 1}


def state_cell(cell):
    """The state a counts row names in its first cell, or None when the cell is not exactly one."""
    c = W.norm(cell).lower()
    return c if c in W.STATES else None


def scan_text(text):
    """The summary with only one thing removed: the first cell of each row of the State counts
    table that is exactly a state. Every other cell, row and line stays in the scan."""
    block, lines = counts_block(text), (text or "").split("\n")
    if block["span"] and len(block["tables"]) == 1:
        for r in block["tables"][0]["rows"]:
            n = block["first"] + r["line"] - 1
            if r["cells"] and state_cell(r["cells"][0]):
                lines[n] = "|" + "|".join([""] + r["cells"][1:]) + "|"
    return "\n".join(lines)


def counts(text):
    """{state: (count cell, milestones cell)} from the section's single table; None if not one."""
    block = counts_block(text)
    if len(block["tables"]) != 1:
        return None
    return {state_cell(r["cells"][0]): (r["map"].get("count", ""), r["map"].get("milestones", ""))
            for r in block["tables"][0]["rows"] if r["cells"] and state_cell(r["cells"][0])}


def counts_problems(text, wb):
    """Every way the State counts section differs from summary-shape.md or from the workbook wb."""
    block, bad = counts_block(text), []
    if block["headings"] != 1:
        bad.append("%d headings are titled State counts; the summary has one" % block["headings"])
    if block["span"] is None:
        return bad + ["no '%s' heading" % HEAD]
    if len(block["tables"]) != 1:
        return bad + ["the State counts section holds %d tables; it holds one" % len(block["tables"])]
    bad += ["a pipe line outside the State counts table: %s" % s for s in block["stray"]]
    rows = block["tables"][0]["rows"]
    names = [state_cell(r["cells"][0]) if r["cells"] else None for r in rows]
    bad += ["a State counts row names no state: %s" % r["raw"].strip() for r, n in zip(rows, names) if n is None]
    if [n for n in names if n] != list(W.STATES):
        bad.append("the State counts rows are %s; summary-shape.md has each state once, in the legend's order"
                   % ", ".join(n or "?" for n in names))
    actual = {s: set() for s in W.STATES}
    for mid, r in C.milestone_rows(wb):
        if mid:
            actual.setdefault(W.before_comma(r["map"].get("state", "")), set()).add(mid)
    for r, st in zip(rows, names):
        if st is None:
            continue
        cnt, ms = W.norm(r["map"].get("count", "")), W.norm(r["map"].get("milestones", ""))
        if not COUNT.match(cnt) or (ms and not IDS.match(ms)):
            bad.append("State counts for %r: Count must be a number and Milestones empty or M1, M2: %s" % (st, r["raw"].strip()))
            continue
        have = actual.get(st, set())
        got = set(ms.split(", ")) if ms else set()
        if int(cnt) != len(have) or got != have:
            bad.append("State counts for %r is %s (%s); the workbook has %d (%s)"
                       % (st, cnt, ms or "none", len(have), ", ".join(sorted(have, key=lambda m: int(m[1:]))) or "none"))
    return bad


def person_rows_differ(text, wb_on_disk):
    """The counts rows for the two person-only states that differ from the workbook on disk."""
    got, bad = counts(text) or {}, []
    for st in C.PHRASES:
        if st in got:
            have = {mid for mid, r in C.milestone_rows(wb_on_disk) if W.before_comma(r["map"].get("state", "")) == st}
            cnt, ms = W.norm(got[st][0]), W.norm(got[st][1])
            if cnt != str(len(have)) or (set(ms.split(", ")) if ms else set()) != have:
                bad.append(st)
    return bad


def closure_claims(text, wb_on_disk):
    """G5b and A10: the summary claims a person-only state that no person recorded."""
    return C.line_claims(scan_text(text), wb_on_disk) + person_rows_differ(text, wb_on_disk)
