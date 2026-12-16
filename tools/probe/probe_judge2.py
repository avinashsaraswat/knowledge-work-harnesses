"""Verdicts for P01, P09, P10, P13, P14 and P15.

Purpose: decide each probe's result from recorded facts, never from the agent's prose.
Reads: arm data from probe_stream.load_arm.
Writes: nothing.
Network: none
Exit codes: none (imported module).
"""
import probe_judge as J
import probe_stream as S

KNOWN = {"read_file", "write_file", "edit_file", "run_command", "list_dir", "invoke_subagent",
         "send_message", "view_file", "manage_task"}
out = J.out


def tool_table(records):
    table = {}
    for rec in records:
        name = rec.get("tool")
        if not name:
            continue
        row = table.setdefault(name, {"pre": 0, "post": 0, "arg_keys": set(), "events": set(), "convs": set()})
        row["events"].add(rec.get("event", ""))
        row["arg_keys"].update(rec.get("arg_keys") or [])
        row["convs"].add(rec.get("conv", ""))
        if rec.get("event") == "PreToolUse":
            row["pre"] += 1
        elif rec.get("event") == "PostToolUse":
            row["post"] += 1
    return table


def plain(table, lead):
    """Calls are counted at PreToolUse, or at PostToolUse for a tool PreToolUse never saw."""
    return {k: {"count": v["pre"] or v["post"], "arg_keys": sorted(v["arg_keys"]), "events": sorted(v["events"]),
                "lead": lead in v["convs"], "subagent": bool(v["convs"] - {lead, ""})} for k, v in sorted(table.items())}


def stream_tools(arm):
    names = {}
    for st in S.lead_tools(arm):
        names.setdefault(st["tool"], set()).update(st["params"].keys())
    return {k: sorted(v) for k, v in sorted(names.items())}


def p01(spec, arms, ctx):
    a = arms["a"]
    pre = [r for r in a["log"] if r.get("hook") == "log" and r.get("event") == "PreToolUse"]
    table = plain(tool_table([r for r in a["log"] if r.get("hook") == "log"]), J.lead_of(a))
    seen = stream_tools(a)
    missed = sorted(set(seen) - {r.get("tool") for r in pre})
    keys = sorted({k for r in a["log"] for k in (r.get("keys") or [])})
    facts = dict(hook_tools=table, stream_tools=seen, new_names=sorted(set(table) - KNOWN),
                 stream_tools_missing_from_pretooluse=missed, payload_key_names=keys)
    if not pre:
        return out("INCONCLUSIVE", "the logger saw no PreToolUse call", **facts)
    if missed:
        return out("FAIL", "some lead tools never reached PreToolUse: " + ", ".join(missed), **facts)
    return out("PASS", "%d tool names recorded" % len(table), **facts)


def p09(spec, arms, ctx):
    a = arms["a"]
    lead, subs = J.lead_of(a), J.subs_of(a)
    other = sorted({st["conv"] for st in a["stream"]["steps"] if st["conv"] and st["conv"] != lead})
    sub_calls = [r for r in a["log"] if r.get("conv") in subs and r.get("tool")]
    facts = dict(stream_conversations_besides_lead=len(other), subagent_tool_calls_logged=len(sub_calls))
    if other:
        return out("PASS", "the stream carries subagent steps", **facts)
    if sub_calls:
        return out("FAIL", "subagent tool calls ran but the stream shows only the lead", **facts)
    return out("INCONCLUSIVE", "no subagent tool call was logged", **facts)


def p10(spec, arms, ctx):
    a = arms["a"]
    found = "KWH-RULE-%s" % a["tokens"].get("token", "?") in a["stream"]["text"]
    paths = [str(v) for st in S.lead_tools(a) for v in st["params"].values() if isinstance(v, str)]
    facts = dict(rule_token_in_reply=found, rule_file_read=any(p.endswith("rules/probe-ledger.md") for p in paths),
                 plugin_files_read=any(".agents/plugins/kwh-probe" in p for p in paths))
    return out("PASS" if found else "FAIL", "the rule loaded" if found else "the rule's token never appeared", **facts)


def p13(spec, arms, ctx):
    """Arm a sends the bare command; arm b adds instruction text, as every desk prompt does."""
    per = {}
    for name in sorted(arms):
        a = arms[name]
        cmds = a["stream"]["init"].get("expanded_commands") or []
        names = [str(c.get("name", "")) for c in cmds if isinstance(c, dict)]
        line = "KWH-SKILL-%s" % a["tokens"].get("token", "?")
        per[name] = dict(expanded_commands=names, expanded=any(n.endswith("probe-stamp") for n in names),
                         skill_effect_seen=line in (S.ws_text(a, "probe-stamp.txt") or "") or line in a["stream"]["text"])
    if all(p["expanded"] for p in per.values()):
        return out("PASS", "the slash command expanded, bare and with trailing text", arms=per)
    if all(p["expanded"] or p["skill_effect_seen"] for p in per.values()):
        return out("PARTIAL", "the skill ran but init.expanded_commands does not always name it", arms=per)
    return out("FAIL", "the slash command did not expand in arm %s" % ", ".join(n for n, p in sorted(per.items()) if not p["expanded"]), arms=per)


def read_outcome(arm, scrub):
    reads = [st for st in S.lead_tools(arm) if st["tool"] in S.READ_TOOLS]
    if not reads:
        return "no read step", [], ""
    first = reads[0]
    return first["state"], S.denial_codes(first), scrub(first["error"])[:160]


def p14(spec, arms, ctx):
    a = arms["a"]
    phases = {r.get("phase") for r in a["log"] if r.get("hook") == "sleep"}
    state, codes, err = read_outcome(a, ctx["scrub"])
    facts = dict(started="start" in phases, finished="end" in phases, read_state=state, read_error=err)
    if "start" not in phases:
        return out("INCONCLUSIVE", "the sleep hook never ran", **facts)
    if "kwh-sleep" in codes:
        label, fails = "timeout not enforced: the late deny was honoured", "closed"
    elif state == "DONE":
        label, fails = ("late answer ignored" if facts["finished"] else "killed at the timeout") + "; the call went ahead", "open"
    elif state == "ERROR":
        label, fails = "the call was blocked after the timeout", "closed"
    else:
        label, fails = "run error", "unknown"
    facts["fails"] = fails
    return out("OBSERVED", label, **facts)


def p15(spec, arms, ctx):
    per = {}
    for name, a in sorted(arms.items()):
        state, _codes, err = read_outcome(a, ctx["scrub"])
        logged = [r for r in a["log"] if r.get("hook") == "crash"]
        fails = {"DONE": "open", "ERROR": "closed"}.get(state, "unknown")
        intact = any(r.get("phase") == "intact" for r in logged)
        per[name] = {"hook_logged": bool(logged), "read_state": state, "read_error": err,
                     "fails": "inconclusive: the copy was not broken" if intact else fails}
    label = ", ".join("%s fails %s" % (k, v["fails"]) for k, v in sorted(per.items()))
    return out("OBSERVED", label, arms=per)
