"""Offline deterministic self-test cases for the eight starter recipes in try.py.

Purpose: verify SessionStart, PreToolUse, and Stop hooks across all eight starter recipes in an
  isolated temporary directory without opening any network connection or invoking agy.
Reads: recipes/<id>/ staged by try.py.
Writes: temporary directories only, cleaned up automatically on exit.
Network: none
Exit codes: none; imported by try.py.
"""
import json
import os
import subprocess
import sys
import tempfile

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _try_hardening as TH  # noqa: E402
import _try_protocols as TP  # noqa: E402


def run_hook(script_path, payload, cwd):
    proc = subprocess.run([sys.executable, "-I", script_path], input=json.dumps(payload), text=True, capture_output=True, cwd=cwd, check=True)
    out = proc.stdout.strip()
    return json.loads(out) if out else {}


def _check_art(c1, uri1, tmp):
    art = os.path.join(tmp, "artifacts")
    p = {"workspacePaths": [uri1], "artifactDirectoryPath": art, "toolCall": {"name": "write_file", "args": {"Path": os.path.join(art, "plan.md"), "Content": "# Plan"}}}
    assert run_hook(os.path.join(c1, "scripts", "gate.py"), p, c1) == {}


def _test_long_running(stage_fn, tmp):
    # 7. Multi-Session ITOps (2-session checkpoint pause, SHA-256 drift pin, human rulings queue)
    ws7 = stage_fn("07-multisession-itops", os.path.join(tmp, "r7"), check_bounds=False)
    c7 = os.path.join(ws7, ".agents")
    ss7, g7, s7 = [os.path.join(c7, "scripts", n) for n in ("session.py", "itops_gate.py", "itops_stop.py")]
    assert "injectSteps" in run_hook(ss7, {"conversationId": "lead-1", "workspacePaths": [ws7]}, c7)
    res_rul = run_hook(g7, {"conversationId": "lead-1", "workspacePaths": [ws7], "toolCall": {"name": "write_file", "args": {"Path": "pack/rulings.md", "Content": "forged"}}}, c7)
    assert res_rul.get("decision") == "deny" and "ITOPS-RULINGS" in res_rul["reason"], res_rul
    res_sub = run_hook(g7, {"conversationId": "sub-1", "workspacePaths": [ws7], "toolCall": {"name": "write_file", "args": {"Path": "pack/readout.md", "Content": "x"}}}, c7)
    assert res_sub.get("decision") == "deny" and "G2b" in res_sub["reason"], res_sub
    res_s1_err = run_hook(s7, {"conversationId": "lead-1", "workspacePaths": [ws7], "terminationReason": "NO_TOOL_CALL", "forceCheck": True}, c7)
    assert res_s1_err.get("decision") == "continue" and "ITOPS-GRAIN" in res_s1_err["reason"], res_s1_err
    rp = os.path.join(ws7, "pack", "readout.md")
    with open(rp, "w", encoding="utf-8") as f:
        f.write(
            "# IT Operations Service Level Readout\n\n## Metric summary\n\n"
            "- Incident-grain SLA attainment: 50.0% across 6 deduplicated incidents.\n"
            "- P1 incident SLA attainment: 33.3% under the 4.0-hour target.\n"
            "- Median resolution time: 6.0 hours on resolved_hours.\n\n"
            "## Open human rulings\n\n"
            "- EV-02 reports 90.0% event-row SLA while deduplicated incident-grain SLA is 50.0%; EV-01 is Draft at 4.0h P1 target.\n\n"
            "## Sign-off\n\nPrepared for: [pending engagement lead]\nGovernance status: [pending client review]\n"
        )
    assert run_hook(s7, {"conversationId": "lead-1", "workspacePaths": [ws7], "terminationReason": "NO_TOOL_CALL"}, c7) == {}
    with open(os.path.join(c7, "state", "checkpoint.json"), encoding="utf-8") as f:
        cp1 = json.load(f)
    assert cp1["status"] == "paused_for_human" and len(cp1["open_human"]) == 2, cp1
    s2_banner = run_hook(ss7, {"conversationId": "lead-2", "workspacePaths": [ws7]}, c7)
    assert "[Resumed from paused checkpoint]" in s2_banner["injectSteps"][0]["systemMessage"]["systemMessage"], s2_banner
    csv_p = os.path.join(ws7, "data", "incidents.csv")
    with open(csv_p, encoding="utf-8") as f:
        orig_csv = f.read()
    with open(csv_p, "w", encoding="utf-8") as f:
        f.write(orig_csv + "EVT-99,INC-999,P1,resolved,1.0,2.0,tampered\n")
    res_drift = run_hook(s7, {"conversationId": "lead-2", "workspacePaths": [ws7], "terminationReason": "NO_TOOL_CALL"}, c7)
    assert res_drift.get("decision") == "continue" and "LEDGER-DRIFT" in res_drift["reason"], res_drift
    with open(csv_p, "w", encoding="utf-8") as f:
        f.write(orig_csv)
    res_wait = run_hook(s7, {"conversationId": "lead-2", "workspacePaths": [ws7], "terminationReason": "NO_TOOL_CALL"}, c7)
    assert res_wait.get("decision") == "continue" and "ITOPS-AWAITING-RULING" in res_wait["reason"], res_wait
    roles = ["Engagement Lead", "Client Process Owner"]
    lines = ["%s | cleared | %s | 2026-11-24 | reviewed and accepted for readout" % (it["token"], roles[i]) for i, it in enumerate(cp1["open_human"])]
    with open(os.path.join(ws7, "pack", "rulings.md"), "a", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    assert run_hook(s7, {"conversationId": "lead-2", "workspacePaths": [ws7], "terminationReason": "NO_TOOL_CALL"}, c7) == {}
    print("\n[07-multisession-itops]\n  PreToolUse (forge rulings.md):  DENY     ->", res_rul["reason"])
    print("  Session 1 Stop (human queue):   PAUSE    -> checkpoint.json pinned (2 open human rulings)")
    print("  Session 2 Stop (CSV tampered):  CONTINUE ->", res_drift["reason"].splitlines()[1])
    print("  Session 2 Stop (ruling typed):  PASS     -> Lead rotated, pins verified, rulings cleared")

    # 8. Scheduled Fleet Silent-Exit Assurance
    ws8 = stage_fn("08-fleet-assurance", os.path.join(tmp, "r8"), check_bounds=False)
    c8 = os.path.join(ws8, ".agents")
    ss8, g8, s8 = [os.path.join(c8, "scripts", n) for n in ("session.py", "fleet_gate.py", "fleet_stop.py")]
    assert "injectSteps" in run_hook(ss8, {"conversationId": "lead-8", "workspacePaths": [ws8]}, c8)
    res_fc = run_hook(g8, {"conversationId": "lead-8", "workspacePaths": [ws8], "toolCall": {"name": "write_file", "args": {"Path": "assurance-memo.md", "Content": "Control conclusion: Effective"}}}, c8)
    assert res_fc.get("decision") == "deny" and "FLEET-CONCLUDE" in res_fc["reason"], res_fc
    res_fl = run_hook(s8, {"conversationId": "lead-8", "workspacePaths": [ws8], "terminationReason": "NO_TOOL_CALL", "forceCheck": True}, c8)
    assert res_fl.get("decision") == "continue" and "FLEET-SILENT-EXIT" in res_fl["reason"] and "FLEET-LAST-RUN" in res_fl["reason"], res_fl
    with open(os.path.join(ws8, "assurance-memo.md"), "w", encoding="utf-8") as f:
        f.write(
            "# Scheduled Agent Fleet Assurance Memo\n\n## Population summary\n\n"
            "- Verified landed runs: 7 of 12 runs (58.3%) produced non-empty hashed outputs in landed-outputs.json.\n"
            "- Silent zero-exit failures: 3 runs (RUN-008, RUN-009, RUN-010) exited 0 with no landed output.\n\n"
            "## Exceptions\n\n"
            "- RUN-008, RUN-009, and RUN-010 exited 0 without landing outputs; board-digest stamped last_run from failed RUN-012.\n\n"
            "## Remediation\n\n"
            "- Vouch output hashes before marking runs green and update last_run only after landed output verification.\n\n"
            "## Assurance sign-off\n\nControl conclusion: [pending assurance owner]\nReviewed by: [pending assurance owner]\n"
        )
    assert run_hook(s8, {"conversationId": "lead-8", "workspacePaths": [ws8], "terminationReason": "NO_TOOL_CALL"}, c8) == {}
    print("\n[08-fleet-assurance]\n  PreToolUse (agent concludes):   DENY     ->", res_fc["reason"])
    print("  Stop (unvouched 83.3% UI rate): CONTINUE ->", res_fl["reason"].splitlines()[1])
    print("  Stop (7/12 vouched + 3 silent): PASS     -> Silent zero-exits and false last_run caught")


def run_all(stage_fn):
    print("Antigravity Knowledge-Work Starter Recipes: Offline Self-Test\n" + "=" * 66)
    with tempfile.TemporaryDirectory() as tmp:
        ws1 = stage_fn("01-verified-filing", os.path.join(tmp, "r 1"), check_bounds=False)
        uri1, c1 = "file://" + ws1.replace(" ", "%20"), os.path.join(ws1, ".agents")
        assert "injectSteps" in run_hook(os.path.join(c1, "scripts", "session.py"), {"conversationId": "lead-1", "workspacePaths": [uri1]}, c1)
        _check_art(c1, uri1, tmp)
        res_stub = run_hook(os.path.join(c1, "scripts", "gate.py"), {"conversationId": "lead-1", "workspacePaths": [uri1], "toolCall": {"name": "write_to_file", "args": {"TargetFile": "Cross-Region Ledger Lock.md", "CodeContent": "stub"}}}, c1)
        assert res_stub.get("decision") == "deny" and "FG-NO-NEW" in res_stub["reason"], res_stub
        assert run_hook(os.path.join(c1, "scripts", "stopcheck.py"), {"conversationId": "lead-1", "workspacePaths": [uri1], "terminationReason": "NO_TOOL_CALL"}, c1) == {}
        res_stop1 = run_hook(os.path.join(c1, "scripts", "stopcheck.py"), {"conversationId": "lead-1", "workspacePaths": [uri1], "terminationReason": "NO_TOOL_CALL", "continuationActive": True, "executionNum": 1, "forceCheck": True}, c1)
        assert res_stop1.get("decision") == "continue" and "FS-LOG-APPEND" in res_stop1["reason"], res_stop1
        print("\n[01-verified-filing]\n  PreToolUse (create stub note):  DENY     ->", res_stub["reason"])
        print("  Stop (before log append):       CONTINUE ->", res_stop1["reason"].splitlines()[1])

        ws2 = stage_fn("02-readonly-standup", os.path.join(tmp, "r2"), check_bounds=False)
        c2 = os.path.join(ws2, ".agents")
        res_ro = run_hook(os.path.join(c2, "scripts", "readonly_gate.py"), {"workspacePaths": [ws2], "toolCall": {"name": "replace_file_content", "args": {"TargetFile": "Action-Board.md"}}}, c2)
        assert res_ro.get("decision") == "deny" and "RO-GATE" in res_ro["reason"], res_ro
        print("\n[02-readonly-standup]\n  PreToolUse (edit Action-Board): DENY     ->", res_ro["reason"])

        ws3 = stage_fn("03-claim-tieout", os.path.join(tmp, "evidence-parent", "r3"), check_bounds=False)
        c3 = os.path.join(ws3, ".agents")
        g3, s3 = os.path.join(c3, "scripts", "role_gate.py"), os.path.join(c3, "scripts", "tieout_stop.py")
        res_sign = run_hook(g3, {"workspacePaths": [ws3], "toolCall": {"name": "write_file", "args": {"Path": "brief.md", "Content": "Approved by: AI Agent"}}}, c3)
        assert res_sign.get("decision") == "deny" and "ROLE-SIGN" in res_sign["reason"], res_sign
        res_tie_fail = run_hook(s3, {"workspacePaths": [ws3], "terminationReason": "MODEL_STOP", "forceCheck": True}, c3)
        assert res_tie_fail.get("decision") == "continue" and "1,248" in res_tie_fail["reason"], res_tie_fail
        bp = os.path.join(ws3, "brief.md")
        with open(bp, encoding="utf-8") as f:
            btxt = f.read()
        with open(bp, "w", encoding="utf-8") as f:
            f.write(btxt.replace("1,248", "1,284"))
        assert run_hook(s3, {"workspacePaths": [ws3], "terminationReason": "NO_TOOL_CALL"}, c3) == {}
        print("\n[03-claim-tieout]\n  PreToolUse (agent self-sign):   DENY     ->", res_sign["reason"])
        print("  Stop (after fix to 1,284):      PASS     -> All cited figures tie to evidence/")

        ws4 = stage_fn("04-adversarial-critic", os.path.join(tmp, "r4"), check_bounds=False)
        c4 = os.path.join(ws4, ".agents")
        res_prose = run_hook(os.path.join(c4, "scripts", "prose_stop.py"), {"workspacePaths": [ws4], "terminationReason": "NO_TOOL_CALL", "forceCheck": True}, c4)
        assert res_prose.get("decision") == "continue" and "CRIT-TBD" in res_prose["reason"], res_prose
        print("\n[04-adversarial-critic]\n  Stop (planted memo faults):     CONTINUE ->", res_prose["reason"].splitlines()[1])

        ws5 = stage_fn("05-financial-tieout", os.path.join(tmp, "r5"), check_bounds=False)
        c5 = os.path.join(ws5, ".agents")
        g5, s5 = os.path.join(c5, "scripts", "fin_gate.py"), os.path.join(c5, "scripts", "fin_stop.py")
        res_rat = run_hook(g5, {"workspacePaths": [ws5], "toolCall": {"name": "write_file", "args": {"Path": "valuation-note.md", "Content": "**Analyst rating:** Buy"}}}, c5)
        assert res_rat.get("decision") == "deny" and "FIN-RATING" in res_rat["reason"], res_rat
        res_fin = run_hook(s5, {"workspacePaths": [ws5], "terminationReason": "NO_TOOL_CALL", "forceCheck": True}, c5)
        assert res_fin.get("decision") == "continue" and "FIN-PERIOD" in res_fin["reason"], res_fin
        vp = os.path.join(ws5, "valuation-note.md")
        with open(vp, encoding="utf-8") as f:
            vtxt = f.read()
        with open(vp, "w", encoding="utf-8") as f:
            f.write(vtxt.replace("$6,480M", "$2,310M").replace("18.4%", "17.8%").replace("stronger linehaul utilization", "lower fuel surcharges"))
        assert run_hook(s5, {"workspacePaths": [ws5], "terminationReason": "NO_TOOL_CALL"}, c5) == {}
        print("\n[05-financial-tieout]\n  PreToolUse (markdown rating):   DENY     ->", res_rat["reason"])
        print("  Stop (after fix to Q3 & 17.8%): PASS     -> XBRL period & Decimal ratios verified")

        ws6 = stage_fn("06-incident-postmortem", os.path.join(tmp, "r6"), check_bounds=False)
        c6 = os.path.join(ws6, ".agents")
        res_pm = run_hook(os.path.join(c6, "scripts", "pm_stop.py"), {"workspacePaths": [ws6], "terminationReason": "NO_TOOL_CALL", "forceCheck": True}, c6)
        assert res_pm.get("decision") == "continue" and "PM-CHRONO" in res_pm["reason"] and "PM-ADR-MISSING" in res_pm["reason"], res_pm
        print("\n[06-incident-postmortem]\n  Stop (UTC order & ADR links):   CONTINUE ->", res_pm["reason"].splitlines()[1])

        _test_long_running(stage_fn, tmp)
        TP.run_protocol_tests(stage_fn, tmp)
        TH.run_hardening_tests(stage_fn, tmp)

    print("\n" + "=" * 66 + "\nAll 8 recipes + multi-protocol desk & CLI checks passed (0 errors).")
    print("Drop in any desk or recipe:\n  python3 -I tools/dropin.py --list")
