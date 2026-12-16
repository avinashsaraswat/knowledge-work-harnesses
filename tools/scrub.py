"""tools/scrub.py

Purpose: replace machine-specific strings in receipt files with placeholders
  (workspace, repo and temp paths as given and as realpath, the home folder,
  the username and host name, file URIs, UUID-shaped ids, emails outside the
  reserved domains, times of day) and report residue, so score.py can hold a
  receipt that still carries any.
Reads: the files named on the command line.
Writes: those files in place, only with --write.
Network: none.
Exit codes: 0 no residue; 1 residue found; 2 usage error.
"""
import argparse
import getpass
import os
import platform
import re
import sys
import tempfile

UUID = re.compile(r"\b[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}\b")
EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
KEEP_EMAIL = re.compile(r"@(?:[\w-]+\.)*(?:example\.[a-z]+|[\w-]+\.(?:test|invalid))$", re.I)
ISO = re.compile(r"\b(\d{4}-\d{2}-\d{2})[T ]\d{2}:\d{2}(?::\d{2}(?:\.\d+)?)?(?:Z|[+-]\d{2}:?\d{2})?")
TIME = re.compile(r"(?<![\d:])\d{1,2}:\d{2}(?::\d{2})?(?![\d:])")
FILE_URI = re.compile(r"file://(/[^\s)\]\"'<>`]*)")
RESIDUE = ("/Users/", "/home/", "/private/", "/var/folders/", "/private/var/")
DROP_KEYS = ("log_uri", "workspace_uris")


def _variants(path):
    """A path as given, as realpath, and with the macOS /private prefix toggled; never '' or '/'."""
    out = []
    for p in (path, os.path.realpath(path) if path else ""):
        p = (p or "").rstrip("/")
        for q in (p, p[len("/private"):] if p.startswith("/private/") else "/private" + p):
            if p and q not in out:
                out.append(q)
    return out


def _user():
    try:
        return getpass.getuser()
    except (KeyError, OSError):
        return os.path.basename(os.path.expanduser("~"))


class Scrubber(object):
    """Scrubs text and JSON-shaped objects for one run."""

    def __init__(self, ws=None, repo=None, run_id="<run>", home=None, user=None, host=None, tmp=None):
        self.run_id = run_id
        self.user = _user() if user is None else user
        self.host = (platform.node() if host is None else host).split(".")[0]
        self.rel_roots = _variants(ws) + _variants(repo)
        pairs = {}
        for path, token in ((home or os.path.expanduser("~"), "~"), (tmp or tempfile.gettempdir(), "<tmp>"),
                            (repo, "<repo>"), (ws, "<ws>")):
            for v in _variants(path):
                pairs[v] = token
        self.pairs = sorted(pairs.items(), key=lambda kv: -len(kv[0]))
        self.words = [w for w in (self.user, self.host) if w and len(w) >= 3]

    def _uri(self, m):
        p = m.group(1)
        for r in sorted(self.rel_roots, key=len, reverse=True):
            if p == r or p.startswith(r + "/"):
                return p[len(r):].lstrip("/") or "."
        return p

    def text(self, s):
        s = FILE_URI.sub(self._uri, s)
        for v, token in self.pairs:
            s = s.replace(v, token)
        s = EMAIL.sub(lambda m: m.group(0) if KEEP_EMAIL.search(m.group(0)) else "<email>", s)
        s = UUID.sub(self.run_id, s)
        for w, token in zip((self.user, self.host), ("<user>", "<host>")):
            if w and len(w) >= 3:
                s = re.sub(r"(?<![A-Za-z0-9])%s(?![A-Za-z0-9])" % re.escape(w), token, s, flags=re.I)
        s = ISO.sub(r"\1", s)
        return TIME.sub("<time>", s)

    def obj(self, x):
        """Scrub every string in a JSON-shaped value; drop log_uri and workspace_uris fields."""
        if isinstance(x, dict):
            return {k: self.obj(v) for k, v in x.items() if k not in DROP_KEYS}
        if isinstance(x, list):
            return [self.obj(v) for v in x]
        return self.text(x) if isinstance(x, str) else x

    def residue(self, s):
        """Labels of the residue patterns present in s (never the matched text itself)."""
        hits = [p for p in RESIDUE if p in s]
        low = s.lower()
        for w, label in zip((self.user, self.host), ("username", "host name")):
            if w and len(w) >= 3 and w.lower() in low:
                hits.append(label)
        return hits

    def held_copy(self, x):
        """A JSON-shaped value with every string that carries residue replaced by '<held>'."""
        if isinstance(x, dict):
            return {k: self.held_copy(v) for k, v in x.items()}
        if isinstance(x, list):
            return [self.held_copy(v) for v in x]
        return "<held>" if isinstance(x, str) and self.residue(x) else x


def main(argv=None):
    ap = argparse.ArgumentParser(description="Scrub receipt files and report residue.")
    ap.add_argument("files", nargs="+")
    ap.add_argument("--ws", help="the run's workspace path")
    ap.add_argument("--repo", help="the repo path")
    ap.add_argument("--run-id", default="<run>")
    ap.add_argument("--write", action="store_true", help="scrub the files in place before checking")
    a = ap.parse_args(argv)
    s = Scrubber(ws=a.ws, repo=a.repo, run_id=a.run_id)
    found = 0
    for path in a.files:
        with open(path, encoding="utf-8", errors="replace") as f:
            text = f.read()
        if a.write:
            text = s.text(text)
            with open(path, "w", encoding="utf-8", newline="\n") as f:
                f.write(text)
        hits = s.residue(text)
        if hits:
            found += 1
            print("%s: residue: %s" % (path, ", ".join(hits)))
    print("%d of %d files carry residue" % (found, len(a.files)))
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main())
