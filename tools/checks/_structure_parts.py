"""tools/checks/_structure_parts.py

Purpose: the agent, rule and hook rules that structure.py applies to each plugin folder,
  split out to keep each file under 200 lines.
Reads: the plugin files a caller names.
Writes: nothing.
Network: none
Exit codes: none; structure.py imports it.
"""
import os
import re

import _checklib as K

MARK = re.compile(r"google|antigravity|gemini|\bagy\b|deepmind", re.I)
READ_SET = {"view_file", "list_dir"}
TRIGGERS = {"model_decision", "glob", "manual"}
EVENTS = {"SessionStart", "PreToolUse", "PostToolUse", "PreInvocation", "PostInvocation", "Stop"}
COMMAND = re.compile(r"^python3 -I scripts/([A-Za-z0-9_.-]+\.py)((?: --?[A-Za-z0-9-]+| [A-Za-z0-9_-]+)*)$")
NO_LOAD_FILES = {"AGENTS.md", "GEMINI.md"}


def frontmatter(rep, md, root, path, code):
    """The parsed frontmatter, or None after a finding."""
    text = K.read(path) or ""
    fm_text, body = K.split_frontmatter(text)
    if fm_text is None:
        rep.fail(K.rel(root, path), code, "no frontmatter block, so the loader skips this file",
                 "start the file with a --- block holding name and description")
        return None, body
    try:
        return md.parse_frontmatter(text), body
    except ValueError as exc:
        rep.fail(K.rel(root, path), code, "frontmatter does not parse: %s" % exc, "use the lib/md.py subset")
        return None, body


def agents(rep, md, root, pdir, kind):
    ag = os.path.join(pdir, "agents")
    files = []
    for d, _, names in os.walk(ag):
        for n in names:
            p = os.path.join(d, n)
            if n == "agent.json":
                rep.fail(K.rel(root, p), "STR-AGENT-JSON", "agent.json is never loaded by public builds", "write the agent as a .md file")
            elif (d == ag and n.endswith(".md")) or n == "agent.md":
                files.append(p)
    job = os.path.basename(pdir)[:-5] if kind == "desk" and pdir.endswith("-desk") else None
    for p in sorted(files):
        fm, body = frontmatter(rep, md, root, p, "STR-AGENT-FM")
        r, want = K.rel(root, p), os.path.basename(os.path.dirname(p)) if p.endswith("/agent.md") else os.path.basename(p)[:-3]
        if fm is None:
            continue
        if not isinstance(fm.get("description"), str) or not fm["description"].strip():
            rep.fail(r, "STR-AGENT-DESC", "no description, so the loader skips this agent", "add a description")
        name = fm.get("name")
        if name != want:
            rep.fail(r, "STR-AGENT-NAME", "name %r differs from the file name %r" % (name, want), "make them equal")
        elif job and not str(name).startswith(job + "-"):
            rep.fail(r, "STR-AGENT-PREFIX", "agent %r does not start with %r" % (name, job + "-"), "prefix agents with the desk's job")
        if isinstance(name, str) and MARK.search(name):
            rep.fail(r, "STR-MARK", "agent name %r carries a product mark" % name, "name it after the job")
        tools = fm.get("tools")
        if not isinstance(tools, list):
            rep.fail(r, "STR-AGENT-TOOLS", "no tools list, so the agent would get every tool", "set tools: [view_file, list_dir]")
        elif set(tools) - READ_SET:
            rep.fail(r, "STR-AGENT-TOOLS", "tools %s are outside the read set" % sorted(set(tools) - READ_SET),
                     "keep tools within [view_file, list_dir]; only the lead writes")
        if "excludeDefaultComponents" in fm:
            rep.fail(r, "STR-AGENT-FIELD", "excludeDefaultComponents is not used in this repo", "remove it")
        if len(body.encode("utf-8")) > 4096:
            rep.fail(r, "STR-AGENT-SIZE", "body is over 4 KB", "shorten the system prompt")


def rules(rep, md, root, pdir):
    rd = os.path.join(pdir, "rules")
    for n in sorted(os.listdir(rd)) if os.path.isdir(rd) else []:
        p, r = os.path.join(rd, n), K.rel(root, os.path.join(rd, n))
        if os.path.isdir(p):
            rep.fail(r, "STR-RULE-NESTED", "only the top level of rules/ is loaded", "move the rule up a level")
            continue
        if not n.endswith(".md") or n in NO_LOAD_FILES:
            continue
        if os.path.getsize(p) > 24000:
            rep.fail(r, "STR-RULE-SIZE", "rule file is over 24000 bytes", "shorten it")
        fm, _ = frontmatter(rep, md, root, p, "STR-RULE-TRIGGER")
        trig = fm.get("trigger") if fm else None
        if fm is not None and trig == "always_on":
            rep.fail(r, "STR-RULE-ALWAYS", "always_on rules load in every conversation", "use model_decision with a scoped description")
        elif fm is not None and trig not in TRIGGERS:
            rep.fail(r, "STR-RULE-TRIGGER", "trigger %r is not model_decision, glob or manual" % (trig,), "set a valid trigger")
        if trig == "model_decision" and not str(fm.get("description") or "").strip():
            rep.fail(r, "STR-RULE-DESC", "a model_decision rule needs a description", "add one")
        if trig == "glob" and not fm.get("globs"):
            rep.fail(r, "STR-RULE-GLOBS", "a glob rule needs globs", "add globs")


def handler(rep, r, pdir, hname, h):
    cmd = h.get("command") if isinstance(h, dict) else None
    m = COMMAND.match(cmd) if isinstance(cmd, str) else None
    if not isinstance(h, dict) or h.get("type") != "command" or not m:
        rep.fail(r, "STR-HOOK-COMMAND", "hook %s: handler must be type command running python3 -I scripts/<file>.py" % hname,
                 "use the form in docs/what-runs.md")
    elif not os.path.isfile(os.path.join(pdir, "scripts", m.group(1))):
        rep.fail(r, "STR-HOOK-SCRIPT", "hook %s: scripts/%s does not exist" % (hname, m.group(1)), "add the script or fix the path")
    t = h.get("timeout") if isinstance(h, dict) else None
    if not isinstance(t, int) or isinstance(t, bool) or not 1 <= t <= 10:
        rep.fail(r, "STR-HOOK-TIMEOUT", "hook %s: timeout %r is not 1 to 10 seconds (the default is 30)" % (hname, t), "set timeout to 10 or less")


def hooks(rep, root, pdir):
    p = os.path.join(pdir, "hooks.json")
    if not os.path.exists(p):
        return
    spec, err = K.load_json(p)
    r = K.rel(root, p)
    if err or not isinstance(spec, dict):
        rep.fail(r, "STR-HOOKS-JSON", err or "not an object", "write one object keyed by hook name")
        return
    if "hooks" in spec:
        rep.fail(r, "STR-HOOK-WRAPPER", "a top-level hooks key loads everything as one hook named hooks", "name each hook at the top level")
    for hname, h in spec.items():
        if not isinstance(h, dict):
            rep.fail(r, "STR-HOOK-SHAPE", "hook %s is not an object" % hname, "use {enabled, <Event>: [...]}")
            continue
        if h.get("enabled") is not False:
            rep.fail(r, "STR-HOOK-ON", "hook %s does not ship with enabled false" % hname, "set \"enabled\": false; stage.py switches it on")
        for ev, entries in h.items():
            if ev == "enabled":
                continue
            if ev not in EVENTS or not isinstance(entries, list):
                rep.fail(r, "STR-HOOK-EVENT", "hook %s: %r is not a known event with a list" % (hname, ev), "use one of %s" % ", ".join(sorted(EVENTS)))
                continue
            for e in entries:
                if ev in ("PreToolUse", "PostToolUse"):
                    mt = e.get("matcher") if isinstance(e, dict) else None
                    if not isinstance(mt, str) or not isinstance(e.get("hooks"), list):
                        rep.fail(r, "STR-HOOK-SHAPE", "hook %s: %s entries need matcher and hooks" % (hname, ev), "wrap handlers in {matcher, hooks}")
                        continue
                    try:
                        bad = [] if mt in ("", "*") else [a for a in re.compile(mt).pattern.split("|") if re.match(r"^[A-Z][A-Za-z]*$", a)]
                    except re.error:
                        bad = ["not a regular expression"]
                    if bad:
                        rep.fail(r, "STR-HOOK-MATCHER", "hook %s: matcher %r never matches (%s)" % (hname, mt, ", ".join(bad)),
                                 "match snake_case tool names, or use \"\" for every tool")
                    for h2 in e["hooks"]:
                        handler(rep, r, pdir, hname, h2)
                else:
                    handler(rep, r, pdir, hname, e)
