"""tools/checks/_checklib.py

Purpose: shared parts of the public check suite: arguments, the one-line finding format,
  repo walking, text and JSON reading, running a repo script under this interpreter, git,
  and loading lib/md.py and tools/_common.py from this checkout.
Reads: only the files a caller names.
Writes: nothing; temporary folders belong to the caller.
Network: none
Exit codes: none; it is imported by the checks, never run.

Finding line: SEVERITY | check | path | CODE | message | fix: what to do
Severities: FAIL fails the run; PENDING and OPEN wait on the author and become FAIL under
--release; REVIEW needs a person and never fails; INFO says what was skipped.
"""
import argparse
import json
import os
import subprocess
import sys
import traceback

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))
SKIP_DIRS = {".git", ".runs", "__pycache__"}
SKIP_FILES = {".DS_Store"}
ORDER = ("FAIL", "PENDING", "OPEN", "REVIEW", "INFO")


def args(desc):
    p = argparse.ArgumentParser(description=desc)
    p.add_argument("--root", default=REPO, help="repo root to check (default: this checkout)")
    p.add_argument("--mode", choices=("build", "ci", "release"), default="build")
    p.add_argument("--base", default="none", help="git base for append-only checks, or none")
    a = p.parse_args()
    a.root = os.path.realpath(a.root)
    return a


class Reporter:
    def __init__(self, check, mode):
        self.check, self.mode, self.rows = check, mode, []

    def add(self, sev, path, code, msg, fix):
        if sev in ("PENDING", "OPEN") and self.mode == "release":
            msg = "%s (%s is not allowed under --release)" % (msg, sev)
            sev = "FAIL"
        clean = [str(x).replace("\n", " ").strip() for x in (path or "-", code, msg, fix)]
        self.rows.append((sev,) + tuple(clean))

    def fail(self, path, code, msg, fix):
        self.add("FAIL", path, code, msg, fix)

    def review(self, path, code, msg, fix):
        self.add("REVIEW", path, code, msg, fix)

    def pending(self, path, code, msg, fix):
        self.add("PENDING", path, code, msg, fix)

    def open_run(self, path, code, msg, fix):
        self.add("OPEN", path, code, msg, fix)

    def info(self, path, code, msg, fix="none needed"):
        self.add("INFO", path, code, msg, fix)

    def done(self):
        for sev, path, code, msg, fix in self.rows:
            print("%s | %s | %s | %s | %s | fix: %s" % (sev, self.check, path, code, msg, fix))
        counts = [(s, sum(1 for r in self.rows if r[0] == s)) for s in ORDER]
        print("%s: %s" % (self.check, ", ".join("%d %s" % (n, s) for s, n in counts if n) or "clean"))
        return 1 if any(r[0] == "FAIL" for r in self.rows) else 0


def main(check, desc, body):
    """Parse arguments, run body(args, reporter), print findings, return the exit code."""
    a = args(desc)
    rep = Reporter(check, a.mode)
    try:
        body(a, rep)
    except Exception as exc:  # a crash in a check is a finding, never a silent pass
        traceback.print_exc()
        rep.fail("-", "INTERNAL", "%s crashed: %s: %s" % (check, type(exc).__name__, exc),
                 "rerun this check alone; the traceback is on stderr")
        rep.done()
        return 2
    return rep.done()


def rel(root, path):
    return os.path.relpath(path, root).replace(os.sep, "/")


def walk(root, top="", skip=()):
    """Sorted repo-relative POSIX paths of regular files under root/top."""
    out, base = [], os.path.join(root, top) if top else root
    for d, dirs, files in os.walk(base):
        dirs[:] = sorted(x for x in dirs if x not in SKIP_DIRS)
        for f in files:
            p = os.path.join(d, f)
            r = rel(root, p)
            if f in SKIP_FILES or f.endswith(".pyc") or os.path.islink(p):
                continue
            if not any(r == s or r.startswith(s.rstrip("/") + "/") for s in skip):
                out.append(r)
    return sorted(out)


def read(path):
    """Text of a file, or None when it is missing, binary or not UTF-8."""
    try:
        with open(path, "rb") as f:
            data = f.read()
    except OSError:
        return None
    if b"\0" in data[:8192]:
        return None
    try:
        return data.decode("utf-8")
    except UnicodeDecodeError:
        return None


def load_json(path):
    """(object, None) or (None, reason)."""
    text = read(path)
    if text is None:
        return None, "missing or not UTF-8 text"
    try:
        return json.loads(text), None
    except ValueError as exc:
        return None, "does not parse as JSON: %s" % exc


def desks(root):
    """Desk names: folders under plugins/ and evals/."""
    names = set()
    for top in ("plugins", "evals"):
        d = os.path.join(root, top)
        if os.path.isdir(d):
            names |= {n for n in os.listdir(d) if os.path.isdir(os.path.join(d, n)) and n not in SKIP_DIRS}
    return sorted(names)


def run_py(script, argv, cwd, timeout=120, stdin=None):
    """Run a repo script under this interpreter with -I; returns (code, stdout, stderr)."""
    try:
        p = subprocess.run([sys.executable, "-I", script] + list(argv), cwd=cwd, input=stdin,
                           capture_output=True, text=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        return 124, "", "timed out after %ss" % timeout
    return p.returncode, p.stdout, p.stderr


def git(root, *argv):
    """(code, stdout) of a read-only git command in root; code 127 when git is missing."""
    try:
        p = subprocess.run(["git", "-C", root] + list(argv), capture_output=True, text=True, timeout=60)
    except (OSError, subprocess.TimeoutExpired):
        return 127, ""
    return p.returncode, p.stdout


def last_line(text):
    """The last non-empty line of a command's output, which names the error in a traceback."""
    lines = [x.strip() for x in (text or "").splitlines() if x.strip()]
    return lines[-1][:200] if lines else "no output"


def lib_md():
    """lib/md.py from this checkout (pinned interface: parse_frontmatter, tables, section)."""
    sys.path.insert(0, os.path.join(REPO, "lib"))
    import md
    return md


def tools_common():
    """tools/_common.py from this checkout (desk_hashes, check_schema), or None."""
    sys.path.insert(0, os.path.join(REPO, "tools"))
    try:
        import _common
    except Exception:
        return None
    return _common


def split_frontmatter(text):
    """(frontmatter text or None, body text) for a file whose first line is ---."""
    lines = text.lstrip("﻿").replace("\r\n", "\n").split("\n")
    if not lines or lines[0].rstrip() != "---":
        return None, text
    for i in range(1, len(lines)):
        if lines[i].rstrip() == "---":
            return "\n".join(lines[:i + 1]), "\n".join(lines[i + 1:])
    return None, text


def open_or_held(rep, desk, bid, run, decl):
    path = "evals/%s/receipts/%s/%s/" % (desk, bid, run)
    if run in set(decl.get("security_held", [])):
        return rep.info(path, "RCP-HELD", "held for a private security report; counted as not passed, not published")
    rep.open_run(path, "RCP-OPEN", "declared run has no receipt yet", "run python3 -I tools/run_batch.py %s" % bid)
