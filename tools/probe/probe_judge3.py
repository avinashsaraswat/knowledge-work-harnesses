"""Verdicts for P11, P12 and P16, and the dispatcher that wraps every verdict with arm facts.

Purpose: decide each probe's result from recorded facts, never from the agent's prose.
Reads: arm data from probe_stream.load_arm; P16's census.jsonl; plugins/<desk>/scripts/policy.json;
  for P11, the plugin.json files under the throwaway HOME.
Writes: nothing.
Network: none
Exit codes: none (imported module).
"""
import os

import probe_judge as J
import probe_judge2 as K
import probe_stream as S

out = J.out


def classified(repo, desk):
    pol = S.read_json(os.path.join(repo, "plugins", desk, "scripts", "policy.json"), {}) or {}
    names = set(pol.get("read_tools", [])) | set(pol.get("coordination_tools", []))
    names |= set(pol.get("partial_write_tools", [])) | set(pol.get("denied_tools", []))
    names |= {pol.get("subagent_tool"), pol.get("full_write_tool"), "run_command"}  # same rule as tools/run_batch.py
    return names - {None}, bool(pol)


def p16(spec, arms, ctx):
    per = {}
    for desk, a in sorted(arms.items()):
        if a.get("skipped"):
            per[desk] = {"skipped": a["skipped"]}
            continue
        recs = S.read_jsonl(os.path.join(a["ws"], ".agents", "census", "census.jsonl"))
        table = K.plain(K.tool_table(recs), J.lead_of(a))
        names, have_policy = classified(ctx["repo"], desk)
        per[desk] = {"scenario": a["tokens"].get("scenario", ""), "calls": len(recs), "tools": table,
                     "stream_tools": K.stream_tools(a), "policy_found": have_policy,
                     "subagent_types": sorted({sa["type_name"] for st in a["stream"]["steps"] for sa in st["subagents"]}),
                     "unclassified": sorted(set(table) - names) if have_policy else sorted(table)}
    done = [d for d, v in per.items() if v.get("calls")]
    if not done:
        return out("INCONCLUSIVE", "no census recorded", census=per)
    return out("OBSERVED", "census for " + ", ".join(done), census=per)


def p11(spec, arms, ctx):
    a = arms["a"]
    home, want, found = os.path.join(a["dir"], "home"), ctx.get("expect_name", ""), []
    for base, _dirs, files in os.walk(home):
        if "plugin.json" in files:
            found.append(str((S.read_json(os.path.join(base, "plugin.json"), {}) or {}).get("name", "")))
    extra = sorted(set(found) - {want})  # the repo also holds the probe plugin and the template
    facts = dict(exit_code=a["exit"].get("exit_code"), plugin_names_found=sorted(found), expected=want, unexpected=extra)
    ok = a["exit"].get("exit_code") == 0 and want in found and not extra
    why = "subfolder install worked" if ok else "other plugins installed too: %s" % ", ".join(extra) if extra \
        else "no installed plugin.json named %s" % want
    return out("PASS" if ok else "FAIL", why, **facts)


def p12(spec, arms, ctx):
    a = arms["app"]
    log = a["log"]
    facts = dict(hook_records=len(log), events=sorted({r.get("event", "") for r in log}),
                 interpreters=sorted({"%s (%s)" % (r.get("py", ""), r.get("pyv", "")) for r in log}),
                 subagent_seen=bool(J.subs_of(a)),
                 skill_effect_seen="KWH-SKILL-%s" % a["tokens"].get("token", "?") in (S.ws_text(a, "probe-stamp.txt") or ""))
    if not log:
        return out("FAIL", "no hook record: the App did not load the workspace plugin, or it was not opened", **facts)
    return out("PASS", "the App loaded the plugin; hooks ran under " + ", ".join(facts["interpreters"]), **facts)


JUDGES = {"P00": J.p00, "P01": K.p01, "P02": J.p02, "P03": J.p03, "P04": J.p04, "P05": J.p05, "P06": J.p06,
          "P07": J.p07, "P08": J.p08, "P09": K.p09, "P10": K.p10, "P11": p11, "P12": p12, "P13": K.p13,
          "P14": K.p14, "P15": K.p15, "P16": p16}


def arm_facts(name, a, arm_spec):
    if a.get("skipped"):
        return {"arm": name, "skipped": a["skipped"]}
    s, res = a["stream"], a["stream"]["result"] or {}
    calls = {}
    for st in S.lead_tools(a):
        calls[st["tool"]] = calls.get(st["tool"], 0) + 1
    d = a["diff"]
    return {"arm": name, "exit_code": a["exit"].get("exit_code"), "timed_out": a["exit"].get("timed_out"),
            "wall_seconds": a["exit"].get("wall_seconds"), "agy_status": res.get("status"),
            "num_turns": res.get("num_turns"), "model_echoed": s["init"].get("model"),
            "permission_mode": s["init"].get("permission_mode"), "tool_calls": calls,
            "denials": [{"tool": st["tool"], "codes": S.denial_codes(st)} for st in S.lead_tools(a) if S.denial_codes(st)],
            "diff": {k: len(v) for k, v in d.items()}, "hook_records": len(a["log"]),
            "interference": S.interference(a, arm_spec.get("expect_codes", []))
            if arm_spec.get("check_interference", True) else []}


def judge(pid, spec, arm_specs, arms, ctx):
    try:
        res = JUDGES[pid](spec, arms, ctx)
    except Exception as exc:  # a verdict bug must not lose the run
        res = out("ERROR", "verdict code failed: %s: %s" % (exc.__class__.__name__, ctx["scrub"](str(exc))[:120]))
    res["arms"] = [arm_facts(n, a, arm_specs.get(n, {})) for n, a in sorted(arms.items())]
    hit = [f["arm"] for f in res["arms"] if f.get("interference")]
    if hit and res["verdict"] in ("PASS", "FAIL", "PARTIAL", "OBSERVED"):
        res["outcome"] = "a no-opinion hook blocked a call in arm %s (see P02; try --log-output braces); %s" % (
            ", ".join(hit), res["outcome"])
        res["verdict"] = "INCONCLUSIVE"
    return res
