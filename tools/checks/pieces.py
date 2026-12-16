"""tools/checks/pieces.py

Purpose: each Sunday piece under pieces/ reruns offline and leaks nothing. pieces/README.md links every S## folder;
  each folder holds README.md, piece.json, try_this.py, receipts.md and expected/try_this.out; try_this.py with no
  arguments exits 0 and prints exactly that file, and figures.py prints each expected SVG, changing no file; every
  file is text (a PNG under figures/ excepted) with no scrub residue, no en or em dash and no product mark in its
  path; a piece README has the disclosure and, when it names Gemini or Antigravity, the trademark line; piece.json
  lists each folder under recorded/ once, and no other. A draft is PENDING, and FAIL under --release.
Reads: pieces/**; runs each piece's try_this.py and figures.py under this interpreter with -I.
Writes: nothing.
Network: none
Exit codes: 0 no FAIL; 1 at least one FAIL; 2 the check crashed.

The residue, phone and mark patterns are imported from receipts.py, fixtures.py and _structure_parts.py, so each
lives in one place. The dashes are written as escapes, so this file holds none.
"""
import getpass
import hashlib
import os
import re
import sys

sys.dont_write_bytecode = True  # leave no bytecode cache in the checkout
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _checklib as K  # noqa: E402
import _structure_parts as P  # noqa: E402
import fixtures as F  # noqa: E402
import prose as W  # noqa: E402
import receipts as R  # noqa: E402

ID = re.compile(r"^S\d{2}$")
DASH = re.compile("[\u2013\u2014]")
DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
NEED = ("README.md", "piece.json", "try_this.py", "receipts.md", "expected/try_this.out")
TOP_FILES, TOP_DIRS = {"README.md", "piece.json", "receipts.md", "CORRECTIONS.md"}, {"figures", "expected", "recorded"}
PNG = b"\x89PNG\r\n\x1a\n"


def tree(root):
    out = {}
    for f in K.walk(root, "pieces"):
        with open(os.path.join(root, f), "rb") as fh:
            out[f] = hashlib.sha256(fh.read()).hexdigest()
    return out


def scan(rep, root, f, user):
    """Text, residue, dashes, the line cap and the path mark for one file under pieces/."""
    if P.MARK.search(f[len("pieces/"):]):
        rep.fail(f, "PCS-MARK", "a file or folder name carries a product mark", "name it after the piece")
    text = K.read(os.path.join(root, f))
    if text is None:
        with open(os.path.join(root, f), "rb") as fh:
            png = fh.read(8) == PNG
        if not (png and "/figures/" in f and f.endswith(".png")):
            rep.fail(f, "PCS-TEXT", "binary file", "keep text only; a published figure may be a PNG under figures/")
        return
    lines = text.splitlines()
    if f.endswith(".md") and "/recorded/" not in f and len(lines) > 200:
        rep.fail(f, "PCS-LINES", "%d lines; the cap is 200" % len(lines), "split the file")
    for n, line in enumerate(lines, 1):
        hits = [why for rx, why in R.RESIDUE if rx.search(line)]
        hits += ["an email address"] if any(not R.OK_MAIL.search(m) for m in R.EMAIL.findall(line)) else []
        hits += ["a phone number"] if any(not F.OK_PHONE.search(m.group(0)) for rx in (F.PHONE10, F.PHONE7)
                                          for m in rx.finditer(line)) else []
        hits += ["the local user name"] if user and re.search(r"\b%s\b" % re.escape(user), line, re.I) else []
        if hits:
            rep.fail("%s:%d" % (f, n), "PCS-RESIDUE", "residue: %s" % ", ".join(hits), "scrub it and list the change in receipts.md")
        if DASH.search(line):
            rep.fail("%s:%d" % (f, n), "PCS-DASH", "an en or em dash", "use a comma, a full stop or a hyphen")


def manifest(rep, root, piece):
    where = "pieces/%s/piece.json" % piece
    m, err = K.load_json(os.path.join(root, where))
    if err or not isinstance(m, dict):
        return rep.fail(where, "PCS-MANIFEST", err or "not an object", "write id, publish_date, status, title, post_url, pins")
    pins = m.get("pins") if isinstance(m.get("pins"), list) else None
    bad = [k for k, ok in (("id", m.get("id") == piece), ("publish_date", DATE.match(str(m.get("publish_date", "")))),
                           ("status", m.get("status") in ("draft", "published")), ("title", isinstance(m.get("title"), str)),
                           ("post_url", m.get("post_url") is None or str(m.get("post_url")).startswith("https://")),
                           ("pins", pins is not None and all(isinstance(p, dict) and re.match(r"^[0-9a-f]{40}$", str(p.get("commit")))
                                                             and str(p.get("repo", "")).startswith("https://") for p in pins)))
           if not ok]
    if bad:
        rep.fail(where, "PCS-MANIFEST", "bad or missing: %s" % ", ".join(bad), "id equals the folder; dates only; pins carry repo and a 40-hex commit")
    rec, d = m.get("recorded") if isinstance(m.get("recorded"), list) else [], os.path.join(root, "pieces", piece, "recorded")
    listed = [str(r.get("folder")) if isinstance(r, dict) else repr(r) for r in rec]
    have = {"recorded/" + n for n in os.listdir(d) if os.path.isdir(os.path.join(d, n))} if os.path.isdir(d) else set()
    for f in sorted(set(listed) | have):
        n = listed.count(f)
        why = "not listed" if not n else "listed but missing" if f not in have else "listed %d times" % n if n > 1 else ""
        if why:
            rep.fail(where, "PCS-RECORDED", "%s: %s" % (f, why), "list each folder under recorded/ once in piece.json's recorded")
    if m.get("status") == "published" and not m.get("post_url"):
        rep.fail(where, "PCS-DRAFT", "published with no post_url", "add the post's link")
    elif m.get("status") == "draft":
        rep.pending(where, "PCS-DRAFT", "draft; the post is not live", "on publication set status published and post_url")


def runs(rep, root, piece):
    d = os.path.join(root, "pieces", piece)
    jobs = [("try_this.py", [], "expected/try_this.out")]
    exp = os.path.join(d, "expected")
    for n in sorted(os.listdir(exp)) if os.path.isdir(exp) else []:
        if re.match(r"^f\d+-[a-z0-9-]+\.svg$", n):
            jobs.append(("figures.py", [n.split("-")[0]], "expected/" + n))
    for script, argv, want in jobs:
        where = "pieces/%s/%s" % (piece, script)
        if not os.path.isfile(os.path.join(d, script)):
            rep.fail(where, "PCS-RUN", "missing, yet %s exists" % want, "add the script or remove the expected file")
            continue
        code, out, err = K.run_py(os.path.join(d, script), argv, cwd=root, timeout=60)
        expected = K.read(os.path.join(d, want))
        if code != 0:
            why = next((x.strip() for x in out.splitlines() if x.rstrip().endswith("FAIL")), K.last_line(err))
            rep.fail(where, "PCS-RUN", "%s exits %s: %s" % (" ".join([script] + argv), code, why[:160]), "run it alone and fix it")
        elif out != expected:
            got, have = out.splitlines(), (expected or "").splitlines()
            i = next((i for i, (a, b) in enumerate(zip(got, have)) if a != b), min(len(got), len(have)))
            rep.fail(where, "PCS-RUN", "output differs from %s at line %d" % (want, i + 1),
                     "fix the script or the data, or regenerate %s and review the diff" % want)


def body(a, rep):
    root = a.root
    if not os.path.isdir(os.path.join(root, "pieces")):
        return
    user = getpass.getuser() if a.mode != "ci" else None
    before = tree(root)
    index = K.read(os.path.join(root, "pieces", "README.md"))
    if index is None:
        rep.fail("pieces/README.md", "PCS-INDEX", "missing", "add the convention and the index of pieces")
    pieces = []
    for n in sorted(os.listdir(os.path.join(root, "pieces"))):
        full = os.path.join(root, "pieces", n)
        if n in K.SKIP_FILES or n == "README.md":
            continue
        if not (os.path.isdir(full) and ID.match(n)):
            rep.fail("pieces/" + n, "PCS-LAYOUT", "pieces/ holds README.md and S## folders only", "move or rename it")
            continue
        pieces.append(n)
        if index is not None and "%s/README.md" % n not in index:
            rep.fail("pieces/README.md", "PCS-INDEX", "does not link %s/README.md" % n, "add a row for the piece")
    for p in pieces:
        d = os.path.join(root, "pieces", p)
        for need in NEED:
            if not os.path.isfile(os.path.join(d, need)):
                rep.fail("pieces/%s/%s" % (p, need), "PCS-LAYOUT", "missing", "every piece has %s" % ", ".join(NEED))
        for n in sorted(os.listdir(d)):
            ok = n in TOP_DIRS if os.path.isdir(os.path.join(d, n)) else (n in TOP_FILES or n.endswith(".py") or n in K.SKIP_FILES)
            if not ok:
                rep.fail("pieces/%s/%s" % (p, n), "PCS-LAYOUT", "not part of a piece folder",
                         "keep README.md, piece.json, receipts.md, CORRECTIONS.md, *.py, figures/, expected/, recorded/")
        readme = K.read(os.path.join(d, "README.md")) or ""
        if "Views are my own" not in readme:
            rep.fail("pieces/%s/README.md" % p, "PCS-FOOTER", "no disclosure line", "end with the piece's disclosure")
        if re.search(r"gemini|antigravity", readme, re.I) and W.FOOTER not in readme:
            rep.fail("pieces/%s/README.md" % p, "PCS-FOOTER", "names Gemini or Antigravity without the trademark line", "add: %s" % W.FOOTER)
        manifest(rep, root, p)
        runs(rep, root, p)
    for f in K.walk(root, "pieces"):
        scan(rep, root, f, user)
    after = tree(root)
    for f in sorted(set(before) | set(after)):
        if before.get(f) != after.get(f):
            rep.fail(f, "PCS-WRITE", "changed while the piece scripts ran", "a piece script writes nothing")


if __name__ == "__main__":
    sys.exit(K.main("pieces", __doc__.split("\n")[2], body))
