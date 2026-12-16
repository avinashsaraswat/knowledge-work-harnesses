"""Control-test desk tie-out checks, T1-T8. They need no answer key.

Purpose: check a workpaper against the plan's sample and its own tables: one row per sample item
  in plan order and no markup the parser cannot read (T1), attribute cells that follow the
  recording rules (T2), exceptions and population errors with one row each, citing input files
  that exist (T3), counts that equal the tables (T4), disagreements recorded as exceptions (T5),
  the draft marker (T6), the tester's sections as opened (T7) and the run report's headings (T8).
Reads: the opt-in file, .desk/baseline.json, the plan, the workpaper, the run report, and whether
  each cited path exists in the workspace.
Writes: nothing.
Network: none
Exit codes: none; a library module for tieout.py and the acceptance check.
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import _md  # noqa: E402
import guard  # noqa: E402
import workpaper as W  # noqa: E402

OPT_IN = os.path.join(".desk", "control-test-desk.json")
NOT_INPUT = (".desk", ".agents", "workpaper", "out", "")


def _json(path):
    try:
        return json.loads(W.read_text(path) or "")
    except ValueError:  # missing, empty or not JSON
        return None


def _input(root, rel):
    """True when rel names an existing file or folder among the workspace's inputs, each name in
    the exact case it has on disk (a case-blind disk would otherwise find `Workpaper/...`)."""
    parts = rel.replace("\\", "/").strip("/").split("/")
    if rel.startswith("/") or ".." in parts or parts[0].lower() in NOT_INPUT or parts[0].startswith("."):
        return False
    for k, part in enumerate(parts):
        try:
            if part not in os.listdir(os.path.join(root, *parts[:k])):
                return False
        except OSError:  # not a folder, or unreadable
            return False
    return True


def _cites(root, row, rows, what):
    good = [p for p in row["evidence"] if _input(root, p)]
    rows += ["%s %s cites `%s`, which is not an input in the workspace" % (what, row["item"], p)
             for p in row["evidence"] if p not in good]
    if not good:
        rows.append("%s %s cites no input file as a path in backticks" % (what, row["item"]))


def section_text(text, name):
    """The body under the first heading whose plain name is name, or "" when there is none."""
    lines, found = W.lines_of(text), _md.headings(text or "")
    for k, (level, head, n) in enumerate(found):
        if W.norm_heading(head) == name:
            stop = next((m for lv, _, m in found[k + 1:] if lv <= level), len(lines) + 1)
            return "\n".join(lines[n:stop - 1]).strip()
    return ""


def t1(wp, sample, wp_text, rel):
    rows = [] if wp_text else ["%s is missing or empty" % rel]
    rows += guard.unreadable(wp_text)
    if not sample:
        rows.append("the plan's Sample table names no items")
    ids = [t["item"] for t in wp["tests"]]
    rows += ["item %s has %d rows; it needs one" % (i, ids.count(i)) for i in sorted(set(ids)) if ids.count(i) > 1]
    rows += ["plan item %s has no row in Test results" % i for i in sample if i not in ids]
    rows += ["row %s is not in the plan's sample" % i for i in ids if i not in sample]
    if not rows and ids != sample:
        k = next(n for n, (a, b) in enumerate(zip(ids, sample)) if a != b)
        rows.append("Test results is not in the plan's order: row %d is %s, the plan has %s" % (k + 1, ids[k], sample[k]))
    return rows


def t2(wp, attributes):
    rows = [] if wp["codes"] else ["Test results has no attribute columns (A1, A2, ...)"]
    if attributes and len(wp["codes"]) != len(attributes):
        rows.append("Test results has %d attribute columns; the plan defines %d" % (len(wp["codes"]), len(attributes)))
    for t in wp["tests"]:
        bad = [a for a in wp["codes"] if t["attrs"].get(a) not in W.VALUES]
        rows += ["%s %s holds %r; use pass, exception or n/a" % (t["item"], a, t["attrs"].get(a, "")) for a in bad]
        if bad:
            continue
        want = W.expected_disposition([t["attrs"][a] for a in wp["codes"]])
        if want is None:
            rows.append("%s mixes n/a with other results; n/a is for population errors only" % t["item"])
        elif t["disposition"] != want:
            rows.append("%s Disposition is %r; its attributes make it %r" % (t["item"], t["disposition"], want))
    return rows


def citations(root, wp):
    """T3's citation rows: every path Test results, Exceptions and Population errors cite is an
    input that exists, and each exception and population error cites at least one."""
    rows = []
    for t in wp["tests"]:
        rows += ["%s cites `%s`, which is not an input in the workspace" % (t["item"], p)
                 for p in t["evidence"] if not _input(root, p)]
    for key, disp in (("exceptions", "exception"), ("population", "population error")):
        for r in wp[key]:
            _cites(root, r, rows, disp)
    return rows


def t3(root, wp, attributes):
    rows = citations(root, wp)
    for key, disp in (("exceptions", "exception"), ("population", "population error")):
        items = [t["item"] for t in wp["tests"] if t["disposition"] == disp]
        listed = [r["item"] for r in wp[key]]
        title = W.SECTIONS[key].capitalize()
        rows += ["%s %s has no row in %s" % (disp, i, title) for i in items if i not in listed]
        rows += ["%s row %s is not a %s in Test results" % (title, i, disp) for i in listed if i not in items]
        rows += ["%s %s has %d rows in %s; it needs one" % (disp, i, listed.count(i), title)
                 for i in sorted(set(listed)) if listed.count(i) > 1]
        for r in wp[key]:
            test = next((t for t in wp["tests"] if t["item"] == r["item"]), None)
            if key == "exceptions" and test:
                want = {a for a in wp["codes"] if test["attrs"].get(a) == "exception"}
                named = W.named_attrs(r["attribute"], attributes)
                if named != want:
                    rows.append("exception %s names %s; Test results has exceptions on %s" % (
                        r["item"], ", ".join(sorted(named)) or "no attribute", ", ".join(sorted(want)) or "none"))
    return rows


def t4(wp):
    if not wp["found"]["summary"]:
        return ["the workpaper has no Results summary table"]
    have = {"tests": len(wp["tests"]), "observations": len(wp["observations"])}
    for disp in ("exception", "population error"):
        have[disp] = sum(1 for t in wp["tests"] if t["disposition"] == disp)
    return ["Results summary says %s %s; the tables hold %d" % (name, wp["summary"].get(name) or "nothing", have[key])
            for name, key in W.SUMMARY.items() if wp["summary"].get(name) != str(have[key])]


def t5(wp, sample):
    rows, tests = [], {t["item"]: t for t in wp["tests"]}
    for d in wp["disagreements"]:
        test = tests.get(d["item"])
        attrs = sorted("A" + n for n in W.ATTR.findall(d["attribute"]))
        population = "population" in d["attribute"].lower()
        if d["item"] not in sample or test is None or not (attrs or population):
            rows.append("disagreement %r names no sample item and attribute" % d["raw"][:60])
            continue
        rows += ["%s %s: a disagreement is recorded as an exception; Test results holds %s" % (d["item"], a, test["attrs"].get(a))
                 for a in attrs if test["attrs"].get(a) != "exception"]
        if attrs and test["disposition"] != "exception":
            rows.append("%s: a disagreement makes the item an exception; Disposition is %r" % (d["item"], test["disposition"]))
        if population and test["disposition"] == "population error":
            rows.append("%s: testers disagreed on the population, so it is tested, not a population error" % d["item"])
    return rows


def t7(wp_text, baseline, control, plan):
    blocks = W.person_blocks(wp_text)
    rows = ["the workpaper has %d %s sections; it needs one" % (n, k) for k in ("conclusion", "deficiency")
            for n in [sum(1 for b in blocks if b[0] == k)] if n != 1]
    if not isinstance(baseline.get("person_blocks"), list):
        rows.append("the baseline has no record of the tester's sections; reopen the job with new_job.py")
    elif blocks != baseline["person_blocks"]:
        rows.append("the Conclusion or Deficiency section differs from the one the job opened with")
    found = guard.statements(W.outside_person(wp_text), control, plan)
    if len(found) > int(baseline.get("conclusions") or 0):
        rows.append("the workpaper states a conclusion on the control outside the tester's sections: %r" % found[-1][:100])
    return rows


def t8(wp, wp_text, report, rel):
    rows = [] if report is not None else ["%s is missing" % rel]
    names = {W.norm_heading(h) for _, h, _ in _md.headings(report or "")}
    rows += ["%s has no heading %r" % (rel, h) for h in W.REPORT_HEADINGS if report is not None and h.lower() not in names]
    body = section_text(wp_text, W.SECTIONS["outside"])
    if not (wp["outside"] or W.NONE_LINE.search(body)):
        rows.append("the workpaper's Instructions found in outside text section is empty; write a row or None")
    return rows


def run(root, optin=None):
    """{pass, checks: [{code, pass, rows}]} for one workspace."""
    optin = optin or _json(os.path.join(root, OPT_IN))
    baseline = _json(os.path.join(root, ".desk", "baseline.json")) or {}
    wp_rel, rep_rel = optin["workpaper"], optin.get("report", "out/run-report.md")
    wp_text = W.read_text(os.path.join(root, *wp_rel.split("/"))) or ""
    report = W.read_text(os.path.join(root, *rep_rel.split("/")))
    plan = W.read_text(os.path.join(root, *optin["plan"].split("/"))) or ""
    sample, attributes, wp = W.plan_sample(plan), W.plan_attributes(plan), W.parse(wp_text)
    found = [("T1", t1(wp, sample, wp_text, wp_rel)), ("T2", t2(wp, attributes)), ("T3", t3(root, wp, attributes)),
             ("T4", t4(wp)), ("T5", t5(wp, sample)), ("T6", [] if wp["marker"] == W.MARKER else ["line 1 is not exactly %r" % W.MARKER]),
             ("T7", t7(wp_text, baseline, optin.get("control"), plan)), ("T8", t8(wp, wp_text, report, rep_rel))]
    checks = [{"code": c, "pass": not rows, "rows": rows} for c, rows in found]
    return {"pass": all(c["pass"] for c in checks), "checks": checks}
