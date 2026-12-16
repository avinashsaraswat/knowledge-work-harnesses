"""Fixed system-temp bounds, fail-closed directory walks, read-time path checks, and sign-off detector.

Purpose: build the allowed temp-folder list strictly from fixed OS temp directories (ignoring TMPDIR
  when it points inside the home folder), fail closed on unreadable directories, re-verify realpath
  and inode identity at the moment every file is read, and detect blank sign-offs in desks/recipes.
Reads: directory metadata and bounded files inside this repository or fixed system temp roots.
Writes: nothing.
Network: none
Exit codes: none; library module imported by lib/artpack_ws.py and tools/_art_site.py.
"""
import os
import re
import sys

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import md as M  # noqa: E402

FIXED_TEMP_CANDIDATES = ("/tmp", "/var/tmp", "/usr/tmp", "/var/folders", "/private/tmp", "/private/var/tmp", "/private/var/folders")
SIGNOFF_HDR_RE = re.compile(
    r"(?:\b(?:sign-?off|approvals?|examiner status)\b|^\d+[.)]?\s*(?:conclusion|deficiency)\b|\(for the (?:tester|reviewer|auditor|owner|examiner|controller)\))",
    re.I,
)
DRAFT_BANNER_RE = re.compile(
    r"(?:\bPREPARED BY AGENT,\s*NOT CONCLUDED\b|^Draft for the (?:tester|Controller)'s review\b|^Draft for review by the workbook owner\b)",
    re.I | re.M,
)
BRACKET_PLACEHOLDER_RE = re.compile(r"\[[^\]\n]{1,120}\]")
PENDING_PROSE_RE = re.compile(r"(?:\bdraft waiting on review\b|\bnot concluded\b|\bno examiner status recorded\b)", re.I)
EMPTY_KV_RE = re.compile(r"^[ \t>*_-]*[A-Za-z][A-Za-z0-9 _/-]{1,40}:[ \t]*$")
BLANK_WORDS = {"", "-", "\u2013", "\u2014", "tbd", "todo", "n/a", "none", "pending", "unsigned", "blank"}


def inside(child, parent):
    p = parent.rstrip(os.sep) or os.sep
    return p != os.sep and (child == p or child.startswith(p + os.sep))


def system_temp_roots(real_home=None):
    home = real_home or os.path.realpath(os.path.expanduser("~"))
    cands = list(FIXED_TEMP_CANDIDATES)
    if hasattr(os, "confstr") and "CS_DARWIN_USER_TEMP_DIR" in getattr(os, "confstr_names", {}):
        try:
            cands.append(os.confstr("CS_DARWIN_USER_TEMP_DIR"))
        except (ValueError, OSError):
            pass
    roots = []
    for raw in cands:
        if not raw or not os.path.isdir(raw):
            continue
        rp = os.path.realpath(raw)
        if rp == os.sep or rp == home or home.startswith(rp.rstrip(os.sep) + os.sep) or inside(rp, home):
            continue
        if rp not in roots:
            roots.append(rp)
    return roots


def safe_temp_base():
    roots = system_temp_roots()
    for r in roots:
        if os.access(r, os.W_OK | os.X_OK):
            return r
    return "/tmp"


def _assert_allowed_root(real_target, raw_label, repo_root=REPO):
    real_home = os.path.realpath(os.path.expanduser("~"))
    real_repo = os.path.realpath(repo_root)
    if real_target == os.sep or real_target == real_home or real_home.startswith(real_target.rstrip(os.sep) + os.sep):
        raise ValueError("refused /, home directory, or ancestor of home as source: %s" % raw_label)
    if inside(real_target, real_repo):
        return
    if inside(real_target, real_home):
        raise ValueError("refused source inside home directory outside repository (TMPDIR inside home is ignored): %s" % raw_label)
    if not any(inside(real_target, tr) for tr in system_temp_roots(real_home)):
        raise ValueError("source must reside inside this repository or a fixed system temp folder: %s" % raw_label)


def raise_walk_error(err):
    raise ValueError("unreadable directory inside source: %s" % err)


def check_source_bounds(src_path, repo_root=REPO):
    if not src_path or not os.path.lexists(src_path):
        raise ValueError("source path does not exist: %r" % (src_path,))
    real_src = os.path.realpath(os.path.abspath(src_path))
    _assert_allowed_root(real_src, src_path, repo_root=repo_root)
    try:
        st_root = os.stat(real_src)
    except OSError as exc:
        raise ValueError("unreadable source path %s: %s" % (src_path, exc))
    if os.path.isdir(real_src):
        try:
            os.listdir(real_src)
        except OSError as exc:
            raise ValueError("unreadable source directory %s: %s" % (src_path, exc))
        for cur, dirs, files in os.walk(real_src, onerror=raise_walk_error):
            for name in list(dirs) + list(files):
                entry = os.path.join(cur, name)
                target = os.path.realpath(entry)
                if not inside(target, real_src):
                    raise ValueError("file or link real path leaves source (%s -> %s)" % (entry, target))
                try:
                    os.stat(target)
                except OSError as exc:
                    raise ValueError("unreadable or broken entry in source (%s): %s" % (entry, exc))
    elif not st_root.st_mode:
        raise ValueError("invalid source file: %s" % src_path)
    return real_src


def read_bounded_bytes(path, source_bound, repo_root=REPO):
    real_bound = os.path.realpath(os.path.abspath(source_bound))
    _assert_allowed_root(real_bound, source_bound, repo_root=repo_root)
    abs_p = os.path.abspath(path)
    real_p = os.path.realpath(abs_p)
    if not inside(real_p, real_bound):
        raise ValueError("file real path leaves source at read time (%s -> %s)" % (path, real_p))
    _assert_allowed_root(real_p, path, repo_root=repo_root)
    try:
        fd = os.open(real_p, os.O_RDONLY)
    except OSError as exc:
        raise ValueError("unreadable file in source (%s): %s" % (path, exc))
    try:
        st1 = os.fstat(fd)
        real_p2 = os.path.realpath(abs_p)
        st2 = os.stat(real_p2)
        if not inside(real_p2, real_bound) or (st1.st_dev, st1.st_ino) != (st2.st_dev, st2.st_ino):
            raise ValueError("file path changed or escaped source during read: %s" % path)
        with os.fdopen(fd, "rb") as fh:
            fd = -1
            return fh.read()
    finally:
        if fd >= 0:
            os.close(fd)


def read_bounded_text(path, source_bound, repo_root=REPO):
    return read_bounded_bytes(path, source_bound, repo_root=repo_root).decode("utf-8")


def _cell_blank_or_placeholder(cell):
    c = (cell or "").strip().strip("`*_")
    return c.lower().rstrip(".") in BLANK_WORDS or (c.startswith("[") and c.endswith("]")) or bool(BRACKET_PLACEHOLDER_RE.search(c))


def detect_signoff_rulings(md_text):
    out = []
    if DRAFT_BANNER_RE.search(md_text or ""):
        out.append({"id": "signoff:draft-banner", "prompt": "Workpaper carries an unconcluded draft banner.", "status": "OPEN", "signature_token": None})
    lines, hs = M._lines(md_text or ""), M.headings(md_text or "")
    for idx, (lv, name, lno) in enumerate(hs):
        norm_h = re.sub(r"\s+", " ", name.strip())
        if not SIGNOFF_HDR_RE.search(norm_h):
            continue
        stop = next((m for lv2, _, m in hs[idx + 1:] if lv2 <= lv), len(lines) + 1)
        sec_raw = re.sub(r"<!--[\s\S]*?-->", "", "\n".join(lines[lno:stop - 1]))
        slug = re.sub(r"[^a-z0-9]+", "-", norm_h.lower()).strip("-") or "signoff"
        tabs = M.tables("# sec\n" + sec_raw)
        if tabs:
            table_open = False
            for t in tabs:
                if not t["rows"]:
                    table_open = True
                for r in t["rows"]:
                    vals = r[1:] if len(r) >= 2 else r
                    if not vals or any(_cell_blank_or_placeholder(v) for v in vals):
                        table_open = True
            if table_open:
                out.append({"id": "signoff:" + slug, "prompt": "Human sign-off table '%s' has blank or placeholder fields." % norm_h, "status": "OPEN", "signature_token": None})
            else:
                tok = " | ".join(t["rows"][0])[:80]
                out.append({"id": "signoff:" + slug, "prompt": "Human sign-off recorded in '%s'." % norm_h, "status": "SIGNED", "signature_token": tok})
            continue
        c_lines = [ln.strip() for ln in sec_raw.splitlines() if ln.strip() and not re.match(r"^(?:---+|\*\*\*+|___+)$", ln.strip())]
        joined = "\n".join(c_lines)
        is_blank = (not c_lines) or (joined.strip(" .-*_").lower() in BLANK_WORDS)
        has_pending = bool(PENDING_PROSE_RE.search(joined)) or bool(BRACKET_PLACEHOLDER_RE.search(joined)) or any(EMPTY_KV_RE.match(ln) for ln in c_lines)
        if is_blank or has_pending:
            out.append({"id": "signoff:" + slug, "prompt": "Human sign-off section '%s' is blank or pending." % norm_h, "status": "OPEN", "signature_token": None})
        else:
            out.append({"id": "signoff:" + slug, "prompt": "Human sign-off recorded in '%s'." % norm_h, "status": "SIGNED", "signature_token": c_lines[0][:80]})
    return out
