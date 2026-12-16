"""Recon desk close-workpaper and close-plan parser.

Purpose: parse the close plan's accounts, cutoff, and ruling roles, and parse a close workpaper's
  tables, rows, and Controller sign-off block so the gate, tie-out, and acceptance check share one
  deterministic parser.
Reads: only text handed in by the caller; read_text() reads the single path passed to it.
Writes: nothing.
Network: none
Exit codes: none; library module imported by guard.py, recon_rules.py, tieout_checks.py, and new_job.py.
"""
import os, re, sys  # noqa: E401

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _md  # noqa: E402

MARKER = "Draft for the Controller's review"
SECTIONS = {"accounts": "account balances", "summary": "close summary", "breaks": "reconciling breaks",
            "cutoff": "post-cutoff exclusions", "observations": "deck and policy observations",
            "rulings_queue": "human rulings queue", "outside": "instructions found in outside text"}
REPORT_HEADINGS = ("What changed", "Agents dispatched", "Disagreements between preparer and reperformer",
                   "Human rulings status", "Instructions found in outside text", "Could not verify")
PATH = re.compile(r"`([^`\n]+)`")
PERSON = re.compile(r"^(controller sign-off)\b")


def read_text(path):
    try:
        with open(path, "rb") as fh:
            return fh.read().decode("utf-8", "replace")
    except OSError:
        return None


def inside(root, rel):
    """The full path of an opt-in path; refuses one that resolves outside the workspace."""
    real = os.path.realpath(root)
    full = os.path.realpath(os.path.join(real, *str(rel).split("/")))
    if not full.startswith(real + os.sep):
        raise ValueError("opt-in path %r resolves outside the workspace" % rel)
    return full


def lines_of(text):
    return (text or "").lstrip("\ufeff").replace("\r\n", "\n").replace("\r", "\n").split("\n")


def first_line(text):
    return lines_of(text)[0]


def norm_heading(name):
    s = re.sub(r"^\d+[.)]?\s+", "", (name or "").strip())
    s = re.sub(r"\s*\(for the controller\)\s*$", "", s, flags=re.I)
    return " ".join(s.split()).lower()


def clean(cell):
    return " ".join((cell or "").replace("`", "").replace("*", "").split()).lower()


def clean_raw(cell):
    return " ".join((cell or "").replace("`", "").replace("*", "").split())


def is_blank(cell):
    c = clean(cell).rstrip(".")
    return c in ("", "none", "-") or (c.startswith("[") and c.endswith("]"))


def person_ranges(text):
    lines, found, out = lines_of(text), _md.headings(text or ""), []
    for k, (level, name, n) in enumerate(found):
        m = PERSON.match(norm_heading(name))
        if m:
            stop = next((m2 for lv, _, m2 in found[k + 1:] if lv <= level), len(lines) + 1)
            out.append((m.group(1), n - 1, stop - 1))
    return out


def person_blocks(text):
    lines = lines_of(text)
    return [[key, "\n".join(lines[a:b]).rstrip()] for key, a, b in person_ranges(text)]


def outside_person(text):
    lines, drop = lines_of(text), set()
    for _, a, b in person_ranges(text):
        drop.update(range(a, b))
    return "\n".join(line for i, line in enumerate(lines) if i not in drop)


def conclusions(text, skip_person=True, close_id=None, quoted=""):
    import guard  # noqa: E402
    return guard.count(outside_person(text) if skip_person else (text or ""), close_id, quoted)


def records(table):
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


def parse(text):
    tables = _md.tables(text or "")
    found = {key: table_for(tables, name) for key, name in SECTIONS.items()}
    accounts = [{
        "account": clean_raw(col(rec, "account")).upper(), "gl_usd": clean_raw(col(rec, "sub-ledger", "gl")),
        "stmt_usd": clean_raw(col(rec, "statement")), "break_usd": clean_raw(col(rec, "break")),
        "status": clean(col(rec, "status")), "evidence": paths(col(rec, "evidence")), "raw": rec["_raw"],
    } for rec in records(found["accounts"])]
    breaks = [{
        "break_id": clean_raw(col(rec, "break id", "id")).upper(), "account": clean_raw(col(rec, "account")).upper(),
        "amount_usd": clean_raw(col(rec, "amount")), "aged_days": clean_raw(col(rec, "aged")),
        "owner": clean(col(rec, "owner")), "disposition": clean(col(rec, "disposition")),
        "evidence": paths(col(rec, "evidence")), "raw": rec["_raw"],
    } for rec in records(found["breaks"])]
    cutoff = [{
        "account": clean_raw(col(rec, "account")).upper(), "item_id": clean_raw(col(rec, "item")).upper(),
        "posted_utc": clean_raw(col(rec, "posted")), "amount_usd": clean_raw(col(rec, "amount")),
        "evidence": paths(col(rec, "evidence")), "raw": rec["_raw"],
    } for rec in records(found["cutoff"])]
    queue = [{
        "token": clean_raw(col(rec, "rule token", "token")), "account": clean_raw(col(rec, "account")).upper(),
        "summary": clean_raw(col(rec, "summary")), "status": clean(col(rec, "status")), "raw": rec["_raw"],
    } for rec in records(found["rulings_queue"])]
    summary = {}
    for rec in records(found["summary"]):
        vals = [v for k, v in rec.items() if k != "_raw"]
        if len(vals) >= 2:
            summary[clean(vals[0])] = clean_raw(vals[1])
    return {
        "marker": first_line(text),
        "found": {k: v is not None for k, v in found.items()},
        "accounts": accounts,
        "breaks": breaks,
        "cutoff": cutoff,
        "observations": records(found["observations"]),
        "rulings_queue": queue,
        "outside": records(found["outside"]),
        "summary": summary,
        "person": person_blocks(text),
    }


def _plan_table(text, start):
    return next((t for t in _md.tables(text or "") if norm_heading(t["heading"]).startswith(start)), None)


def plan_accounts(text):
    table = _plan_table(text, "accounts")
    return [clean_raw(col(r, "account")).upper() for r in records(table) if not is_blank(col(r, "account"))]


def plan_meta(text):
    out = {}
    for rec in records(_plan_table(text, "parameters")):
        k, v = clean(col(rec, "parameter", "field")), clean_raw(col(rec, "value"))
        if k:
            out[k] = v
    return out
