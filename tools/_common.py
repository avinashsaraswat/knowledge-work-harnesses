"""tools/_common.py

Purpose: shared helpers for the run and receipt tools: repo paths, loading a
  sibling module by path, JSON and hashing helpers, desk content hashes, the
  batch lookup, git, the agy flags of the command in docs/receipts.md (The command), the
  Wilson interval, and check_schema (from _receipt.py) for the checks.
Reads: only the files a caller names.
Writes: only the files a caller asks write_text or write_json to write.
Network: none.
Exit codes: none; this module is imported, never run.
"""
import datetime
import glob
import hashlib
import importlib.util
import json
import math
import os
import re
import subprocess
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SKIP = {"__pycache__", ".DS_Store", ".git"}
STATE = ".desk/state"
SURFACE = "Antigravity CLI, headless"
RUN_BY = "the author, in his own terminal"
MODEL = re.compile(r"^gemini-(?:4-neon|4-argon|3\.8-flash|3\.6-flash|3-(?:pro|flash)|2\.5-(?:pro|flash)|2\.0-flash|synthetic)(?:-[a-z0-9.]+)*$")
DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
ISOLATED_GIT = {"GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1"}


class Refused(Exception):
    """A tool declines to act; the message says why."""


def load(name, path=None):
    """Load tools/<name>.py, or path, once, as module kwh_<name>."""
    key = "kwh_" + name
    if key not in sys.modules:
        spec = importlib.util.spec_from_file_location(key, path or os.path.join(REPO, "tools", name + ".py"))
        sys.modules[key] = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(sys.modules[key])
    return sys.modules[key]


def read_json(path, default=None):
    if default is not None and not os.path.exists(path):
        return default
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def read_text(path, default=None):
    if default is not None and not os.path.exists(path):
        return default
    with open(path, encoding="utf-8", errors="replace") as f:
        return f.read()


def write_text(path, text):
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)


def dumps(obj):
    return json.dumps(obj, indent=2, ensure_ascii=False) + "\n"


def write_json(path, obj):
    write_text(path, dumps(obj))


def sha256_bytes(data):
    return hashlib.sha256(data).hexdigest()


def sha256_file(path):
    with open(path, "rb") as f:
        return sha256_bytes(f.read())


def tree_files(root, skip_state=False):
    """Sorted POSIX paths of the regular files under root, without SKIP names, *.pyc or symlinks."""
    out = []
    for d, dirs, files in os.walk(root):
        rel = os.path.relpath(d, root).replace(os.sep, "/")
        rel = "" if rel == "." else rel + "/"
        dirs[:] = sorted(x for x in dirs if x not in SKIP and not (skip_state and rel + x == STATE))
        for fn in files:
            p = os.path.join(d, fn)
            if fn not in SKIP and not fn.endswith(".pyc") and os.path.isfile(p) and not os.path.islink(p):
                out.append(rel + fn)
    return sorted(out)


def manifest(root):
    """{relpath: sha256} for a workspace, without .git/ and .desk/state/."""
    return {p: sha256_file(os.path.join(root, p)) for p in tree_files(root, skip_state=True)}


def tree_hash(root, prefix=""):
    """sha256 over sorted '<file sha256>  <relpath>' lines; prefix keeps paths whose first segment starts with it."""
    lines = ["%s  %s\n" % (sha256_file(os.path.join(root, p)), p)
             for p in tree_files(root) if p.split("/")[0].startswith(prefix)]
    return sha256_bytes("".join(lines).encode("utf-8"))


def canon_hash(obj):
    return sha256_bytes(json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8"))


def desk_paths(desk, repo=None):
    repo = repo or REPO
    return os.path.join(repo, "plugins", desk), os.path.join(repo, "evals", desk)


def desk_version(desk, repo=None):
    return str(read_json(os.path.join(desk_paths(desk, repo)[0], "plugin.json")).get("version", ""))


def desk_hashes(desk, repo=None):
    """The content hashes FROZEN.json, declarations and run_batch.py compare; accept covers every evals/<desk>/*.py."""
    plug, ev = desk_paths(desk, repo)
    for need in (plug, os.path.join(ev, "accept.py"), os.path.join(ev, "desk.json")):
        if not os.path.exists(need):
            raise Refused("missing %s" % os.path.relpath(need, repo or REPO))

    def group(sub):
        d = os.path.join(ev, sub)
        return {sub + "/" + p: sha256_file(os.path.join(d, p)) for p in tree_files(d)} if os.path.isdir(d) else {}
    code = "".join("%s  %s\n" % (sha256_file(os.path.join(ev, p)), p) for p in tree_files(ev) if "/" not in p and p.endswith(".py"))
    return {"plugin_tree": tree_hash(plug), "fixture_tree": tree_hash(ev, "fixture"),
            "accept": sha256_bytes(code.encode("utf-8")), "keys": group("key"),
            "prompts": group("prompts"), "scenarios": group("scenarios"),
            "bars": canon_hash(read_json(os.path.join(ev, "desk.json")).get("bars", {}))}


def hash_diff(a, b):
    return sorted(k for k in set(a) | set(b) if a.get(k) != b.get(k))


def find_batch(batch_id, repo=None):
    """(desk, path, declaration) for a batch id; batch ids are unique across desks."""
    hits = sorted(glob.glob(os.path.join(repo or REPO, "evals", "*", "batches", batch_id + ".json")))
    if len(hits) != 1:
        raise Refused("%s declaration for batch %s" % ("no" if not hits else "more than one", batch_id))
    return os.path.basename(os.path.dirname(os.path.dirname(hits[0]))), hits[0], read_json(hits[0])


def git(args, cwd, env=None, check=True, isolated=False):
    e = dict(os.environ)
    e.update(ISOLATED_GIT if isolated else {})
    e.update(env or {})
    p = subprocess.run(["git"] + list(args), cwd=cwd, env=e, capture_output=True, text=True)
    if check and p.returncode != 0:
        raise RuntimeError("git %s failed: %s" % (args[0], (p.stderr or p.stdout).strip()[:300]))
    return p


def agy_flags(model, timeout="20m"):
    """The flags of the command in docs/receipts.md (The command), after -p <prompt>."""
    return ["--model", model, "--mode", "accept-edits", "--sandbox", "--print-timeout", timeout,
            "--output-format", "stream-json"]


def seconds(spec):
    m = re.match(r"^(\d+)([smh]?)$", str(spec).strip())
    if not m:
        raise ValueError("bad timeout %r; use forms such as 20m or 300s" % spec)
    return int(m.group(1)) * {"": 1, "s": 1, "m": 60, "h": 3600}[m.group(2)]


def version_of(text):
    """The version label agy --version prints (x.y.z plus any suffix), as tools/probe.py reads it; or ''."""
    m = re.search(r"\d+\.\d+\.\d+[\w.+-]*", text or "")
    return m.group(0) if m else ""


def today():
    return datetime.date.today().isoformat()


def wilson(k, n, z=1.96):
    if n <= 0:
        return 0.0, 0.0
    p, d = float(k) / n, 1 + z * z / n
    c, h = (p + z * z / (2 * n)) / d, z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return max(0.0, c - h), min(1.0, c + h)


def k_of_n(k, n):
    lo, hi = wilson(k, n)
    return "%d of %d (Wilson 95%%: %.2f to %.2f)" % (k, n, lo, hi)


def check_schema(schema, obj, at="$"):
    """The JSON Schema subset check (it lives in tools/_receipt.py); returns a list of errors."""
    return load("_receipt").check_schema(schema, obj, at)
