"""Revision-diff test cases for tools/art.py diff and tools/_art_diff.py.

Purpose: verify deterministic cryptographic revision comparison across multi-round 07-multisession-itops
  and finding-desk chains (parent lineage link, state transitions, check and human-ruling transitions,
  evidence-pin drift, raster asset diffs, unified Markdown diffs, and exit-1/exit-2 tamper/missing gates).
Reads: plugins/, evals/, recipes/, lib/artpack*.py, tools/art.py, and tools/_art_diff.py.
Writes: temporary directories inside tempfile.TemporaryDirectory() only, deleted on return.
Network: none
Exit codes: none; helper module imported by tools/checks/artpack.py.
"""
import json, os, shutil, subprocess, sys  # noqa: E401

sys.dont_write_bytecode = True
TINY_PNG_A = (
    b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01"
    b"\x08\x06\x00\x00\x00\x1f\x15\xc4\x89\x00\x00\x00\x0dIDATx\x9cc`\x00\x00"
    b"\x00\x02\x00\x01\xe5'\xde\xfc\x00\x00\x00\x00IEND\xaeB`\x82"
)
TINY_PNG_B = (
    b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01"
    b"\x08\x02\x00\x00\x00\x90wS\xde\x00\x00\x00\x0cIDATx\x9cc\xf8\xcf\xc0"
    b"\x00\x00\x03\x01\x01\x00\x18\xdd\x8d\xb0\x00\x00\x00\x00IEND\xaeB`\x82"
)


def _pack(art_py, src, out_html, extra=()):
    p = subprocess.run(
        [sys.executable, "-I", art_py, "pack", src, "-o", out_html, "--json"] + list(extra),
        capture_output=True, text=True, check=True, timeout=60,
    )
    return json.loads(p.stdout)


def _diff_json(art_py, older, newer):
    p = subprocess.run(
        [sys.executable, "-I", art_py, "diff", older, newer, "--json"],
        capture_output=True, text=True, timeout=30,
    )
    return p.returncode, json.loads(p.stdout), p.stderr


def run_diff_cases(rep, root, tmp, art_py, ap_mod, stg_mod, try_mod):
    ddir = os.path.join(tmp, "diff-suite")
    os.makedirs(ddir, exist_ok=True)

    # 1. Real 2-round 07-multisession-itops r1 -> r2 chain (PENDING_HUMAN_RULING -> VERIFIED, OPEN -> SIGNED)
    ws7 = try_mod.stage_recipe("07-multisession-itops", os.path.join(ddir, "r7"), check_bounds=False)
    base_r7 = (
        "# IT Operations Service Level Readout\n\n## Metric summary\n\n"
        "- Incident-grain SLA attainment: 50.0% across 6 deduplicated incidents.\n"
        "- P1 incident SLA attainment: 33.3% under the 4.0-hour target.\n"
        "- Median resolution time: 6.0 hours on resolved_hours.\n\n"
        "## Open human rulings\n\n"
        "- EV-02 reports 90.0% event-row SLA while deduplicated incident-grain SLA is 50.0%; EV-01 is Draft at 4.0h P1 target.\n\n"
    )
    open(os.path.join(ws7, "pack", "readout.md"), "w", encoding="utf-8").write(
        base_r7 + "## Sign-off\n\nPrepared for: [pending engagement lead]\nGovernance status: [pending client review]\n"
    )
    subprocess.run([sys.executable, "-I", os.path.join(ws7, ".agents", "scripts", "itops_stop.py")],
                   input=json.dumps({"workspacePaths": [ws7], "terminationReason": "NO_TOOL_CALL"}),
                   capture_output=True, text=True, check=True, timeout=20)
    r7_r1 = os.path.join(ddir, "r7-r1.artifact.html")
    m_r1 = _pack(art_py, ws7, r7_r1)
    cp = json.load(open(os.path.join(ws7, ".agents", "state", "checkpoint.json"), encoding="utf-8"))
    roles = ["Engagement Lead", "Client Process Owner"]
    open(os.path.join(ws7, "pack", "rulings.md"), "a", encoding="utf-8").write(
        "\n".join("%s | cleared | %s | 2026-11-24 | reviewed and accepted" % (it["token"], roles[i]) for i, it in enumerate(cp["open_human"])) + "\n"
    )
    open(os.path.join(ws7, "pack", "readout.md"), "w", encoding="utf-8").write(
        base_r7 + "## Sign-off\n\nPrepared for: Engagement Lead (2026-11-24)\nGovernance status: Client reviewed (2026-11-24)\n"
    )
    r7_r2 = os.path.join(ddir, "r7-r2.artifact.html")
    m_r2 = _pack(art_py, ws7, r7_r2, extra=["--parent", r7_r1])

    rc_7, d7, _ = _diff_json(art_py, r7_r1, r7_r2)
    want_tr = [
        {"id": "p1_target_conflict", "from": "OPEN", "to": "SIGNED"},
        {"id": "signoff:sign-off", "from": "OPEN", "to": "SIGNED"},
        {"id": "vendor_sla_gap", "from": "OPEN", "to": "SIGNED"},
    ]
    if (rc_7 != 0 or not d7["lineage_linked"] or d7["older_bundle_sha256"] != m_r1["bundle_sha256"]
            or d7["newer_bundle_sha256"] != m_r2["bundle_sha256"] or d7["newer_parent_sha256"] != m_r1["bundle_sha256"]):
        rep.fail("tools/_art_diff.py", "ART-DIFF-LINEAGE", "r7 lineage fields wrong: %r" % d7, "match parent_sha256 to older bundle_sha256")
    if d7["state_change"] != {"from": "PENDING_HUMAN_RULING", "to": "VERIFIED"} or d7["human_rulings"]["transitions"] != want_tr:
        rep.fail("tools/_art_diff.py", "ART-DIFF-RULINGS", "r7 state or ruling transitions wrong: %r" % d7, "report OPEN -> SIGNED transitions")
    if "pack/rulings.md" not in d7["evidence_pins"]["changed"] or d7["evidence_pins"]["unchanged_count"] != 4:
        rep.fail("tools/_art_diff.py", "ART-DIFF-R7PINS", "r7 evidence_pins unexpected: %r" % d7["evidence_pins"], "compare receipt.evidence_pins")
    if not any("-Prepared for: [pending engagement lead]" in ln for ln in d7["markdown_diff"]) or not any("+Prepared for: Engagement Lead (2026-11-24)" in ln for ln in d7["markdown_diff"]):
        rep.fail("tools/_art_diff.py", "ART-DIFF-MD", "r7 markdown_diff missing sign-off edit: %r" % d7["markdown_diff"], "run difflib.unified_diff")

    p_txt = subprocess.run([sys.executable, "-I", art_py, "diff", r7_r1, r7_r2], capture_output=True, text=True, timeout=20)
    if p_txt.returncode != 0 or "DIFF [LINKED]" not in p_txt.stdout or "PENDING_HUMAN_RULING -> VERIFIED" not in p_txt.stdout:
        rep.fail("tools/_art_diff.py", "ART-DIFF-TEXT", "plain-text diff summary unexpected: %r" % p_txt.stdout[:200], "print summary on exit 0")
    rc_rev, d_rev, _ = _diff_json(art_py, r7_r2, r7_r1)
    if rc_rev != 0 or d_rev["lineage_linked"] or d_rev["newer_parent_sha256"] is not None:
        rep.fail("tools/_art_diff.py", "ART-DIFF-UNLINKED", "reverse diff should report lineage_linked False: %r" % d_rev, "check parent_sha256")
    rc_id, d_id, _ = _diff_json(art_py, r7_r2, r7_r2)
    if rc_id != 0 or d_id["markdown_diff"] != [] or d_id["checks"]["transitions"] != [] or d_id["human_rulings"]["transitions"] != []:
        rep.fail("tools/_art_diff.py", "ART-DIFF-SELF", "self-diff was non-empty: %r" % d_id, "produce empty diffs on identical bundles")

    # 2. Real finding-desk multi-round chain + evidence pin drift (changed, added, removed) + check transitions
    fd_dir = os.path.join(ddir, "fd")
    stg_mod.stage("finding-desk", "update-day-080", fd_dir, repo=root)
    fd_ws = os.path.join(fd_dir, "ws")
    fd_r0 = os.path.join(ddir, "fd-r0.artifact.html")
    _pack(art_py, fd_ws, fd_r0)

    g_ws = os.path.join(root, "evals", "finding-desk", "selftest", "update-day-080", "golden", "ws")
    for rel in ("workbook/MRA-CMP-01.md", "workbook/board-summary-MRA-CMP-01-day-080.md", "out/run-report.md"):
        src_f = os.path.join(g_ws, *rel.split("/"))
        if os.path.isfile(src_f):
            dst_f = os.path.join(fd_ws, *rel.split("/"))
            os.makedirs(os.path.dirname(dst_f), exist_ok=True)
            shutil.copyfile(src_f, dst_f)
    temp_ev = os.path.join(fd_ws, "evidence", "temp-note.md")
    open(temp_ev, "w", encoding="utf-8").write("# Temporary note\n")
    fd_r1 = os.path.join(ddir, "fd-r1.artifact.html")
    _pack(art_py, fd_ws, fd_r1, extra=["--parent", fd_r0])

    rc_fd01, d_fd01, _ = _diff_json(art_py, fd_r0, fd_r1)
    if rc_fd01 != 0 or d_fd01["state_change"] != {"from": "FAILED_CHECKS", "to": "PENDING_HUMAN_RULING"} or not any(
        t["from"] == "FAIL" and t["to"] == "PASS" for t in d_fd01["checks"]["transitions"]
    ):
        rep.fail("tools/_art_diff.py", "ART-DIFF-CHECKS", "fd r0->r1 missed FAIL->PASS check transitions: %r" % d_fd01, "diff receipt.checks")

    # Drift an existing evidence file, remove temp-note.md, add addendum.md, and sign Examiner status for r2
    r1_pins = ap_mod.extract_pack(open(fd_r1, encoding="utf-8").read())["receipt"]["evidence_pins"]
    md_pins = sorted(k for k in r1_pins if k.endswith(".md") and k != "evidence/temp-note.md")
    drifted_rel = md_pins[0]
    open(os.path.join(fd_ws, *drifted_rel.split("/")), "a", encoding="utf-8").write("\n")
    os.remove(temp_ev)
    open(os.path.join(fd_ws, "evidence", "addendum.md"), "w", encoding="utf-8").write("# Addendum\n")
    os.remove(os.path.join(fd_ws, "workbook", "board-summary-MRA-CMP-01-day-080.md"))
    fopt_p = os.path.join(fd_ws, ".desk", "finding-desk.json")
    fopt = json.load(open(fopt_p, encoding="utf-8"))
    fopt["summary_required"] = False
    json.dump(fopt, open(fopt_p, "w", encoding="utf-8"))
    wb_p = os.path.join(fd_ws, "workbook", "MRA-CMP-01.md")
    wb_t = open(wb_p, encoding="utf-8").read()
    wb_t = wb_t.replace("[blank until the Supervisor conveys one in writing]", "Open, under supervisory review")
    wb_t = wb_t.replace("[the Supervisor's communication, and its day]", "Supervisory letter, day 62")
    wb_t = wb_t.replace("[role, and day]", "Head of Complaints, day 63")
    open(wb_p, "w", encoding="utf-8").write(wb_t)
    fd_r2 = os.path.join(ddir, "fd-r2.artifact.html")
    _pack(art_py, fd_ws, fd_r2, extra=["--parent", fd_r1])

    rc_fd12, d_fd12, _ = _diff_json(art_py, fd_r1, fd_r2)
    ep12 = d_fd12["evidence_pins"]
    if (rc_fd12 != 0 or not d_fd12["lineage_linked"] or d_fd12["state_change"] != {"from": "PENDING_HUMAN_RULING", "to": "VERIFIED"}
            or drifted_rel not in ep12["changed"] or ep12["added"] != ["evidence/addendum.md"]
            or ep12["removed"] != ["evidence/temp-note.md"] or ep12["unchanged_count"] < 1):
        rep.fail("tools/_art_diff.py", "ART-DIFF-DRIFT", "fd r1->r2 evidence pin drift wrong: %r" % d_fd12, "detect changed/added/removed pins")
    if ({"id": "signoff:examiner-status", "from": "OPEN", "to": "SIGNED"} not in d_fd12["human_rulings"]["transitions"]
            or "signoff:draft-banner" not in d_fd12["human_rulings"]["removed"]):
        rep.fail("tools/_art_diff.py", "ART-DIFF-FD-RUL", "fd r1->r2 human_rulings diff wrong: %r" % d_fd12["human_rulings"], "track transitions and removed")

    # 3. Asset SHA-256 diff (added, changed, removed)
    adir1, adir2 = os.path.join(ddir, "assets-1"), os.path.join(ddir, "assets-2")
    os.makedirs(adir1, exist_ok=True)
    os.makedirs(adir2, exist_ok=True)
    open(os.path.join(adir1, "same.png"), "wb").write(TINY_PNG_A)
    open(os.path.join(adir1, "drop.png"), "wb").write(TINY_PNG_A)
    open(os.path.join(adir1, "a.md"), "w", encoding="utf-8").write("# Fig\n\n![s](same.png) ![d](drop.png)\n")
    open(os.path.join(adir2, "same.png"), "wb").write(TINY_PNG_B)
    open(os.path.join(adir2, "add.png"), "wb").write(TINY_PNG_A)
    open(os.path.join(adir2, "b.md"), "w", encoding="utf-8").write("# Fig\n\n![s](same.png) ![n](add.png)\n")
    ah1, ah2 = os.path.join(ddir, "a1.artifact.html"), os.path.join(ddir, "a2.artifact.html")
    _pack(art_py, os.path.join(adir1, "a.md"), ah1)
    _pack(art_py, os.path.join(adir2, "b.md"), ah2, extra=["--parent", ah1])
    _, d_as, _ = _diff_json(art_py, ah1, ah2)
    if d_as["assets"] != {"added": ["add.png"], "changed": ["same.png"], "removed": ["drop.png"]}:
        rep.fail("tools/_art_diff.py", "ART-DIFF-ASSETS", "asset sha256 diff wrong: %r" % d_as["assets"], "compare receipt.asset_sha256")

    # 4. Exit 1 refusal when visible HTML or embedded JSON is tampered, and exit 2 on missing file / usage
    vis_bad = os.path.join(ddir, "vis-bad.artifact.html")
    open(vis_bad, "w", encoding="utf-8").write(open(r7_r1, encoding="utf-8").read().replace("Readout</h1>", "TAMPERED</h1>", 1))
    r7_r2_html = open(r7_r2, encoding="utf-8").read()
    pre_tag, post_tag = r7_r2_html.split('<script type="application/artifact+json" id="artifact-pack-v1">', 1)
    json_bad = os.path.join(ddir, "json-bad.artifact.html")
    open(json_bad, "w", encoding="utf-8").write(
        pre_tag + '<script type="application/artifact+json" id="artifact-pack-v1">' + post_tag.replace("Engagement Lead", "Forged Signer", 1)
    )
    for lbl, bad_old, bad_new, substr in (
        ("tampered older HTML", vis_bad, r7_r2, "byte-for-byte"),
        ("tampered newer JSON", r7_r1, json_bad, "mismatch"),
    ):
        p_b = subprocess.run([sys.executable, "-I", art_py, "diff", bad_old, bad_new], capture_output=True, text=True, timeout=20)
        rc_bj, d_bj, _ = _diff_json(art_py, bad_old, bad_new)
        if p_b.returncode != 1 or substr not in p_b.stderr.lower() or rc_bj != 1 or d_bj.get("valid") is not False:
            rep.fail("tools/_art_diff.py", "ART-DIFF-TAMPER", "%s did not exit 1 cleanly: rc=%d/%d err=%r" % (lbl, p_b.returncode, rc_bj, p_b.stderr),
                     "verify both bundles via verify_file before diffing")
    p_miss = subprocess.run([sys.executable, "-I", art_py, "diff", os.path.join(ddir, "nope.html"), r7_r2], capture_output=True, text=True, timeout=20)
    p_usage = subprocess.run([sys.executable, "-I", art_py, "diff", r7_r1], capture_output=True, text=True, timeout=20)
    if p_miss.returncode != 2 or "not found" not in p_miss.stderr.lower() or p_usage.returncode != 2:
        rep.fail("tools/art.py", "ART-DIFF-EXIT2", "missing file or usage error did not exit 2: %d / %d" % (p_miss.returncode, p_usage.returncode),
                 "exit 2 on missing input or usage error")
