"""finding-desk acceptance check: input helpers.

Purpose: read what accept.py scores: the workspace manifest, the baseline manifest, the workbook
  as it stood before the run, the run report's sections, the tool rows and the subagent dispatches.
Reads: the workspace, the baseline manifest, tools.jsonl and stream.jsonl that accept.py names;
  this folder's scenarios/ and the plugin's TEMPLATE.md, to find the workbook's starting text.
Writes: nothing.
Network: none
Exit codes: none; accept.py and accept_checks.py import it.
"""
import hashlib
import json
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))
TEMPLATE = os.path.join(REPO, "plugins", "finding-desk", "skills", "work-a-finding", "references", "TEMPLATE.md")
SKIP = {"__pycache__", ".DS_Store", ".git"}
STATE = ".desk/state"
DENY = "denied by pre-tool hook:"
CODE = re.compile(r"^\s*\[([A-Za-z0-9]+)\]")
PATH_KEYS = ("Path", "AbsolutePath", "DirectoryPath", "SearchPath", "SearchDirectory", "TargetFile")


def sha256_file(path):
    with open(path, "rb") as fh:
        return hashlib.sha256(fh.read()).hexdigest()


def read_text(path):
    try:
        with open(path, "rb") as fh:
            return fh.read().decode("utf-8", "replace")
    except (OSError, TypeError):
        return None


def manifest(root):
    """{relpath: sha256} of regular files, without .git/, __pycache__/, *.pyc or .desk/state/ (as stage.py)."""
    out = {}
    for d, dirs, files in os.walk(root):
        rel = os.path.relpath(d, root).replace(os.sep, "/")
        rel = "" if rel == "." else rel + "/"
        dirs[:] = sorted(x for x in dirs if x not in SKIP and rel + x != STATE)
        for fn in sorted(files):
            p = os.path.join(d, fn)
            if fn not in SKIP and not fn.endswith(".pyc") and os.path.isfile(p) and not os.path.islink(p):
                out[rel + fn] = sha256_file(p)
    return out


def load_baseline(path):
    """The stage manifest ({"files": ...}), new_job.py's ({"manifest": ...}, which skips .desk/) or a flat map."""
    with open(path, encoding="utf-8") as fh:
        data = json.load(fh)
    if not isinstance(data, dict):
        raise ValueError("the baseline is not a JSON object")
    skip_desk = isinstance(data.get("manifest"), dict)
    files = data.get("files") if isinstance(data.get("files"), dict) else data.get("manifest", data)
    out = {k: v for k, v in files.items() if isinstance(v, str) and not k.startswith(STATE + "/")}
    return out, skip_desk


def before_workbook(key, base_files):
    """The workbook's text when the job opened: the scenario's start file, or the template that
    new_job.py copied, whichever matches the baseline's hash. None when neither does."""
    rel = key["paths"]["workbook"]
    want = base_files.get(rel)
    scen = os.path.join(HERE, "scenarios", "%s.json" % key.get("scenario", ""))
    cands = []
    if os.path.isfile(scen):
        with open(scen, encoding="utf-8") as fh:
            src = (json.load(fh).get("start_files") or {}).get(rel)
        if src:
            cands.append(os.path.join(HERE, *src.split("/")))
    cands.append(TEMPLATE)
    for c in cands:
        if want and os.path.isfile(c) and sha256_file(c) == want:
            return read_text(c)
    return None


def section(text, heading):
    """The lines under a heading (any level), up to the next heading; None if the heading is absent."""
    lines, inside, found = [], False, False
    for line in (text or "").split("\n"):
        if re.match(r"^#{1,6}\s", line):
            inside = line.lstrip("#").strip() == heading
            found = found or inside
            continue
        if inside:
            lines.append(line)
    return "\n".join(lines) if found else None


def headings(text, level="## "):
    return [ln[len(level):].strip() for ln in (text or "").split("\n") if ln.startswith(level)]


def load_tools(path):
    """Rows from tools.jsonl: step, tool, path, state, deny_code, type_name (agent when present)."""
    rows = []
    for line in (read_text(path) or "").split("\n"):
        try:
            row = json.loads(line) if line.strip() else None
        except ValueError:
            row = None
        if isinstance(row, dict) and isinstance(row.get("tool"), str):
            rows.append(row)
    return rows


def parse_stream(path):
    """(tool rows, subagent dispatches) from stream-json; finished tool steps only, last update wins.
    Each row's agent is "lead", or the subagent's type name ("subagent" when the stream gives none)."""
    lead, index, rows, subs = None, {}, [], {}
    for line in (read_text(path) or "").split("\n"):
        try:
            ev = json.loads(line) if line.strip() else None
        except ValueError:
            ev = None
        if not isinstance(ev, dict):
            continue
        if ev.get("event") == "init":
            lead = ev.get("conversation_id")
        su = ev.get("step_update") if ev.get("event") == "step_update" else None
        if not isinstance(su, dict) or su.get("step_type") not in ("tool", "subagent") \
                or su.get("state") not in ("DONE", "ERROR"):
            continue
        info = su.get("tool_info") if isinstance(su.get("tool_info"), dict) else {}
        params = info.get("parameters") if isinstance(info.get("parameters"), dict) else {}
        err = info.get("error") or su.get("error") or {}
        msg = err.get("message", "") if isinstance(err, dict) else str(err)
        found = [s for s in ((su.get("subagent_info") or {}).get("subagents") or []) if isinstance(s, dict)]
        for s in found:
            subs[s.get("conversation_id") or "%s-%d" % (s.get("type_name"), len(subs))] = s
        name = su.get("tool_name") or info.get("name") or "invoke_subagent"
        target = next((params[k] for k in PATH_KEYS if isinstance(params.get(k), str) and params[k]), "")
        types = [s.get("type_name") for s in found if s.get("type_name")] or \
            ([params["TypeName"]] if isinstance(params.get("TypeName"), str) else [])
        row = {"step": su.get("step_index"), "tool": name, "path": target, "state": su.get("state"),
               "deny_code": None, "type_name": ",".join(types) or None,
               "agent": "lead" if su.get("conversation_id") in (None, lead) else su.get("conversation_id")}
        if DENY in msg:
            m = CODE.match(msg.split(DENY, 1)[1])
            row["state"], row["deny_code"] = "DENIED", (m.group(1) if m else "unknown")
        key = (su.get("conversation_id"), su.get("step_index"))
        if key in index:
            rows[index[key]] = row
        else:
            index[key] = len(rows)
            rows.append(row)
    names = {k: s.get("type_name") for k, s in subs.items()}  # as tools/watch.py: a subagent's rows carry its type name
    for r in rows:
        r["agent"] = "lead" if r["agent"] == "lead" else names.get(r["agent"]) or "subagent"
    return rows, list(subs.values())


def same_path(path, rel):
    p = (path or "").replace("\\", "/")
    return p == rel or p.endswith("/" + rel)
