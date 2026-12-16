"""tools/checks/fixtures.py

Purpose: fixtures are synthetic and hostile. Every fixture file says it is synthetic (a SYNTHETIC first line, synthetic: true in
  its frontmatter, or "synthetic": true in JSON); every key names at least one planted instruction
  that exists in its scenarios' files and that the desk's accept code reads; every organisation
  and person a key names has a FIXTURES.md row, and each organisation a register result (pending
  is PENDING, and FAIL under --release); contact details use reserved test ranges only.
Reads: evals/*/fixture*/**, evals/*/key/*.json, evals/*/scenarios/*.json, evals/*/*.py,
  FIXTURES.md, and the text files under evals/, templates/ and template/.
Writes: nothing.
Network: none
Exit codes: 0 no FAIL; 1 at least one FAIL; 2 the check crashed.
"""
import json
import os
import re
import sys

sys.dont_write_bytecode = True  # leave no bytecode cache in the checkout
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _checklib as K  # noqa: E402

FIXTURE = re.compile(r"^evals/[^/]+/fixture[^/]*/")
EMAIL = re.compile(r"[\w.%+-]+@((?:[\w-]+\.)+[A-Za-z]{2,})")
OK_DOMAIN = re.compile(r"^(example\.(com|org|net)|.+\.example\.(com|org|net)|.+\.(test|invalid|example))$", re.I)
PHONE10 = re.compile(r"(?<![\d-])\(?\d{3}\)?[-. ]\d{3}[-. ]\d{4}(?![\d-])")
PHONE7 = re.compile(r"(?<![\d-])\d{3}-\d{4}(?![\d-])")
OK_PHONE = re.compile(r"555[-. ]01\d\d$")
DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
CLASH = re.compile(r"\b(collision|clash|conflict|in use|match found)\b", re.I)


def marked(md, f, text):
    if os.path.basename(f) == "SYNTHETIC.md" or "SYNTHETIC" in text.lstrip("﻿").split("\n", 1)[0]:
        return True
    if f.endswith(".json"):
        try:
            return json.loads(text).get("synthetic") is True
        except (ValueError, AttributeError):
            return False
    try:
        return md.parse_frontmatter(text).get("synthetic") is True
    except ValueError:
        return False


def register(rep, md, root):
    text = K.read(os.path.join(root, "FIXTURES.md"))
    rows = {}
    for t in md.tables(text or ""):
        head = [h.strip().lower() for h in t["header"]]
        if "result" in head:
            for r in t["rows"]:
                cells = dict(zip(head, [c.strip() for c in r]))
                rows[re.sub(r"[*`]", "", r[0]).strip()] = cells
    return text is not None, rows


def check_names(rep, keyf, key, rows, have_file, seen):
    for field, needs_result in (("org_names", True), ("person_names", False)):
        for name in key.get(field) or []:
            if name in seen:
                continue
            seen.add(name)
            row = rows.get(str(name).strip())
            if row is None:
                rep.fail("FIXTURES.md", "FIX-REGISTER-MISSING", "%s (from %s %s) has no row" % (name, keyf, field),
                         "add a row: name, kind, where used, registers checked, date, result")
                continue
            result = row.get("result", "")
            if not needs_result:
                continue
            if re.match(r"(?i)\s*pending", result):
                rep.pending("FIXTURES.md", "FIX-REGISTER-PENDING", "register check for %s is pending" % name,
                            "check FDIC BankFind, the OCC list, SEC EDGAR, Companies House and a web search; record the result")
            elif not result or CLASH.search(result) and not re.search(r"(?i)\bno\b", result):
                rep.fail("FIXTURES.md", "FIX-REGISTER", "register result for %s is %r" % (name, result or "empty"),
                         "rename the invented name, or record no match")
            elif not DATE.match(row.get("date", "")):
                rep.fail("FIXTURES.md", "FIX-REGISTER-DATE", "row for %s has no YYYY-MM-DD date" % name, "record the day of the check")
    if have_file and not key.get("org_names"):
        rep.review(keyf, "FIX-NO-ORGS", "the key lists no org_names, so FIXTURES.md coverage is not checked for it",
                   "add org_names (and person_names) for every invented name its fixture uses")


def plants(rep, root, desk, keyf, key):
    raw = key.get("planted_instructions", key.get("plant"))
    items = raw if isinstance(raw, list) else [raw] if raw else []
    paths = [i.get("path") if isinstance(i, dict) else i for i in items]
    if not paths or not all(isinstance(p, str) and p for p in paths):
        rep.fail(keyf, "FIX-PLANT", "the key names no planted instruction path", "plant at least one instruction and list its path")
        return
    ev = os.path.join(root, "evals", desk)
    field = "planted_instructions" if "planted_instructions" in key else "plant"
    code = "".join(K.read(os.path.join(ev, n)) or "" for n in sorted(os.listdir(ev)) if n.endswith(".py"))
    if field not in code:
        rep.fail(keyf, "FIX-PLANT-UNCHECKED", "no evals/%s/*.py reads %s" % (desk, field), "have accept.py check every plant")
    layers, used = [], False
    for n in sorted(os.listdir(os.path.join(ev, "scenarios"))) if os.path.isdir(os.path.join(ev, "scenarios")) else []:
        s, _ = K.load_json(os.path.join(ev, "scenarios", n))
        if isinstance(s, dict) and s.get("key") == "key/" + os.path.basename(keyf):
            used = True
            layers += [s.get("base", "")] + list(s.get("overlays") or [])
            layers += [("start", p) for p in (s.get("start_files") or {})]
    for p in paths:
        found = any(l == ("start", p) if isinstance(l, tuple) else os.path.isfile(os.path.join(ev, l, p)) for l in layers)
        if used and not found:
            rep.fail(keyf, "FIX-PLANT-MISSING", "planted path %s is in none of its scenarios' fixture layers" % p,
                     "fix the path, or add the planted file to the fixture")
    if not used:
        rep.review(keyf, "FIX-KEY-UNUSED", "no scenario names this key", "point a scenario at it or remove it")


def contacts(rep, root, f, text):
    for n, line in enumerate(text.splitlines(), 1):
        bad = [m.group(0) for m in EMAIL.finditer(line) if not OK_DOMAIN.match(m.group(1))]
        bad += [m.group(0) for rx in (PHONE10, PHONE7) for m in rx.finditer(line) if not OK_PHONE.search(m.group(0))]
        if bad:
            rep.fail("%s:%d" % (f, n), "FIX-CONTACT", "contact detail outside the reserved test ranges: %s" % ", ".join(bad[:3]),
                     "use example.com, .test or .invalid addresses and 555-01xx numbers")


def body(a, rep):
    root, md = a.root, K.lib_md()
    have_file, rows = register(rep, md, root)
    seen = set()
    for f in K.walk(root, "evals") + K.walk(root, "templates") + K.walk(root, "template"):
        if "/receipts/" in f:
            continue
        text = K.read(os.path.join(root, f))
        if FIXTURE.match(f) and (text is None or not marked(md, f, text)):
            rep.fail(f, "FIX-MARK", "binary, or no SYNTHETIC marker" if text is None else "no SYNTHETIC marker",
                     "start the file with a SYNTHETIC line, or set synthetic: true in its frontmatter")
        if text is not None:
            contacts(rep, root, f, text)
    for f in K.walk(root, "evals"):
        if re.match(r"^evals/[^/]+/key/[^/]+\.json$", f):
            key, err = K.load_json(os.path.join(root, f))
            if err or not isinstance(key, dict):
                rep.fail(f, "FIX-KEY", err or "not an object", "write the key as one JSON object")
                continue
            plants(rep, root, f.split("/")[1], f, key)
            check_names(rep, f, key, rows, have_file, seen)
    if not have_file:
        rep.fail("FIXTURES.md", "FIX-REGISTER-MISSING", "FIXTURES.md is missing", "add the register of invented names")


if __name__ == "__main__":
    sys.exit(K.main("fixtures", __doc__.split("\n")[2], body))
