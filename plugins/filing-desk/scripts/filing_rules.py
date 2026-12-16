#!/usr/bin/env python3
"""Filing-desk rules: the log's content check for the gate, and the stop checks FS1-FS5.

Purpose: content_check (code G4f) for _gate.main, plus the helpers new_job.py and stopcheck.py
  share: the workspace manifest, the baseline record and the five stop checks.
Reads: the opted-in workspace's files, .desk/filing-desk.json and .desk/baseline.json.
Writes: nothing.
Network: none
Exit codes: none; this file is a module.
"""
import collections
import hashlib
import json
import os
import re
from pathlib import Path

import _linkcheck
import _md

OPT_IN = os.path.join(".desk", "filing-desk.json")
BASELINE = os.path.join(".desk", "baseline.json")
SKIP_TOP = {".git", ".desk", ".agents"}  # the gate protects .desk and .agents; .git is the stager's
SKIP_ANY = {"__pycache__", ".DS_Store"}
HEADING = re.compile(r"^## \[", re.M)
R_G4F = "The log is append-only: write it with Append, or keep every earlier byte."


def content_check(check, rel_path, before, after, optin, baseline, state_dir):
    """Gate callback. Returns None to pass, or (code, reason)."""
    if check != "append_only":
        raise ValueError("unknown check: %r" % (check,))  # the gate refuses with G9
    if before is None or after.startswith(before):
        return None
    return ("G4f", R_G4F)


def load_json(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def sha256_bytes(data):
    return hashlib.sha256(data).hexdigest()


def sha256_file(path):
    with open(path, "rb") as f:
        return sha256_bytes(f.read())


def read_text(ws, rel):
    with open(os.path.join(ws, *rel.split("/")), encoding="utf-8", newline="") as f:
        return f.read()


def index_rel(section):
    return "%s/00 - %s Index.md" % (section, section)


def manifest(ws):
    """sha256 of every workspace file, by POSIX relative path, outside .git, .desk and .agents."""
    out = {}
    for dirpath, dirnames, filenames in os.walk(ws):
        rel_dir = os.path.relpath(dirpath, ws).replace(os.sep, "/")
        dirnames[:] = sorted(d for d in dirnames if d not in SKIP_ANY
                             and not (rel_dir == "." and d in SKIP_TOP))
        for name in sorted(filenames):
            if name in SKIP_ANY:
                continue
            rel = name if rel_dir == "." else rel_dir + "/" + name
            out[rel] = sha256_file(os.path.join(dirpath, name))
    return out


def unresolved_pairs(ws):
    """(path, target) for every unresolved wikilink the shared link checker finds (Inbox/ skipped)."""
    result = _linkcheck.scan(Path(ws))
    pairs = []
    for path, _line, target in result["unresolved"]:
        p = str(path).replace("\\", "/")
        if os.path.isabs(p):
            p = os.path.relpath(p, ws).replace(os.sep, "/")
        pairs.append((p, str(target)))
    return pairs


def frontmatter(text):
    """The header as a dict, or None when it is missing, unclosed or does not parse."""
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---" or "---" not in [x.strip() for x in lines[1:]]:
        return None
    try:
        fields = _md.parse_frontmatter(text)
    except Exception:
        return None
    return fields if isinstance(fields, dict) and fields else None


def baseline(ws, optin):
    """The record new_job.py saves: manifest, log prefix, index date and unresolved links."""
    log, index = optin["log"], index_rel(optin["section"])
    with open(os.path.join(ws, *log.split("/")), "rb") as f:
        data = f.read()
    fields = frontmatter(read_text(ws, index)) or {}
    return {"desk": "filing-desk", "manifest": manifest(ws),
            "log": {"path": log, "bytes": len(data), "sha256": sha256_bytes(data),
                    "headings": len(HEADING.findall(data.decode("utf-8", "replace")))},
            "index": {"path": index, "updated": str(fields.get("updated", ""))},
            "unresolved": [list(p) for p in unresolved_pairs(ws)]}


def unchanged(ws):
    """True while no workspace file differs from the manifest new_job.py saved."""
    return load_json(os.path.join(ws, BASELINE))["manifest"] == manifest(ws)


def run_checks(ws):
    """FS1-FS5 against .desk/baseline.json. Returns [(code, ok, rows)]."""
    optin = load_json(os.path.join(ws, OPT_IN))
    base = load_json(os.path.join(ws, BASELINE))
    section, log = optin["section"], optin.get("log", "_Log.md")
    index = index_rel(section)
    before, now = base["manifest"], manifest(ws)
    modified = sorted(p for p in now if p in before and now[p] != before[p])
    added = sorted(set(now) - set(before))
    deleted = sorted(set(before) - set(now))
    out = []

    rows = ["created: " + p for p in added] + ["deleted: " + p for p in deleted]
    notes = [p for p in modified if p != log]
    rows += ["outside the section: " + p for p in notes
             if not (p.startswith(section + "/") and p.count("/") == 1 and p.endswith(".md"))]
    others = [p for p in notes if p != index]
    if len(others) > 1:
        rows.append("more than one note changed: " + "; ".join(others))
    count = len(modified) + len(added) + len(deleted)
    if count > 3:
        rows.append("%d changed paths; the budget is 3" % count)
    out.append(("FS1", not rows, rows))

    rows = []
    try:
        with open(os.path.join(ws, *log.split("/")), "rb") as f:
            data = f.read()
    except OSError:
        data = None
    keep = base["log"]["bytes"]
    if data is None:
        rows.append("the log is missing")
    elif len(data) < keep or sha256_bytes(data[:keep]) != base["log"]["sha256"]:
        rows.append("an earlier byte of the log changed")
    else:
        new = len(HEADING.findall(data[keep:].decode("utf-8", "replace")))
        if new != 1:
            rows.append("%d new log entries; exactly one is expected" % new)
    out.append(("FS2", not rows, rows))

    rows = ["header does not parse: " + p for p in modified
            if p != log and p.endswith(".md") and frontmatter(read_text(ws, p)) is None]
    out.append(("FS3", not rows, rows))

    known = collections.Counter(tuple(x) for x in base["unresolved"])
    extra = collections.Counter(unresolved_pairs(ws)) - known
    rows = ["%s: [[%s]]" % pair for pair in sorted(extra.elements())]
    out.append(("FS4", not rows, rows))

    rows = []
    if index in modified:
        fields = frontmatter(read_text(ws, index)) or {}
        if str(fields.get("updated", "")) == base["index"]["updated"]:
            rows.append("the index changed but its updated field did not")
    out.append(("FS5", not rows, rows))
    return out
