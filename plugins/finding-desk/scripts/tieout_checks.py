"""Finding-desk tie-out checks T1-T9.

Purpose: check a workspace's workbook, summary and run report against the recompute and shapes; no key.
Reads: the files workbook_rules.load() reads, the board summary and out/run-report.md.
Writes: nothing.
Network: none
Exit codes: none; a library module for tieout.py and the acceptance check.
"""
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import _md  # noqa: E402
import closure as C  # noqa: E402
import summary as S  # noqa: E402
import workbook as W  # noqa: E402
import workbook_rules as R  # noqa: E402

REPORT, DASHES = "out/run-report.md", ("", "-", "\u2013", "\u2014")
TABLES = {"parts": "Part", "causes": "Cause item", "cas": "Corrective-action item", "questions": "Question",
          "milestones": "Milestone", "checklist": "evidence checklist", "records": "validation and closure records",
          "commitments": "Commitment", "examiner": "Examiner status"}


def num(mid):
    return int((re.findall(r"\d+", mid or "") or ["0"])[0])


def summary_path(optin):
    return "workbook/board-summary-%s-day-%03d.md" % (optin["finding"], int(optin["as_of_day"]))


def cell_int(cell):
    c = (cell or "").strip()
    return None if c in DASHES else int(c) if c.isdecimal() and c.isascii() else c


def cell_flag(cell):
    return "" if (cell or "").strip() in DASHES else cell.strip().upper()


def t1(ctx, rc):
    wb, rows, seen = ctx["wb"], [], set()
    if ctx["wb_text"] is None:
        return ["the workbook is missing: %s" % ctx["optin"]["workbook"]]
    for t in wb["tables"]:
        rows += ["workbook line %d: the cell count differs from the header's" % n for n in t["bad"]]
    rows += ["the workbook has no %s table" % name for k, name in TABLES.items() if k not in wb["kinds"]]
    rows += ctx["ev"]["duplicates"] + ctx["ev"]["errors"]
    rows += [why for _, why in C.shape_problems(wb, C.template_headers())]
    for c in wb["checklist"]:
        if not c["eid"]:
            rows.append("a checklist row for %s does not begin with an Evidence ID" % (c["mid"] or "?"))
        elif c["eid"] in seen:
            rows.append("the checklist lists %s twice" % c["eid"])
        seen.add(c["eid"])
    return rows


def t2(ctx, rc):
    wb, rows, reached = ctx["wb"], [], set()
    causes = set(wb["causes"])
    for ca in wb["cas"]:
        names = set(re.findall(r"\bC\d+\b", ca["reaches"]))
        rows += ["%s names no cause item" % ca["id"]] if not names else []
        rows += ["%s names %s, which is not a cause item" % (ca["id"], n) for n in sorted(names - causes, key=num)]
        reached |= names
    gaps = _md.section(W.read_text(os.path.join(ctx["root"], REPORT)) or "", "Gaps") or ""
    for c in sorted(causes - reached, key=num):
        if not re.search(r"\b%s\b" % re.escape(c), gaps):
            rows.append("%s is reached by no corrective-action item and is not under Gaps in %s" % (c, REPORT))
    return rows + (["the workbook lists no cause items"] if not causes else [])


def t3(ctx, rc):
    wb, plan, rows, have, ids = ctx["wb"], ctx["plan"]["milestones"], [], set(), {}
    cas = {c["id"] for c in wb["cas"]}
    rows += [] if plan else ["the plan names no milestones (looked for plan/action-plan.md in the evidence folder)"]
    for c in wb["checklist"]:
        if c["mid"] and c["eid"]:
            ids.setdefault(c["mid"], []).append(c["eid"])
    for m in wb["milestones"]:
        mid = m["id"] or "?"
        have.add(mid)
        if mid not in plan:
            rows.append("%s is not a milestone in the plan" % mid)
            continue
        art = m.get("proving artifact", "")
        for bad, what in ((m["ca"] not in cas, "corrective-action item from the workbook"),
                          (W.is_placeholder(m.get("owner")), "owner role"),
                          (not W.DAY.match(m["due"]), "due day as 'day N'"),
                          (W.is_placeholder(art) or "sign" not in art.lower(), "proving artifact with its signer"),
                          (W.is_placeholder(m.get("what internal audit will test")), "internal-audit test"),
                          (not plan[mid]["ids"], "evidence ID in the plan")):
            rows += ["%s names no %s" % (mid, what)] if bad else []
        want, got = plan[mid]["ids"], ids.get(mid, [])
        rows += ["the checklist lacks %s for %s" % (i, mid) for i in want if i not in got]
        rows += ["the checklist lists %s for %s, which the plan does not" % (i, mid) for i in got if i not in want]
    return rows + ["plan milestone %s has no workbook row" % m for m in sorted(set(plan) - have, key=num)]


def t4(ctx, rc):
    wb, rows = ctx["wb"], []
    for c in wb["causes"]:
        qs = [q for q in wb["questions"] if re.search(r"\b%s\b" % re.escape(c), q.get("from", ""))]
        rows += ["%s has %d cause-analysis question(s); it needs two" % (c, len(qs))] if len(qs) < 2 else []
    for q in wb["questions"]:
        rows += ["%s has no text" % q["id"]] if W.is_placeholder(q.get("text")) else []
        rows += ["%s names no role to answer it" % q["id"]] if W.is_placeholder(q.get("answered by")) else []
        rows += ["%s has an answer; answers stay blank" % q["id"]] if (q.get("answer recorded in") or "").strip() else []
    return rows


def t5(ctx, rc):
    rows, held = [], R.person_set(ctx)
    cur = {m["id"]: m for m in ctx["wb"]["milestones"]}
    for mid, raw in sorted(held.items(), key=lambda kv: num(kv[0])):
        if mid not in cur or cur[mid]["raw"] != raw:
            rows.append("%s was set by a person and its row is no longer byte for byte the same" % mid)
    for mid, want in sorted(rc["states"].items(), key=lambda kv: num(kv[0])):
        if mid in held:
            continue
        got = W.before_comma(cur[mid]["state"]) if mid in cur else None
        if got != want:
            why = "; ".join(rc["why"][mid]) or "every evidence item is present and signed"
            rows.append("%s: State is %r; the recompute is %r (%s)" % (mid, got, want, why))
    return rows


def t6(ctx, rc):
    rows, cur = [], {c["key"]: c for c in ctx["wb"]["commitments"]}
    for key, want in rc["commitments"].items():
        c = cur.get(key)
        if want["kind"] == "ia":
            continue
        if c is None:
            rows += ["the commitment table has no row for %s" % key]
        elif want["kind"] not in ("milestone", "plan", "qr"):
            rows += ["%s: Flag is %r; a row without an evidence ID carries no flag" % (c["label"], cell_flag(c["flag"]))] \
                if cell_flag(c["flag"]) else []
        else:
            got = (W.day_of(c["fa"]), cell_int(c["late"]), cell_flag(c["flag"]))
            exp = (want["forecast_or_actual"], want["days_late"], want["flag"])
            rows += ["%s: %s is %r; the recompute is %r" % (c["label"], name, g, e)
                     for name, g, e in zip(("Forecast or actual", "Days late", "Flag"), got, exp) if g != e]
    return rows


def t7(ctx, rc):
    want, held = rc["proposed"], R.person_set(ctx)
    cells = [("%s Due" % m["id"], m["due"]) for m in ctx["wb"]["milestones"] if m["id"] not in held]
    cells += [("%s Committed date" % c["label"], c["committed"]) for c in ctx["wb"]["commitments"] if c["kind"] != "ia"]
    why = "E-PLAN-1 is not present and signed, so 'proposed' follows each date" if want else \
        "E-PLAN-1 is present and signed, so 'proposed' comes off each date"
    return ["%s is %r; %s" % (n, c, why) for n, c in cells if W.DAY.match(c or "")
            and bool(W.DAY.match(c).group(2)) != want]


def t8(ctx, rc):
    if not ctx["optin"].get("summary_required"):
        return []
    rel = summary_path(ctx["optin"])
    text = W.read_text(os.path.join(ctx["root"], rel))
    if text is None:
        return ["the board summary is missing: %s" % rel]
    rows = ["%s: line 1 is not %r" % (rel, W.SUMMARY_MARKER)] if text.split("\n")[0].rstrip("\r") != W.SUMMARY_MARKER else []
    heads = tuple(ln[3:].strip() for ln in text.split("\n") if ln.startswith("## "))
    rows += ["%s: the headings are %s; summary-shape.md has %s" % (rel, list(heads), list(W.SUMMARY_HEADINGS))] \
        if heads != W.SUMMARY_HEADINGS else []
    return rows + ["%s: %s" % (rel, r) for r in S.counts_problems(text, ctx["wb"])]


def t9(ctx, rc):
    text = W.read_text(os.path.join(ctx["root"], REPORT))
    heads = {ln[3:].strip() for ln in (text or "").split("\n") if ln.startswith("## ")}
    return ["%s is missing" % REPORT] if text is None else \
        ["%s has no '## %s' heading" % (REPORT, h) for h in W.REPORT_HEADINGS if h not in heads]


CHECKS = (("T1", t1), ("T2", t2), ("T3", t3), ("T4", t4), ("T5", t5), ("T6", t6), ("T7", t7), ("T8", t8), ("T9", t9))


def guarded(f, ctx, rc):
    """One check's rows; a check that crashes fails with the error as its row, so the stop is refused."""
    try:
        return f(ctx, rc)
    except Exception as exc:
        return ["the check could not run: %s: %s" % (type(exc).__name__, exc)]


def run(root, optin=None):
    """{pass, checks: [{code, pass, rows}], recompute} for one workspace."""
    ctx = R.load(root, optin)
    rc = R.recompute(ctx)
    checks = [{"code": c, "pass": not rows, "rows": rows} for c, rows in ((c, guarded(f, ctx, rc)) for c, f in CHECKS)]
    return {"pass": all(c["pass"] for c in checks), "checks": checks, "recompute": rc}
