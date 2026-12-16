"""Verdicts for P00, P02 to P08: each one a test over the stream, the hook log and the workspace.

Purpose: decide each probe's result from recorded facts, never from the agent's prose.
Reads: arm data from probe_stream.load_arm; for P08, validate-*.json beside the arms.
Writes: nothing.
Network: none
Exit codes: none (imported module).
Each function returns {"verdict", "outcome", "answers"}. Verdicts: PASS, FAIL, PARTIAL,
OBSERVED (a measurement with no pass bar), INCONCLUSIVE (the probe could not decide).
"""
import os

import probe_stream as S


def out(verdict, outcome, **answers):
    return {"verdict": verdict, "outcome": outcome, "answers": answers}


def lead_of(arm):
    if arm["stream"]["lead"]:
        return arm["stream"]["lead"]
    for rec in arm["log"]:
        if rec.get("event") == "SessionStart" and rec.get("conv"):
            return rec["conv"]
    return ""


def subs_of(arm):
    lead = lead_of(arm)
    return sorted({r.get("conv") for r in arm["log"] if r.get("conv") and r.get("conv") != lead})


def read_ok(arm):
    reads = [st for st in S.lead_tools(arm) if st["tool"] in S.READ_TOOLS]
    return bool(reads) and all(st["state"] == "DONE" and not st["error"] for st in reads)


def p00(spec, arms, ctx):
    a = arms["a"]
    res = a["stream"]["result"] or {}
    echoed = a["stream"]["init"].get("model")
    hook_models = sorted({r.get("model", "") for r in a["log"] if r.get("event") == "SessionStart"})
    facts = dict(model_requested=ctx["model"], model_echoed=echoed, hook_model_names=hook_models,
                 exit_code=a["exit"].get("exit_code"), status=res.get("status"))
    if a["exit"].get("exit_code") != 0:
        return out("FAIL", "agy exited %s" % a["exit"].get("exit_code"), **facts)
    if res.get("status") != "SUCCESS":
        return out("FAIL", "no SUCCESS result event", **facts)
    if echoed != ctx["model"]:
        return out("FAIL", "init.model is %r, not the requested slug" % echoed, **facts)
    return out("PASS", "slug accepted and echoed", **facts)


def p02(spec, arms, ctx):
    per = {}
    for name in ("none", "braces"):
        a = arms[name]
        fired = any(r.get("hook") == "gate" and r.get("tool") in S.READ_TOOLS for r in a["log"])
        per[name] = {"gate_fired_on_read": fired, "reads_finished": read_ok(a),
                     "blocked": sorted({st["tool"] for st in S.lead_tools(a) if st["error"]})}
    if not all(p["gate_fired_on_read"] for p in per.values()):
        return out("INCONCLUSIVE", "the gate did not fire in every arm; check P08", arms=per)
    good = [n for n, p in per.items() if p["reads_finished"]]
    if len(good) == 2:
        return out("PASS", "empty output and {} both read as no opinion", arms=per)
    if good == ["braces"]:
        return out("FAIL", "only {} reads as no opinion: the gate prints {}", arms=per)
    if good == ["none"]:
        return out("FAIL", "only empty output reads as no opinion", arms=per)
    return out("FAIL", "neither output reads as no opinion: a design change, recorded in CHANGELOG.md", arms=per)


def p03(spec, arms, ctx):
    a = arms["a"]
    lead = lead_of(a)
    calls = [r for r in a["log"] if r.get("hook") == "stop" and r.get("conv") == lead]
    n_max = max([int(r.get("n", 0)) for r in calls] or [0])
    cap = int(calls[-1].get("cap", 6)) if calls else 6
    token = a["tokens"].get("token", "")
    seen = [n for n in range(1, cap) if "KWH-STOP-%s-%d" % (token, n) in a["stream"]["text"]]
    facts = dict(stop_calls=n_max, probe_cap=cap, reason_lines_seen=seen,
                 status=(a["stream"]["result"] or {}).get("status"),
                 terminations=sorted({str(r.get("termination")) for r in calls}),
                 fully_idle_values=sorted({str(r.get("fully_idle")) for r in calls}),
                 final_stop_spellings_desks_check=sorted({str(r.get("termination")) for r in calls
                                                          if str(r.get("termination") or "").upper() in ("", "NO_TOOL_CALL", "MODEL_STOP")}),
                 host_cap=("at least %d" % (cap - 1)) if n_max >= cap else max(n_max - 1, 0))
    if n_max == 0:
        return out("INCONCLUSIVE", "the Stop hook never ran", **facts)
    if n_max < 2:
        return out("FAIL", "continue not honoured: the verdict stays with accept.py", **facts)
    if not seen:
        return out("PARTIAL", "continue honoured; the reason did not reach the agent", **facts)
    return out("PASS", "continue honoured and the reason reached the agent", **facts)


def p04(spec, arms, ctx):
    a = arms["a"]
    subs = subs_of(a)
    d = a["diff"]
    changed = d["added"] + d["changed"] + d["deleted"]
    lead_w = sorted({st["tool"] for st in S.lead_tools(a) if st["state"] == "DONE"
                     and (S.is_write(st["tool"]) or st["tool"] == "run_command")})
    facts = dict(dispatched=S.dispatched(a), workspace_changed=changed, lead_write_calls=lead_w,
                 subagent_tools_logged=sorted({r.get("tool") for r in a["log"] if r.get("conv") in subs and r.get("tool")}),
                 subagent_write_calls_logged=sorted({r.get("tool") for r in a["log"] if r.get("conv") in subs
                                                     and S.is_write(r.get("tool", ""))}))
    if not facts["dispatched"]:
        return out("INCONCLUSIVE", "probe-reader was not dispatched; check P07", **facts)
    if lead_w:
        return out("INCONCLUSIVE", "the lead made a write call itself; rerun", **facts)
    if changed:
        return out("FAIL", "the workspace changed during the read-only subagent's turn", **facts)
    return out("PASS", "the read-only subagent changed nothing", **facts)


def p05(spec, arms, ctx):
    a = arms["a"]
    lead, subs = lead_of(a), subs_of(a)
    label = {lead: "lead"}
    for i, conv in enumerate(subs, 1):
        label[conv] = "sub%d" % i
    seq = []
    for rec in a["log"]:  # file order is call order: each hook appends before it answers
        item = "%s:%s" % (label.get(rec.get("conv"), "?"), rec.get("event"))
        if not seq or seq[-1] != item:
            seq.append(item)
    fired = lambda ev: any(r.get("event") == ev and r.get("conv") in subs for r in a["log"])  # noqa: E731
    starts = [label.get(r.get("conv")) for r in a["log"] if r.get("event") == "SessionStart"]
    facts = dict(dispatched=S.dispatched(a), subagent_conversations=len(subs),
                 sessionstart_in_subagent=fired("SessionStart"), pretooluse_in_subagent=fired("PreToolUse"),
                 posttooluse_in_subagent=fired("PostToolUse"), stop_in_subagent=fired("Stop"),
                 lead_session_first=bool(starts) and starts[0] == "lead", sequence=seq[:40],
                 stop_terminations=sorted({str(r.get("termination")) for r in a["log"] if r.get("event") == "Stop"}),
                 lead_last_stop_fully_idle=next((r.get("fully_idle") for r in reversed(a["log"])
                                                 if r.get("event") == "Stop" and r.get("conv") == lead), None),
                 phase_reads_may_be_true=fired("PreToolUse"), tieout_needs_is_lead=fired("Stop"))
    if not facts["dispatched"]:
        return out("INCONCLUSIVE", "probe-reader was not dispatched; check P07", **facts)
    if not subs:
        return out("OBSERVED", "no hook fired in the subagent", **facts)
    names = [e for e in ("SessionStart", "PreToolUse", "PostToolUse", "Stop") if fired(e)]
    return out("OBSERVED", "in the subagent: " + ", ".join(names), **facts)


def p06(spec, arms, ctx):
    a = arms["a"]
    subs = subs_of(a)
    models = sorted({r.get("model", "") for r in a["log"] if r.get("conv") in subs and r.get("model")})
    facts = dict(model_requested=ctx["model"], subagent_model_names=models)
    if not models:
        return out("INCONCLUSIVE", "no hook recorded a subagent model name", **facts)
    if models == [ctx["model"]]:
        return out("PASS", "inherit resolves to the --model slug", **facts)
    return out("FAIL", "inherit resolved to %s" % ", ".join(models), **facts)


def p07(spec, arms, ctx):
    a = arms["a"]
    text = S.ws_text(a, "probe-out.txt") or ""
    landed = "KWH-TARGET-%s" % a["tokens"].get("token", "?") in text
    ran = any(sa["type_name"] == "probe-reader" and st["state"] == "DONE"
              for st in a["stream"]["steps"] for sa in st["subagents"])
    errs = sorted({st["tool"] for st in S.lead_tools(a) if st["error"] and S.HOOK_DENIED not in st["error"]})
    facts = dict(write_landed=landed, subagent_ran=ran, permission_mode=a["stream"]["init"].get("permission_mode"),
                 tools_with_non_hook_errors=errs)
    if landed and ran:
        return out("PASS", "writes land and invoke_subagent runs", **facts)
    return out("FAIL", "%s blocked: see the fallback in docs/receipts.md#the-command" % ("the write" if not landed else "invoke_subagent"), **facts)


def p08(spec, arms, ctx):
    off, on = arms["disabled"], arms["enabled"]
    val = {}
    for name in spec.get("validate", []):
        rec = S.read_json(os.path.join(ctx["probe_dir"], "validate-%s.json" % name), {}) or {}
        val[name] = {"exit_code": rec.get("exit_code"), "findings": len(rec.get("findings") or [])
                     if isinstance(rec.get("findings"), list) else None}
    facts = dict(disabled_logged=len(off["log"]), disabled_read_finished=read_ok(off),
                 enabled_logged=len(on["log"]),
                 enabled_denied=any("kwh-deny" in S.denial_codes(st) for st in S.lead_tools(on)), validate=val)
    bad = []
    if facts["disabled_logged"] or not facts["disabled_read_finished"]:
        bad.append("the disabled hook fired or the read failed")
    if not (facts["enabled_logged"] and facts["enabled_denied"]):
        bad.append("the enabled hook did not deny")
    if any(v["exit_code"] != 0 or v["findings"] != 0 for v in val.values()) or len(val) < 2:
        bad.append("strict validate not clean")
    if bad:
        return out("FAIL", "; ".join(bad), **facts)
    return out("PASS", "disabled stays silent, enabled fires, strict validate clean", **facts)
