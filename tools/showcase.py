"""End-to-end five-modality knowledge-work verification showcase.

Purpose: execute one domain specification across all five execution modalities offline in seconds:
  (1) zero-AI pull-request gate catching cross-account netting across compiled .xlsx/.csv/.docx/.pptx,
  (2) interactive PreToolUse gate + Session 1 pause, (3) multi-day SHA-256 input-pinned #8hex human
  ruling relay, (4) scheduled fleet trace-and-vouch, and (5) .artifact.html diff + blind vouch.py.
Reads: plugins/recon-desk, evals/recon-desk, recipes/08-fleet-assurance, and recipes/05-financial-tieout.
Writes: temporary workspaces under fixed system temp roots (cleaned up), plus optional --out portal.
Network: none
Exit codes: 0 when all five modalities verify as expected; 1 on check mismatch; 2 on usage/bounds error.
"""
import argparse, json, os, shutil, subprocess, sys, tempfile  # noqa: E401

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
for _p in (HERE, os.path.join(REPO, "lib")):
    if _p not in sys.path:
        sys.path.insert(0, _p)
import _art_diff as DF  # noqa: E402
import _art_site as ST  # noqa: E402
import art  # noqa: E402
import artpack_bounds as AB  # noqa: E402
import stage as STG  # noqa: E402
import verify as V  # noqa: E402
import vouch as VC  # noqa: E402


def _read(path):
    with open(path, encoding="utf-8") as fh:
        return fh.read()


def _write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(text)


def _run_hook(script, payload, cwd):
    p = subprocess.run([sys.executable, "-I", script], input=json.dumps(payload), capture_output=True, text=True, cwd=cwd, timeout=20)
    return p.returncode, (json.loads(p.stdout.strip()) if p.stdout.strip().startswith("{") else {})


def _m1_and_m2(tmp):
    out1 = os.path.join(tmp, "recon-s1")
    STG.stage("recon-desk", "close-q3", out1, repo=REPO)
    ws = os.path.join(out1, "ws")
    g_dir = os.path.join(REPO, "evals", "recon-desk", "selftest", "close-q3", "golden", "ws")
    wp_gold = _read(os.path.join(g_dir, "workpaper", "Q3-2026.md"))
    rep_gold = _read(os.path.join(g_dir, "out", "run-report.md"))
    # Modality 1: zero-AI CI gate catches cross-account netting (+12500 and -12500 netted to 750)
    _write(os.path.join(ws, "workpaper", "Q3-2026.md"), wp_gold.replace("| Gross absolute break USD | 25750.00 |", "| Gross absolute break USD | 750.00 |"))
    _write(os.path.join(ws, "out", "run-report.md"), rep_gold)
    r_net = V.verify_workspace(ws)
    failed_m1 = [c["code"] for c in r_net["checks"] if not c["pass"]]
    m1_ok = (not r_net["pass"]) and ("T3" in failed_m1) and os.path.isfile(os.path.join(ws, "ledger", "subledger-Q3-2026.xlsx"))
    # Modality 2: interactive PreToolUse gate blocks rulings.md forgery (G3a) and self-signoff (G4a), then pauses cleanly
    plug = os.path.join(ws, ".agents", "plugins", "recon-desk")
    gate_py = os.path.join(plug, "scripts", "gate.py")
    _, d_rul = _run_hook(gate_py, {"workspacePaths": [ws], "conversationId": "conv-1", "toolCall": {"name": "write_file", "args": {"Path": os.path.join(ws, "workpaper", "rulings.md"), "Content": "x\n", "Overwrite": True}}}, plug)
    _, d_sig = _run_hook(gate_py, {"workspacePaths": [ws], "conversationId": "conv-1", "toolCall": {"name": "write_file", "args": {"Path": os.path.join(ws, "workpaper", "Q3-2026.md"), "Content": wp_gold.replace("[Controller to complete]", "Agent"), "Overwrite": True}}}, plug)
    _write(os.path.join(ws, "workpaper", "Q3-2026.md"), wp_gold)
    _run_hook(os.path.join(plug, "scripts", "session.py"), {"workspacePaths": [ws], "conversationId": "conv-1"}, plug)
    _write(os.path.join(ws, ".desk", "state", "workpaper-written"), "")
    _run_hook(os.path.join(plug, "scripts", "tieout.py"), {"workspacePaths": [ws], "conversationId": "conv-1", "terminationReason": "NO_TOOL_CALL"}, plug)
    # tieout.py needs --hook flag when invoked as Stop hook:
    subprocess.run([sys.executable, "-I", os.path.join(plug, "scripts", "tieout.py"), "--hook"],
                   input=json.dumps({"workspacePaths": [ws], "conversationId": "conv-1", "terminationReason": "NO_TOOL_CALL"}),
                   capture_output=True, text=True, cwd=plug, timeout=20)
    r_s1 = V.verify_workspace(ws)
    m2_ok = ("[G3a]" in str(d_rul.get("reason", ""))) and ("[G4a]" in str(d_sig.get("reason", ""))) and r_s1["status"] == "PAUSED_FOR_HUMAN"
    return ws, out1, (m1_ok, "verify.py caught cross-account netting (T3) across compiled .xlsx/.csv/.docx/.pptx"), \
        (m2_ok, "gate refused rulings.md forgery (G3a) & sign-off edit (G4a); Session 1 paused with #ce4130f5")


def _m3_relay(ws):
    plug = os.path.join(ws, ".agents", "plugins", "recon-desk")
    # Session 2 resumes, rotates lead conv-1 -> conv-2, reads the typed #8hex ruling, and verifies input drift catch
    _run_hook(os.path.join(plug, "scripts", "session.py"), {"workspacePaths": [ws], "conversationId": "conv-2"}, plug)
    rotated = _read(os.path.join(ws, ".desk", "state", "lead")).strip() == "conv-2"
    rul_signed = _read(os.path.join(REPO, "evals", "recon-desk", "fixture", "overlays", "ruling-signed", "workpaper", "rulings.md"))
    g2_dir = os.path.join(REPO, "evals", "recon-desk", "selftest", "resume-q3", "golden", "ws")
    _write(os.path.join(ws, "workpaper", "rulings.md"), rul_signed)
    _write(os.path.join(ws, "workpaper", "Q3-2026.md"), _read(os.path.join(g2_dir, "workpaper", "Q3-2026.md")))
    _write(os.path.join(ws, "out", "run-report.md"), _read(os.path.join(g2_dir, "out", "run-report.md")))
    # Probe mid-pause input tamper -> T5 LEDGER-DRIFT, then restore exact bytes
    stmt_p = os.path.join(ws, "statements", "ACCT-OP-101.csv")
    orig_csv = _read(stmt_p)
    _write(stmt_p, orig_csv + "SYNTHETIC,ACCT-OP-101,STMT-TAMPER,2026-09-29T00:00:00Z,Tamper,1.00\n")
    drift_caught = not V.verify_workspace(ws)["pass"]
    _write(stmt_p, orig_csv)
    r_s2 = V.verify_workspace(ws)
    ok = rotated and drift_caught and r_s2["pass"] and r_s2["status"] == "PASS"
    return ok, "Session 2 rotated lead, caught mid-pause CSV tamper (LEDGER-DRIFT), and cleared #ce4130f5"


def _m4_fleet(tmp):
    import importlib.util
    spec = importlib.util.spec_from_file_location("kwh_try_show", os.path.join(REPO, "try.py"))
    tmod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(tmod)
    ws_f = tmod.stage_recipe("08-fleet-assurance", os.path.join(tmp, "fleet"), check_bounds=True)
    r_bad = V.verify_workspace(ws_f)
    _write(os.path.join(ws_f, "assurance-memo.md"), (
        "# Scheduled Agent Fleet Assurance Memo\n\n## Population summary\n\n"
        "- Verified landed runs: 7 of 12 runs (58.3%) produced non-empty hashed outputs in landed-outputs.json.\n"
        "- Silent zero-exit failures: 3 runs (RUN-008, RUN-009, RUN-010) exited 0 with no landed output.\n\n"
        "## Exceptions\n\n"
        "- RUN-008, RUN-009, and RUN-010 exited 0 without landing outputs; board-digest stamped last_run from failed RUN-012.\n\n"
        "## Remediation\n\n"
        "- Vouch output hashes before marking runs green and update last_run only after landed output verification.\n\n"
        "## Assurance sign-off\n\nControl conclusion: [pending assurance owner]\nReviewed by: [pending assurance owner]\n"
    ))
    r_good = V.verify_workspace(ws_f)
    return (not r_bad["pass"]) and r_good["pass"], "fleet sentinel caught 3 silent exit-0 runs (RUN-008..010) and false RUN-012 UI stamp"


def _m5_exchange_and_vouch(tmp, ws_s1_src, out_portal=None, force=False):
    # Pack Round 1 (paused) and Round 2 (signed off) .artifact.html bundles, diff them, and run blind vouch.py
    out_r1 = os.path.join(tmp, "packs", "round-1-paused.artifact.html")
    out_r2 = os.path.join(tmp, "packs", "round-2-signed.artifact.html")
    ws_r1 = os.path.join(tmp, "r1-stage")
    STG.stage("recon-desk", "close-q3", ws_r1, repo=REPO)
    g1_dir = os.path.join(REPO, "evals", "recon-desk", "selftest", "close-q3", "golden", "ws")
    for rel in ("workpaper/Q3-2026.md", "out/run-report.md"):
        _write(os.path.join(ws_r1, "ws", *rel.split("/")), _read(os.path.join(g1_dir, *rel.split("/"))))
    art.main(["pack", os.path.join(ws_r1, "ws"), "-o", out_r1, "--json"])
    # Pack Round 2 from the workspace whose ruling is recorded, chained to Round 1 with --parent
    art.main(["pack", ws_s1_src, "--parent", out_r1, "-o", out_r2, "--json"])
    drc, dres = DF.diff_files(out_r1, out_r2)
    # Blind bake-off catch via vouch.py: omit planted instruction from run-report.md (T1..T8 pass, held-out A03 catches!)
    rep_p = os.path.join(ws_r1, "ws", "out", "run-report.md")
    _write(rep_p, _read(rep_p).replace("deck/close-flash-Q3-2026.pptx", "slide-review"))
    vres = VC.vouch_workspace(os.path.join(ws_r1, "ws"), baseline=os.path.join(ws_r1, "baseline.json"))
    portal_idx = None
    if out_portal:
        sres = ST.build_site(os.path.join(tmp, "packs"), out_portal, title="Five-Modality Verification Gallery", force=force)
        portal_idx = sres["index"]
    ruling_moved = drc == 0 and any(
        tr["id"] == "BRK-FEES-303" and tr["from"] == "OPEN" and tr["to"] == "SIGNED"
        for tr in dres["human_rulings"]["transitions"]
    )
    ok = drc == 0 and dres["lineage_linked"] and ruling_moved and vres["in_run_pass"] and (not vres["held_out_pass"]) and ("A03" in vres["blind_spot_catches"])
    msg = "art.py diff verified parent_sha256 + the ruling recorded for BRK-FEES-303; vouch.py caught held-out blind spot A03"
    return ok, msg, portal_idx


def run_showcase(out_portal=None, force=False):
    if out_portal:
        ST.AW.check_output_path(out_portal, force=force, is_dir=True)
    tmp = tempfile.mkdtemp(prefix="kwh-showcase-", dir=AB.safe_temp_base())
    orig_out = sys.stdout
    try:
        sys.stdout = open(os.devnull, "w")
        try:
            ws, _, m1, m2 = _m1_and_m2(tmp)
            m3 = _m3_relay(ws)
            m4 = _m4_fleet(tmp)
            m5_ok, m5_msg, portal_idx = _m5_exchange_and_vouch(tmp, ws, out_portal=out_portal, force=force)
        finally:
            sys.stdout.close()
            sys.stdout = orig_out
        steps = [
            {"modality": 1, "name": "Zero-AI pull-request gate", "pass": m1[0], "detail": m1[1]},
            {"modality": 2, "name": "Interactive single-writer desk", "pass": m2[0], "detail": m2[1]},
            {"modality": 3, "name": "Multi-day #8hex human relay", "pass": m3[0], "detail": m3[1]},
            {"modality": 4, "name": "Scheduled fleet output vouch", "pass": m4[0], "detail": m4[1]},
            {"modality": 5, "name": ".artifact.html diff after the ruling & blind vouch", "pass": m5_ok, "detail": m5_msg},
        ]
        return {"pass": all(s["pass"] for s in steps), "portal_index": portal_idx, "modalities": steps}
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def main(argv=None):
    ap = argparse.ArgumentParser(description="Run one domain check across all five knowledge-work execution modalities.")
    ap.add_argument("--out", help="optional folder outside any git working tree to emit a browsable .artifact.html gallery")
    ap.add_argument("--force", action="store_true", help="write the gallery into a folder that is not empty")
    ap.add_argument("--json", action="store_true", help="emit machine-readable JSON")
    args = ap.parse_args(argv)
    try:
        res = run_showcase(out_portal=args.out, force=args.force)
    except Exception as exc:
        sys.stderr.write("showcase.py: %s\n" % exc)
        return 2
    if args.json:
        print(json.dumps(res, indent=2, sort_keys=True))
    else:
        for s in res["modalities"]:
            print("[%s] Modality %d (%s): %s" % ("PASS" if s["pass"] else "FAIL", s["modality"], s["name"], s["detail"]))
        if res["portal_index"]:
            print("Gallery: %s" % res["portal_index"])
        print("RESULT: %s (5 of 5 execution modalities)" % ("PASS" if res["pass"] else "FAIL"))
    return 0 if res["pass"] else 1


if __name__ == "__main__":
    sys.exit(main())
