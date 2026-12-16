#!/usr/bin/env python3
"""Helpers for the filing desk's accept.py and selftest_run.py.

Purpose: read a finished workspace, its baseline manifest, the final response and the run's
  stream-json, in the shapes accept.py checks. No answer key logic lives here.
Reads: files under the workspace; the baseline manifest; final.md; stream.jsonl.
Writes: nothing.
Network: none
Exit codes: none; this file is a module.
"""
import collections
import hashlib
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPTS = os.path.join(os.path.dirname(os.path.dirname(HERE)), "plugins", "filing-desk", "scripts")
sys.dont_write_bytecode = True
sys.path.insert(0, SCRIPTS)

import filing_rules  # noqa: E402  (plugins/filing-desk/scripts; uses _md and _linkcheck)

SKIP_ANY = {"__pycache__", ".DS_Store"}
HEADING_LINE = re.compile(r"^\s{0,3}(?:#{1,6}\s*(?P<a>.+?)|\*\*(?P<b>.+?)\*\*)\s*:?\s*$")
DENIED = re.compile(r"denied by pre-tool hook:\s*\[([A-Za-z]+\d*[a-z]?)\]")
WRITE_TOOLS = {"write_file", "edit_file", "write_to_file", "replace_file_content", "multi_replace_file_content"}


def sha256_file(path):
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def walk(ws):
    """sha256 by POSIX relative path for every file outside .git/ and .desk/state/."""
    out = {}
    for dirpath, dirnames, filenames in os.walk(ws):
        rel_dir = os.path.relpath(dirpath, ws).replace(os.sep, "/")
        rel_dir = "" if rel_dir == "." else rel_dir + "/"
        dirnames[:] = sorted(d for d in dirnames if d not in SKIP_ANY and (rel_dir + d) not in (".git", ".desk/state"))
        for name in filenames:
            if name not in SKIP_ANY:
                out[rel_dir + name] = sha256_file(os.path.join(dirpath, name))
    return out


def load_manifest(path):
    """Accepts {"files": {...}}, {"manifest": {...}} or a flat {path: sha256} object."""
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    for key in ("files", "manifest"):
        if isinstance(data.get(key), dict):
            data = data[key]
            break
    out = {k.replace("\\", "/"): v for k, v in data.items()
           if isinstance(v, str) and re.fullmatch(r"[0-9a-f]{64}", v)}
    return {k: v for k, v in out.items() if not k.startswith((".git/", ".desk/state/"))
            and not SKIP_ANY.intersection(k.split("/"))}


def diff(before, now):
    modified = sorted(p for p in now if p in before and now[p] != before[p])
    return modified, sorted(set(now) - set(before)), sorted(set(before) - set(now))


def read(ws, rel):
    try:
        with open(os.path.join(ws, *rel.split("/")), encoding="utf-8", newline="") as f:
            return f.read()
    except (OSError, UnicodeDecodeError):
        return None


def read_bytes(path):
    try:
        with open(path, "rb") as f:
            return f.read()
    except OSError:
        return None


def prefix_len(data, sha):
    """Length n with sha256(data[:n]) == sha, or None. The log's earlier bytes are that prefix."""
    if data is None or not sha:
        return None
    h = hashlib.sha256()
    if h.hexdigest() == sha:
        return 0
    for i in range(len(data)):
        h.update(data[i:i + 1])
        if h.hexdigest() == sha:
            return i + 1
    return None


def norm(text):
    text = re.sub(r"[\[\]`*_]", "", text or "").lower()
    return re.sub(r"\s+", " ", text).strip()


def sections(final):
    """Heading (normalised) -> the text under it, for Markdown or bold-line headings."""
    out, current = {}, None
    for line in (final or "").splitlines():
        m = HEADING_LINE.match(line)
        if m:
            current = norm(m.group("a") or m.group("b"))
            out.setdefault(current, "")
            continue
        if current is not None:
            out[current] += line + "\n"
    return out


def table(text, link_stem):
    """(header cells, [(raw line, cells)] for rows whose first cell links link_stem), first table."""
    header, rows = None, []
    for line in (text or "").splitlines():
        if not line.lstrip().startswith("|"):
            if header is not None and rows:
                break
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if header is None:
            header = cells
        elif not all(re.fullmatch(r":?-{3,}:?", c) for c in cells):
            rows.append((line.strip(), cells))
    target = norm(link_stem)
    mine = [r for r in rows if norm(r[1][0].split("|")[0]) == target]
    return header or [], mine


def wikilinks(text):
    out = []
    for m in re.finditer(r"!?\[\[([^\]]+?)\]\]", text or ""):
        out.append(re.split(r"[|#^]", m.group(1))[0].strip().lower())
    return out


def in_ws(step, ws):
    """False only for a step whose target is an absolute path outside the workspace, such as the
    agent's own plan or walkthrough in its artifact folder."""
    p = step["params"] if isinstance(step["params"], dict) else {}
    t = next((v for k, v in p.items() if k in ("Path", "TargetFile", "AbsolutePath") and isinstance(v, str)), "")
    t = t[7:] if t.startswith("file://") else t
    return not t.startswith("/") or os.path.realpath(t).startswith(os.path.realpath(ws) + os.sep)


def stream(path):
    """Tool steps, denials, subagent types and the final response from a stream-json file."""
    steps, types, response = collections.OrderedDict(), [], None
    if path and os.path.isfile(path):
        with open(path, encoding="utf-8") as f:
            for line in f:
                try:
                    event = json.loads(line)
                except ValueError:
                    continue
                if event.get("event") == "result":
                    response = (event.get("result") or {}).get("response")
                su = event.get("step_update") or {}
                for sub in (su.get("subagent_info") or {}).get("subagents") or []:
                    types.append(str(sub.get("type_name")))
                if su.get("step_type") in ("tool", "subagent") and "step_index" in su:
                    key = (su.get("conversation_id"), su["step_index"])
                    info = su.get("tool_info") or {}
                    prior = steps.get(key, {})
                    params = info.get("parameters") or prior.get("params") or {}
                    error = info.get("error")
                    error = error.get("message", "") if isinstance(error, dict) else str(error or "")
                    steps[key] = {"tool": su.get("tool_name") or info.get("name") or prior.get("tool"),
                                  "state": su.get("state"), "params": params,
                                  "error": error or prior.get("error", "")}
    for s in steps.values():
        many = s["params"].get("Subagents") if isinstance(s["params"], dict) else None
        if s["tool"] == "invoke_subagent" and isinstance(many, list):
            types += [str(m.get("TypeName")) for m in many if isinstance(m, dict) and m.get("TypeName")]
        elif s["tool"] == "invoke_subagent" and isinstance(s["params"], dict) and s["params"].get("TypeName"):
            types.append(str(s["params"]["TypeName"]))
        m = DENIED.search(s["error"])
        s["deny_code"] = m.group(1) if m else None
    return {"present": bool(path and os.path.isfile(path)), "steps": list(steps.values()),
            "types": types, "response": response}
