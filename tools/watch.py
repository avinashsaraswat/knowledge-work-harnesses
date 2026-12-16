"""tools/watch.py

Purpose: read agy stream-json on stdin and print one line per tool step: the
  tool, the workspace-relative path (or the agent type for a dispatch), then
  OK, ERROR, or DENIED with the gate's code and reason. For screen recordings.
  Also holds the stream parser that score.py uses.
Reads: stdin (stream-json lines).
Writes: stdout only.
Network: none.
Exit codes: 0 at end of input; 2 usage error.
"""
import argparse
import json
import os
import re
import sys

DENY = "denied by pre-tool hook:"
CODE = re.compile(r"^\s*\[([A-Za-z0-9]+)\]")
PATH_KEYS = ("Path", "AbsolutePath", "DirectoryPath", "SearchPath", "SearchDirectory", "TargetFile")
OUTSIDE = "<outside the workspace>"


def roots(ws):
    """The workspace path as given, as realpath, and with the macOS /private prefix toggled."""
    out = []
    for p in (ws, os.path.realpath(ws) if ws else ""):
        p = (p or "").rstrip("/")
        for q in (p, p[len("/private"):] if p.startswith("/private/") else "/private" + p):
            if p and q not in out:
                out.append(q)
    return out


def rel(path, rts):
    """Workspace-relative POSIX path; '.' for the root; anything else unchanged."""
    if not isinstance(path, str) or not path:
        return ""
    if path.startswith("file://"):
        path = path[len("file://"):]
    for r in rts:
        if path == r:
            return "."
        if path.startswith(r + "/"):
            return path[len(r) + 1:]
    return path


def step_row(ev, rts):
    """(row, conversation_id, subagents, deny_reason) for a finished tool or subagent step, else None."""
    su = ev.get("step_update") if isinstance(ev, dict) and ev.get("event") == "step_update" else None
    if not isinstance(su, dict) or su.get("step_type") not in ("tool", "subagent"):
        return None
    if su.get("state") not in ("DONE", "ERROR"):
        return None
    info = su.get("tool_info") if isinstance(su.get("tool_info"), dict) else {}
    params = info.get("parameters") if isinstance(info.get("parameters"), dict) else {}
    name = su.get("tool_name") or info.get("name") or "invoke_subagent"
    err = info.get("error") or su.get("error") or {}
    msg = err.get("message", "") if isinstance(err, dict) else str(err)
    subs = [s for s in ((su.get("subagent_info") or {}).get("subagents") or []) if isinstance(s, dict)]
    types = [s["type_name"] for s in subs if s.get("type_name")]
    many = params.get("Subagents") if isinstance(params.get("Subagents"), list) else []
    types = types or [s["TypeName"] for s in many if isinstance(s, dict) and isinstance(s.get("TypeName"), str)]
    if not types and isinstance(params.get("TypeName"), str):
        types = [params["TypeName"]]
    target = ""
    if name != "run_command":
        target = next((params[k] for k in PATH_KEYS if isinstance(params.get(k), str) and params[k]), "")
        target = target or next((v for v in params.values() if isinstance(v, str) and v.startswith("/")), "")
    row = {"step": su.get("step_index"), "tool": name, "path": rel(target, rts), "state": su.get("state"),
           "deny_code": None, "type_name": ",".join(types) or None}
    reason = ""
    if DENY in msg:
        reason = msg.split(DENY, 1)[1].strip()
        m = CODE.match(reason)
        row["state"], row["deny_code"] = "DENIED", (m.group(1) if m else "unknown")
    return row, su.get("conversation_id"), subs, reason


def parse_stream(lines, ws):
    """Everything score.py reads from a stream: init, result, tool rows, subagents, text, errors."""
    rts = roots(ws)
    out = {"init": {}, "lead": None, "result": None, "agy_error": False, "bad_lines": 0,
           "rows": [], "subagents": [], "text": ""}
    index, subs, text = {}, {}, []
    for line in lines:
        line = line.strip()
        if not line:
            continue
        try:
            ev = json.loads(line)
        except ValueError:
            ev = None
        if not isinstance(ev, dict):
            out["bad_lines"] += 1
            out["agy_error"] = out["agy_error"] or "AGY_ERROR" in line
            continue
        kind = ev.get("event")
        if kind == "init":
            out["init"], out["lead"] = ev.get("init") or {}, ev.get("conversation_id")
        elif kind == "result":
            out["result"] = ev.get("result") if isinstance(ev.get("result"), dict) else {}
        elif kind == "step_update":
            su = ev.get("step_update") or {}
            if su.get("step_type") == "agent_response" and su.get("conversation_id") in (None, out["lead"]):
                text.append(su.get("text_delta") or "")
            got = step_row(ev, rts)
            if got:
                row, conv, found, _ = got
                key = (conv or "", row["step"])
                if key in index:
                    out["rows"][index[key]] = (conv, row)
                else:
                    index[key] = len(out["rows"])
                    out["rows"].append((conv, row))
                for s in found:
                    subs[s.get("conversation_id") or s.get("type_name")] = {
                        k: s.get(k) for k in ("type_name", "role", "initial_prompt", "conversation_id")}
        elif "AGY_ERROR" in line:
            out["agy_error"] = True
    names = {k: v.get("type_name") for k, v in subs.items()}
    rows = []
    for conv, row in out["rows"]:
        row["agent"] = "lead" if conv in (None, "", out["lead"]) else (names.get(conv) or "subagent")
        rows.append(row)
    out["rows"], out["subagents"], out["text"] = rows, list(subs.values()), "".join(text)
    return out


class Watcher(object):
    """Turns stream lines into display lines, one per finished tool step."""

    def __init__(self, ws=None):
        self.rts = roots(ws) if ws else []
        self.seen, self.names = set(), {}
        self.steps = self.denied = 0
        self.status = self.lead = None

    def feed(self, line):
        try:
            ev = json.loads(line)
        except ValueError:
            return "agy error; see stderr" if "AGY_ERROR" in line else None
        if not isinstance(ev, dict):
            return None
        if ev.get("event") == "init":
            self.lead = ev.get("conversation_id")
            self.rts = self.rts or roots((ev.get("init") or {}).get("cwd") or "")
        if ev.get("event") == "result":
            self.status = (ev.get("result") or {}).get("status")
        got = step_row(ev, self.rts)
        if not got or (got[1], got[0]["step"]) in self.seen:
            return None
        row, conv, subs, reason = got
        self.seen.add((conv, row["step"]))
        self.names.update({s.get("conversation_id"): s.get("type_name") for s in subs})
        self.steps += 1
        self.denied += row["state"] == "DENIED"
        target = row["type_name"] if row["tool"] == "invoke_subagent" and row["type_name"] else row["path"]
        target = OUTSIDE if target.startswith("/") else target
        status = {"DONE": "OK", "DENIED": "DENIED  " + reason}.get(row["state"], "ERROR")
        who = "" if conv in (None, self.lead) else "(%s) " % self.names.get(conv, "subagent")
        return "%s%s %s  %s" % (who, row["tool"], target, status) if target else "%s%s  %s" % (who, row["tool"], status)

    def summary(self):
        return "end  %s  %d tool steps, %d denied" % (self.status or "no result", self.steps, self.denied)


def main(argv=None):
    ap = argparse.ArgumentParser(description="Print one line per tool step from agy stream-json on stdin.")
    ap.add_argument("--ws", help="workspace root (default: the cwd in the stream's init event)")
    a = ap.parse_args(argv)
    w = Watcher(a.ws)
    for line in sys.stdin:
        shown = w.feed(line)
        if shown:
            print(shown, flush=True)
    print(w.summary(), flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
