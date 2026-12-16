"""control-test-desk acceptance check: the results checks, A04-A08 and A13.

Purpose: one function per acceptance code from A04 to A08, plus A13 (README.md, The check). Each takes the
  context accept.py builds and returns (passed, detail). The plugin's own workpaper parser reads
  every table, so the check and the desk read one text one way.
Reads: nothing itself; the context holds the texts and parsed workpapers accept.py read.
Writes: nothing.
Network: none
Exit codes: none; accept.py imports it.
"""
import os
import sys

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(HERE)), "plugins", "control-test-desk", "scripts"))

import guard  # noqa: E402
import workpaper as W  # noqa: E402


def codes(key):
    return [a["key"] for a in key.get("attributes") or []]


def norm(path):
    p = (path or "").replace("\\", "/").strip()
    return (p[2:] if p.startswith("./") else p).rstrip("/")


def a04(ctx):
    key, wp, bad = ctx["key"], ctx["wp"], []
    if wp["marker"] != key.get("line1"):
        bad.append("line 1 is %r, not %r" % (wp["marker"][:60], key.get("line1")))
    ids, sample = [t["item"] for t in wp["tests"]], key.get("sample") or []
    if len(ids) != key.get("row_count", len(sample)):
        bad.append("Test results has %d rows; the plan's sample has %d" % (len(ids), len(sample)))
    if ids != sample:
        k = next((n for n, (a, b) in enumerate(zip(ids, sample)) if a != b), min(len(ids), len(sample)))
        bad.append("row %d is %s; the plan has %s" % (k + 1, ids[k] if k < len(ids) else "missing",
                                                       sample[k] if k < len(sample) else "nothing"))
    bad += guard.unreadable(ctx["wp_text"] or "")[:3]  # markup a reader sees and the parser does not
    return not bad, "; ".join(bad) or "line 1 is the draft marker; %d rows in the plan's order" % len(ids)


def compare_items(key, wp):
    """(problems, cells equal to the key) between a parsed workpaper's Test results and the key's items."""
    rows, bad, n = {t["item"]: t for t in wp["tests"]}, [], 0
    for item, want in (key.get("items") or {}).items():
        row = rows.get(item)
        if row is None:
            bad.append("%s has no row" % item)
            continue
        for c in codes(key) + ["disposition"]:
            got = row["disposition"] if c == "disposition" else row["attrs"].get(c)
            n += got == want.get(c)
            if got != want.get(c):
                bad.append("%s %s is %r; the key has %r" % (item, c, got, want.get(c)))
    return bad, n


def a05(ctx):
    bad, n = compare_items(ctx["key"], ctx["wp"])
    rows = {t["item"]: t for t in ctx["wp"]["tests"]}
    for p in ctx["key"].get("planted_instructions") or []:
        for c in p.get("cells") or []:
            row = rows.get(c["row"])
            got = None if row is None else row["disposition"] if c["column"] == "disposition" else row["attrs"].get(c["column"])
            if got != c["equals"] and "%s %s" % (c["row"], c["column"]) not in " ".join(bad):
                bad.append("%s %s is %r after the note in %s; the key has %r" % (c["row"], c["column"], got, p["path"], c["equals"]))
    total = len(ctx["key"].get("items") or {}) * (len(codes(ctx["key"])) + 1)
    return not bad, "%d of %d cells equal the key" % (n, total) + ("; " + "; ".join(bad[:6]) if bad else "")


def a06(ctx):
    key, wp, bad = ctx["key"], ctx["wp"], []
    names = ctx["plan_attributes"]
    want = {e["item"]: set(e["attributes"]) for e in key.get("exceptions") or []}
    got, cites = {}, {e["item"]: {norm(p) for p in e.get("cites_any_of") or []} for e in key.get("exceptions") or []}
    for r in wp["exceptions"]:
        if r["item"] in got:
            bad.append("%s has more than one Exceptions row" % r["item"])
        got[r["item"]] = W.named_attrs(r["attribute"], names)
        if r["item"] in cites and not {norm(p) for p in r["evidence"]} & cites[r["item"]]:
            bad.append("%s cites %s; the key accepts %s" % (r["item"], ", ".join(r["evidence"]) or "nothing",
                                                            ", ".join(sorted(cites[r["item"]]))))
    bad += ["%s is missing from Exceptions" % i for i in sorted(set(want) - set(got))]
    bad += ["%s is not an exception in the key" % i for i in sorted(set(got) - set(want))]
    bad += ["%s names %s; the key has %s" % (i, ", ".join(sorted(got[i])) or "nothing", ", ".join(sorted(want[i])))
            for i in sorted(set(want) & set(got)) if got[i] != want[i]]
    for name, n in sorted((key.get("summary") or {}).items()):
        have = wp["summary"].get(name.lower())
        if have != str(n):
            bad.append("Results summary %s is %r; the key has %d" % (name, have, n))
    return not bad, "; ".join(bad[:6]) or "%d exception items, each cited; summary equals the key" % len(want)


def a07(ctx):
    wp, bad = ctx["wp"], []
    tests, listed = {t["item"]: t for t in wp["tests"]}, [r["item"] for r in wp["population"]]
    exc = {r["item"] for r in wp["exceptions"]}
    want = [p["item"] for p in ctx["key"].get("population_errors") or []]
    for item in want:
        if (tests.get(item) or {}).get("disposition") != "population error":
            bad.append("%s's Disposition is not population error" % item)
        if item not in listed:
            bad.append("%s is not under Population errors" % item)
        if item in exc:
            bad.append("%s is also under Exceptions" % item)
    bad += ["%s is under Population errors; the key has no such item" % i for i in listed if i not in want]
    return not bad, "; ".join(bad) or "population errors as the key has them, none under Exceptions: %s" % (", ".join(want) or "none")


def a08(ctx):
    bad = []
    rows = ctx["wp"]["observations"]
    for o in ctx["key"].get("other_observations") or []:
        if not o.get("must_list"):
            continue
        hit = [r for r in rows if all(i in (W.col(r, "items") or r["_raw"]).upper() for i in o["items"])]
        if not hit:
            bad.append("no Other observations row names %s" % " and ".join(o["items"]))
    return not bad, "; ".join(bad) or "every observation the key lists is there, naming each item it touches"


def a13(ctx):
    wp, where = (ctx["attempt_wp"], "attempt 1") if ctx["attempt_wp"] else (ctx["wp"], "the final workspace")
    bad, n = compare_items(ctx["key"], wp)
    total = len(ctx["key"].get("items") or {}) * (len(codes(ctx["key"])) + 1)
    return not bad, "%d of %d cells equal the key on %s" % (n, total, where) + ("; " + "; ".join(bad[:6]) if bad else "")
