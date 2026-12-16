"""tools/checks/links.py

Purpose: every relative Markdown link, image and wikilink in the repo's own Markdown resolves to
  a file or folder in the repo, with the exact case (CI runs on a case-sensitive file system).
  Fixtures, goldens, hook-case data, receipts and a piece's recorded output are data and are not checked here.
Reads: every *.md file outside evals/*/fixture*, evals/*/selftest, evals/*/hook-cases,
  evals/*/receipts and pieces/*/recorded.
Writes: nothing.
Network: none
Exit codes: 0 no FAIL; 1 at least one FAIL; 2 the check crashed.
"""
import os
import re
import sys

sys.dont_write_bytecode = True  # leave no bytecode cache in the checkout
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _checklib as K  # noqa: E402

DATA = re.compile(r"^(evals/[^/]+/(fixture[^/]*|selftest|hook-cases|receipts)|pieces/[^/]+/recorded|recipes/[^/]+/case)/")
LINK = re.compile(r"!?\[(?:[^\]\\]|\\.)*\]\(\s*(<[^>]*>|[^)\s]+)(?:\s+(?:\"[^\"]*\"|'[^']*'))?\s*\)")
REF = re.compile(r"^ {0,3}\[[^\]]+\]:\s*(<[^>]*>|\S+)")
WIKI = re.compile(r"\[\[([^\]|#]*)(?:#[^\]|]*)?(?:\|[^\]]*)?\]\]")
FENCE = re.compile(r"^ {0,3}(`{3,}|~{3,})")
SCHEME = re.compile(r"^[A-Za-z][A-Za-z0-9+.-]*:")


def prose_lines(text):
    """(line number, line) outside fenced code, with inline code spans blanked."""
    fence = None
    for n, line in enumerate(text.splitlines(), 1):
        m = FENCE.match(line)
        if fence:
            if m and m.group(1)[0] == fence[0] and len(m.group(1)) >= len(fence):
                fence = None
            continue
        if m:
            fence = m.group(1)
            continue
        yield n, re.sub(r"(`+)(.+?)\1", lambda x: " " * len(x.group(0)), line)


def exact(root, relpath):
    """True when every component of relpath exists under root with this exact case."""
    here = root
    for part in [p for p in relpath.split("/") if p not in ("", ".")]:
        if part == "..":
            here = os.path.dirname(here)
            continue
        try:
            names = os.listdir(here)
        except OSError:
            return False
        if part not in names:
            return False
        here = os.path.join(here, part)
    return True


def unquote(s):
    return re.sub(r"%([0-9A-Fa-f]{2})", lambda m: chr(int(m.group(1), 16)), s)


def check_target(rep, root, f, n, target, names):
    t = target[1:-1] if target.startswith("<") and target.endswith(">") else target
    if not t or t.startswith("#") or SCHEME.match(t) or re.search(r"[<>{}*\[\]]", t):
        return
    path = unquote(t.split("#")[0].split("?")[0])
    if not path:
        return
    full = os.path.normpath(os.path.join(root, path.lstrip("/")) if path.startswith("/")
                            else os.path.join(root, os.path.dirname(f), path))
    relp = K.rel(root, full)
    if relp.startswith(".."):
        rep.fail("%s:%d" % (f, n), "LNK-OUTSIDE", "link %r leaves the repo" % target, "link inside the repo, or use a full URL")
    elif not exact(root, relp):
        rep.fail("%s:%d" % (f, n), "LNK-BROKEN", "link %r resolves to %s, which does not exist (case counts)" % (target, relp),
                 "fix the path, or add the file")


def check_wiki(rep, root, f, n, target, names):
    t = target.strip()
    if not t:
        rep.fail("%s:%d" % (f, n), "LNK-WIKI", "empty wikilink", "name a note")
        return
    if "/" in t:
        cands = [t, t + ".md"]
        if any(exact(root, os.path.normpath(os.path.join(os.path.dirname(f), c))) or exact(root, c) for c in cands):
            return
    elif t in names or t + ".md" in names:
        return
    rep.fail("%s:%d" % (f, n), "LNK-WIKI", "wikilink [[%s]] matches no file" % t, "use the note's exact file name")


def body(a, rep):
    root = a.root
    files = K.walk(root)
    names = {os.path.basename(f) for f in files} | {os.path.basename(f)[:-3] for f in files if f.endswith(".md")}
    for f in files:
        if not f.endswith(".md") or DATA.match(f):
            continue
        text = K.read(os.path.join(root, f)) or ""
        for n, line in prose_lines(text):
            for m in LINK.finditer(line):
                check_target(rep, root, f, n, m.group(1), names)
            m = REF.match(line)
            if m:
                check_target(rep, root, f, n, m.group(1), names)
            for m in WIKI.finditer(line):
                check_wiki(rep, root, f, n, m.group(1), names)


if __name__ == "__main__":
    sys.exit(K.main("links", __doc__.split("\n")[2], body))
