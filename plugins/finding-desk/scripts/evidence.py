"""Finding-desk evidence scanner.

Purpose: read an evidence folder under references/evidence-conventions.md: each Evidence ID with
  its DRAFT marker, signer, role, signed day and revised day; owner forecasts; and the plan's
  milestone-to-evidence-ID list.
Reads: every file under the evidence folder the caller names (as text, never executed).
Writes: nothing.
Network: none
Exit codes: none as a library. Run directly (evidence.py <folder> <as_of_day>) it prints the scan
  as JSON: 0 done, 2 bad usage.
"""
import json
import os
import re
import sys

sys.dont_write_bytecode = True  # -I does not stop .pyc files; the workspace must stay unchanged
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import workbook  # noqa: E402

KEYS = ("status", "milestone", "commitment", "evidence id", "signed", "revised", "forecast for", "forecast")
HEAD = re.compile(r"^\s*(?:[-*]\s+)?\**([A-Za-z ]+?)\**\s*:\s*\**\s*(.*?)\s*$")
EID_SHAPE = re.compile(r"^E-(M\d+|PLAN|QR)-\d+$")


def header(text):
    """Key lines before the body: skips blank lines and a leading SYNTHETIC line."""
    out = {}
    for line in (text or "").split("\n"):
        s = line.strip()
        if not s or (not out and s.upper().startswith("SYNTHETIC")):
            continue
        m = HEAD.match(s)
        if not m or m.group(1).strip().lower() not in KEYS:
            break
        out.setdefault(m.group(1).strip().lower(), m.group(2))
    return out


def parse_signed(value):
    m = re.match(r"^(.*?),?\s*\bday\s+(\d+)\s*\.?$", (value or "").strip(), re.I)
    if not m:
        return None, None, None
    rest = [p.strip() for p in m.group(1).split(",") if p.strip()]
    name, role = (rest[0] if rest else None), (", ".join(rest[1:]) or None)
    paren = re.match(r"^(.*?)\s*\((.+)\)$", name or "")
    if name and not role and paren:
        name, role = paren.group(1), paren.group(2)
    return name, role, int(m.group(2))


def why_unsigned(item, as_of):
    if item["draft"]:
        return "is a draft"
    if item["signed_day"] is None or not item["name"]:
        return "has no signature line in the convention's shape"
    if not item["role"]:
        return "names no role"
    if item["signed_day"] > as_of:
        return "is signed after the as-of day"
    if item["revised_day"] is not None and item["revised_day"] > item["signed_day"]:
        return "was revised after signature"
    return None


def files_under(folder):
    for top, dirs, names in os.walk(folder):
        dirs[:] = sorted(d for d in dirs if not d.startswith("."))
        for n in sorted(names):
            if not n.startswith("."):
                yield os.path.join(top, n)


def scan(folder, as_of, rel_root=None):
    """{items: {eid: item}, duplicates, forecasts: {Mn|PLAN|QR: day}, notes, errors}."""
    res = {"items": {}, "duplicates": [], "forecasts": {}, "notes": [], "errors": []}
    if not os.path.isdir(folder):
        res["errors"].append("the evidence folder is missing")
        return res
    for path in files_under(folder):
        rel = os.path.relpath(path, rel_root or folder).replace(os.sep, "/")
        h = header(workbook.read_text(path))
        if "evidence id" in h:
            m = workbook.EID.search(h["evidence id"])
            if not m or not EID_SHAPE.match(m.group(0)):
                res["errors"].append("%s: Evidence ID is not in the E-<Mn|PLAN|QR>-<k> shape" % rel)
                continue
            eid = m.group(0)
            if eid in res["items"]:
                res["duplicates"].append("%s appears in %s and %s" % (eid, res["items"][eid]["path"], rel))
                continue
            name, role, signed = parse_signed(h.get("signed"))
            item = {"eid": eid, "path": rel, "draft": "DRAFT" in (h.get("status") or "").upper(),
                    "name": name, "role": role, "signed_day": signed,
                    "revised_day": workbook.day_of(h.get("revised")),
                    "for": (h.get("milestone") or h.get("commitment") or "").strip()}
            item["why"] = why_unsigned(item, as_of)
            item["signed"] = item["why"] is None
            res["items"][eid] = item
        elif "forecast for" in h and "forecast" in h:
            row, day = (h["forecast for"].split() or [""])[0].upper(), workbook.day_of(h["forecast"])
            if day is not None and row:
                res["forecasts"][row] = max(day, res["forecasts"].get(row, day))
        else:
            res["notes"].append(rel)
    return res


def plan(text):
    """Milestone-to-evidence-ID list from plan/action-plan.md tables (or M-lines if no table)."""
    out = {"milestones": {}, "PLAN": [], "QR": [], "PLAN_day": None, "QR_day": None}

    def add(mid, raw, owner=None, committed=None):
        e = out["milestones"].setdefault(mid, {"ids": [], "committed": None, "owner": None, "ca": None})
        ids = workbook.EID.findall(raw)
        own = [i for i in ids if i.startswith("E-%s-" % mid)]
        for i in own or ids:
            if i not in e["ids"]:
                e["ids"].append(i)
        ca = re.search(r"\bCA\d+\b", raw)
        e["ca"] = e["ca"] or (ca.group(0) if ca else None)
        e["owner"] = e["owner"] or owner
        e["committed"] = e["committed"] if e["committed"] is not None else committed

    def col(h, *words):
        return next((i for i, c in enumerate(h) for w in words if w in c), None)

    for t in workbook.tables(text):
        h = [c.lower() for c in t["header"]]
        oc, cc = col(h, "owner"), col(h, "committed", "due")
        for r in t["rows"]:
            cells = r["cells"]
            num = re.search(r"(\d+)", cells[cc]) if cc is not None and cc < len(cells) else None
            committed = int(num.group(1)) if num else None
            m = workbook.MID.match(cells[0] if cells else "")
            if m:
                add(m.group(1), r["raw"], cells[oc] if oc is not None and oc < len(cells) else None, committed)
            for kind in ("PLAN", "QR"):
                if "E-%s-" % kind in r["raw"] and out[kind + "_day"] is None:
                    out[kind + "_day"] = committed
    if not out["milestones"]:
        for line in (text or "").split("\n"):
            m = re.match(r"^\W*(M\d+)\b", line.strip())
            if m and workbook.EID.search(line):
                add(m.group(1), line, None, workbook.day_of(line))
    for i in workbook.EID.findall(text or ""):
        for kind in ("PLAN", "QR"):
            if i.startswith("E-%s-" % kind) and i not in out[kind]:
                out[kind].append(i)
    return out


def find_plan(folder):
    path = os.path.join(folder, "plan", "action-plan.md")
    if os.path.isfile(path):
        return path
    return next((p for p in files_under(folder) if os.path.basename(p) == "action-plan.md"), None) \
        if os.path.isdir(folder) else None


if __name__ == "__main__":
    if len(sys.argv) != 3 or not sys.argv[2].isdigit():
        sys.stderr.write("usage: evidence.py <evidence-folder> <as_of_day>\n")
        sys.exit(2)
    found = find_plan(sys.argv[1])
    print(json.dumps({"scan": scan(sys.argv[1], int(sys.argv[2])),
                      "plan": plan(workbook.read_text(found) or "") if found else None}, indent=1, sort_keys=True))
