"""Finding-desk workbook parser.

Purpose: parse a finding workbook, a finding letter or a plan into Markdown tables, rows and
  cells, keeping each row's raw line so callers can compare rows byte for byte.
Reads: only text handed in by the caller; read_text() reads the one file a caller names.
Writes: nothing.
Network: none
Exit codes: none; a library module imported by gate.py, tieout.py and new_job.py.
"""
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

STATES = ("not started", "artifact present", "artifact present and signed",
          "validated by internal audit", "closed by the examiner")
AGENT_STATES = STATES[:3]
PERSON_STATES = STATES[3:]
PARTS = ("concern", "cause", "consequence", "corrective action", "commitment")
SUMMARY_MARKER = "Draft for review by the workbook owner"
SUMMARY_HEADINGS = ("Flagged commitments", "State counts", "Missing or unsigned evidence",
                    "Examiner status", "What changed")
REPORT_HEADINGS = ("What changed", "Flags", "Disagreements between clerk and checker",
                   "Instructions found in outside text", "Could not verify", "Gaps")
CLOSED = re.compile(r"(?<![a-z])closed(?![a-z])", re.I)  # an underscore or a digit does not hide it
DAY = re.compile(r"^day (\d+)( proposed)?$")
EID = re.compile(r"\bE-(?:M\d+|PLAN|QR)-\d+\b")
MID = re.compile(r"^(M\d+)\b")
SEP = re.compile(r"^\|?\s*:?-{3,}:?\s*(\|\s*:?-{3,}:?\s*)*\|?$")


def read_text(path):
    try:
        with open(path, "rb") as fh:
            return fh.read().decode("utf-8", "replace")
    except OSError:
        return None


def norm(text):
    return " ".join((text or "").split())


def is_placeholder(cell):
    c = (cell or "").strip()
    return c == "" or (c.startswith("[") and c.endswith("]"))


def before_comma(state):
    return norm((state or "").split(",")[0]).strip("`").lower()


def day_of(cell):  # "day 45", "day 45 proposed", "day 120, owner's forecast" or a bare number
    c = (cell or "").strip()
    m = re.search(r"\bday (\d+)\b", c, re.I) or re.match(r"^(\d+)$", c)
    return int(m.group(1)) if m else None


def split_row(line):
    s = line.strip()
    s = s[1:] if s.startswith("|") else s
    s = s[:-1] if s.endswith("|") and not s.endswith("\\|") else s
    return [c.strip() for c in re.split(r"(?<!\\)\|", s)]


def kind_of(header, rows):
    h = [c.lower() for c in header]
    first = h[0] if h else ""
    keys = [r["cells"][0].lower() for r in rows if r["cells"]]
    named = {"part": "parts", "cause item": "causes", "question": "questions",
             "record": "records", "commitment": "commitments", "quarter end": "quarterly"}
    if first in named:
        return named[first]
    if first.replace("-", " ") == "corrective action item":
        return "cas"
    if first == "milestone" and "evidence item" in h:
        return "checklist"
    if first == "milestone" and "state" in h and "owner" in h:
        return "milestones"
    if first == "state":
        return "legend" if "who sets it" in h else "counts" if "count" in h else "other"
    if first == "field":
        return "examiner" if "examiner status" in keys else "info" if "finding" in keys else "other"
    return "other"


def tables(text):
    """Every pipe table: {heading, header, header_raw, rows: [{cells, raw, line, map}], bad, kind}."""
    out, heading, lines, i = [], "", (text or "").split("\n"), 0
    while i < len(lines):
        line = lines[i].rstrip("\r")
        if line.startswith("#"):
            heading = line.lstrip("#").strip()
        if line.lstrip().startswith("|") and i + 1 < len(lines) and SEP.match(lines[i + 1].strip()):
            header, rows, bad, j = split_row(line), [], [], i + 2
            lower = [h.lower() for h in header]
            while j < len(lines) and lines[j].lstrip().startswith("|"):
                raw = lines[j].rstrip("\r")
                cells = split_row(raw)
                if len(cells) != len(header):
                    bad.append(j + 1)
                rows.append({"cells": cells, "raw": raw, "line": j + 1, "map": dict(zip(lower, cells))})
                j += 1
            out.append({"heading": heading, "header": header, "header_raw": line, "rows": rows,
                        "bad": bad, "line": i + 1, "kind": kind_of(header, rows)})
            i = j
            continue
        i += 1
    return out


def part_key(label):
    return norm(label).lower().replace("-", " ").strip(" .:*")


def commitment_kind(label):
    m = MID.match(norm(label))
    if m:
        return "milestone", m.group(1)
    low = norm(label).lower()
    for prefix, kind in (("board-approved action plan", "plan"), ("quarterly progress report", "qr"),
                         ("corrective action reported", "ca_complete"),
                         ("internal audit validation", "ia"), ("full remediation", "full")):
        if low.startswith(prefix):
            return kind, None
    return "other", None


def parse(text):
    """The workbook as dicts; missing tables come back empty, and T1 reports them."""
    text = text or ""
    tabs = tables(text)
    wb = {"tables": tabs, "kinds": {}, "closed": len(CLOSED.findall(text))}
    for t in tabs:
        wb["kinds"].setdefault(t["kind"], []).append(t)

    def rows(kind):
        return wb["kinds"][kind][0]["rows"] if kind in wb["kinds"] else []

    wb["parts"] = {}
    for r in rows("parts"):
        if len(r["cells"]) >= 2:
            wb["parts"].setdefault(part_key(r["cells"][0]), {"text": r["cells"][1], "raw": r["raw"]})
    wb["causes"] = [r["cells"][0] for r in rows("causes") if r["cells"][0]]
    wb["cas"] = [{"id": r["cells"][0], "reaches": r["map"].get("reaches", "")} for r in rows("cas")]
    wb["questions"] = [dict(r["map"], id=r["cells"][0]) for r in rows("questions")]
    wb["milestones"], wb["checklist"], wb["commitments"], seen = [], [], [], {}
    for r in rows("milestones"):
        m, ca = MID.match(r["cells"][0]), re.search(r"\((CA\d+)\)", r["cells"][0])
        wb["milestones"].append(dict(r["map"], id=m.group(1) if m else None, ca=ca.group(1) if ca else None,
                                     raw=r["raw"], due=r["map"].get("due", ""), state=r["map"].get("state", "")))
    for r in rows("checklist"):
        m, e = MID.match(r["cells"][0]), re.match(r"^`?(E-(?:M\d+|PLAN|QR)-\d+)\b", r["map"].get("evidence item", ""))
        wb["checklist"].append({"mid": m.group(1) if m else None, "eid": e.group(1) if e else None, "raw": r["raw"]})
    for r in rows("commitments"):
        kind, mid = commitment_kind(r["cells"][0])
        seen[mid or kind] = seen.get(mid or kind, 0) + 1
        key = mid or kind if seen[mid or kind] == 1 else "%s-%d" % (mid or kind, seen[mid or kind])
        wb["commitments"].append({"key": key, "kind": kind, "mid": mid, "label": r["cells"][0],
                                  "committed": r["map"].get("committed date", ""), "cells": r["cells"],
                                  "fa": r["map"].get("forecast or actual", ""), "late": r["map"].get("days late", ""),
                                  "flag": r["map"].get("flag", ""), "raw": r["raw"]})
    wb["examiner"] = [r["cells"] for r in rows("examiner")]
    wb["records"] = [r["cells"] for r in rows("records")]
    ia = [c for c in wb["commitments"] if c["kind"] == "ia"]
    wb["ia_row"] = ia[0]["cells"] if ia else None
    line = [norm(ln) for ln in text.split("\n") if "`not started`" in ln and "`closed by the examiner`" in ln]
    wb["legend"] = line + [[t["header"]] + [r["cells"] for r in t["rows"]] for t in wb["kinds"].get("legend", [])]
    return wb


def finding_parts(text):
    """The five parts of a finding letter: a Part/Text table, '## Part' sections or 'Part:' labels."""
    parts = {}
    for t in tables(text):
        if t["kind"] == "parts":
            for r in t["rows"]:
                if len(r["cells"]) >= 2:
                    parts.setdefault(part_key(r["cells"][0]), norm(r["cells"][1]))
    if parts:
        return parts
    label = re.compile(r"^\**(concern|cause|consequence|corrective[ -]action|commitment)\**\s*[.:]\s*\**\s*(.*)$", re.I)
    cur, buf, mode = None, [], None
    for line in (text or "").split("\n") + ["# end"]:
        s = line.strip()
        lab = None if s.startswith("#") else label.match(s)
        if s.startswith("#") or lab or (mode == "label" and not s):
            if cur and buf:
                parts.setdefault(cur, norm(" ".join(buf)))
            cur, buf, mode = None, [], None
        if s.startswith("#"):
            key = part_key(re.sub(r"^[\d.)\s]+", "", s.lstrip("#").strip()))
            cur, mode = (key, "heading") if key in PARTS else (None, None)
        elif lab:
            cur, buf, mode = part_key(lab.group(1)), [lab.group(2)] if lab.group(2) else [], "label"
        elif cur and s:
            buf.append(s)
    return parts
