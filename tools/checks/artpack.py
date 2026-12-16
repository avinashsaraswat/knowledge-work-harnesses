"""tools/checks/artpack.py

Purpose: end-to-end offline check of Artifact Studio (tools/art.py + lib/artpack*.py) across desks,
  starter recipes, staged-script non-execution, source/output bounds, full-pack scrub/secret scan,
  byte-for-byte HTML page regeneration, browser self-reported labels, allowed_signers principal
  resolution, blank sign-off open rulings, revision diffing, and HTML/MIME sanitization.
Reads: plugins/, evals/, recipes/, lib/artpack*.py, tools/art*.py, and docs/artifact-pack-v1.schema.json.
Writes: temporary directories inside tempfile.TemporaryDirectory() only, removed on exit.
Network: none
Exit codes: 0 no FAIL; 1 at least one FAIL; 2 the check crashed.
"""
import importlib.util, json, os, shutil, subprocess, sys, tempfile  # noqa: E401

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
TOOLS = os.path.dirname(HERE)
REPO = os.path.dirname(TOOLS)
for _p in (HERE, TOOLS, os.path.join(REPO, "lib")):
    if _p not in sys.path:
        sys.path.insert(0, _p)
import _artpack_cases as AC  # noqa: E402
import _artpack_diff as ADF  # noqa: E402
import _artpack_harden as AH  # noqa: E402
import _artpack_san as ASN  # noqa: E402
import _checklib as K  # noqa: E402
import artpack as AP  # noqa: E402
import artpack_bounds as AB  # noqa: E402
import stage as STG  # noqa: E402


def _load_try_mod(root):
    spec = importlib.util.spec_from_file_location("kwh_try_mod", os.path.join(root, "try.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _pack_and_verify(art_py, src, out_html, extra_pack=(), extra_verify=()):
    p1 = subprocess.run([sys.executable, "-I", art_py, "pack", src, "-o", out_html, "--json"] + list(extra_pack),
                        capture_output=True, text=True, check=True, timeout=60)
    p2 = subprocess.run([sys.executable, "-I", art_py, "verify", out_html, "--json"] + list(extra_verify),
                        capture_output=True, text=True, timeout=60)
    return json.loads(p1.stdout), p2.returncode, json.loads(p2.stdout)


def body(a, rep):
    root = a.root
    try_mod = _load_try_mod(root)
    art_py = os.path.join(root, "tools", "art.py")
    if not os.path.isfile(os.path.join(root, "docs", "artifact-pack-v1.schema.json")):
        rep.fail("docs/artifact-pack-v1.schema.json", "ART-SCHEMA", "schema file missing", "create docs/artifact-pack-v1.schema.json")
        return

    with tempfile.TemporaryDirectory(dir=AB.safe_temp_base()) as tmp:
        kdir = os.path.join(tmp, "keys")
        os.makedirs(kdir, exist_ok=True)
        kfile = os.path.join(kdir, "id_ed25519")
        subprocess.run(["ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-C", "private-comment@machine.test", "-f", kfile], check=True, timeout=30)
        pub_parts = open(kfile + ".pub", encoding="utf-8").read().strip().split()
        allowed = os.path.join(kdir, "allowed_signers")
        open(allowed, "w", encoding="utf-8").write("auditor@example.test %s %s\n" % (pub_parts[0], pub_parts[1]))
        other_k = os.path.join(kdir, "other_ed25519")
        subprocess.run(["ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-C", "other@example.test", "-f", other_k], check=True, timeout=30)
        oparts = open(other_k + ".pub", encoding="utf-8").read().strip().split()
        wrong_allowed = os.path.join(kdir, "wrong_signers")
        open(wrong_allowed, "w", encoding="utf-8").write("other@example.test %s %s\n" % (oparts[0], oparts[1]))

        # 1. Staged desk: finding-desk (unworked -> FAILED_CHECKS; golden has blank Examiner status -> PENDING_HUMAN_RULING)
        fd_dir = os.path.join(tmp, "fd")
        STG.stage("finding-desk", "update-day-080", fd_dir, repo=root)
        fd_ws = os.path.join(fd_dir, "ws")
        fd_fail_html = os.path.join(tmp, "fd-unworked.artifact.html")
        m_fd0, rc_fd0, v_fd0 = _pack_and_verify(art_py, fd_ws, fd_fail_html)
        if rc_fd0 != 0 or m_fd0["verification_state"] != "FAILED_CHECKS" or v_fd0["evidence_pins_count"] == 0:
            rep.fail("tools/art.py", "ART-DESK-FAIL", "unworked finding-desk expected FAILED_CHECKS, got %r" % m_fd0, "check pack_workspace")

        golden_ws = os.path.join(root, "evals", "finding-desk", "selftest", "update-day-080", "golden", "ws")
        for rel in ("workbook/MRA-CMP-01.md", "workbook/board-summary-MRA-CMP-01-day-080.md", "out/run-report.md"):
            gfile = os.path.join(golden_ws, *rel.split("/"))
            if os.path.isfile(gfile):
                dst = os.path.join(fd_ws, *rel.split("/"))
                os.makedirs(os.path.dirname(dst), exist_ok=True)
                shutil.copyfile(gfile, dst)
        fd_pend_html = os.path.join(tmp, "fd-pending.artifact.html")
        m_fd_p, rc_fd_p, _ = _pack_and_verify(art_py, fd_ws, fd_pend_html, extra_pack=["--parent", fd_fail_html])
        if rc_fd_p != 0 or m_fd_p["verification_state"] != "PENDING_HUMAN_RULING":
            rep.fail("lib/artpack_bounds.py", "ART-FD-SIGNOFF", "finding-desk with blank Examiner status expected PENDING_HUMAN_RULING, got %r" % m_fd_p,
                     "treat blank Examiner status as open ruling")

        # Person fills Examiner status and clears draft summary -> VERIFIED (page stays self-reported; verify --allowed-signers reports signed and verified)
        os.remove(os.path.join(fd_ws, "workbook", "board-summary-MRA-CMP-01-day-080.md"))
        fopt_p = os.path.join(fd_ws, ".desk", "finding-desk.json")
        fopt = json.load(open(fopt_p, encoding="utf-8"))
        fopt["summary_required"] = False
        json.dump(fopt, open(fopt_p, "w", encoding="utf-8"))
        wb_p = os.path.join(fd_ws, "workbook", "MRA-CMP-01.md")
        wb_txt = open(wb_p, encoding="utf-8").read()
        wb_txt = wb_txt.replace("[blank until the Supervisor conveys one in writing]", "Open, under supervisory review")
        wb_txt = wb_txt.replace("[the Supervisor's communication, and its day]", "Supervisory letter, day 62")
        wb_txt = wb_txt.replace("[role, and day]", "Head of Complaints, day 63")
        open(wb_p, "w", encoding="utf-8").write(wb_txt)

        fd_sig_html = os.path.join(tmp, "fd-signed.artifact.html")
        m_sig, rc_sig, v_sig = _pack_and_verify(
            art_py, fd_ws, fd_sig_html, extra_pack=["--sign", kfile],
            extra_verify=["--allowed-signers", allowed, "--require-verified"],
        )
        h_sig = open(fd_sig_html, encoding="utf-8").read()
        p_sig = AP.extract_pack(h_sig)
        if p_sig["receipt"]["signature"]["signer_hint"] != "" or "private-comment" in h_sig:
            rep.fail("tools/_art_sign.py", "ART-SIGNER-HINT", "public key comment leaked into signer_hint", "leave signer_hint empty unless --signer-hint is set")
        if m_sig["signature_verified"] or m_sig["display_state"] != "VERIFIED (self-reported)":
            rep.fail("tools/art.py", "ART-PACK-SELF", "pack reported signature_verified instead of self-reported: %r" % m_sig, "only verify --allowed-signers verifies")
        if "VERIFIED (self-reported)" not in h_sig or "st-verified" in h_sig or "Signature:</b> Verified" in h_sig:
            rep.fail("lib/artpack_html.py", "ART-PAGE-SELF", "HTML page claimed verified signature; browser cannot check ssh-sig", "label every state on page self-reported")
        if rc_sig != 0 or not v_sig["signature_verified"] or v_sig["verified_principal"] != "auditor@example.test" or "signed and verified" not in v_sig["display_state"]:
            rep.fail("tools/art.py", "ART-VERIFY-SIG", "verify --allowed-signers failed to report signed and verified principal: %r" % v_sig, "check verify_signature")

        # --require-verified MUST fail when --allowed-signers is omitted, and signer identity MUST come from allowed_signers (never signer_hint)
        p_no_as = subprocess.run([sys.executable, "-I", art_py, "verify", fd_sig_html, "--require-verified"], capture_output=True, text=True, timeout=20)
        if p_no_as.returncode != 1 or "--allowed-signers is required" not in p_no_as.stderr:
            rep.fail("lib/artpack_io.py", "ART-REQ-VERIFIED", "--require-verified without --allowed-signers did not fail cleanly: %r" % p_no_as.stderr,
                     "fail --require-verified unless --allowed-signers verifies")
        spoof_html = os.path.join(tmp, "fd-spoof-hint.artifact.html")
        _, rc_sp, v_sp = _pack_and_verify(
            art_py, fd_ws, spoof_html, extra_pack=["--sign", kfile, "--signer-hint", "spoofed-ceo@example.test"],
            extra_verify=["--allowed-signers", allowed, "--require-verified"],
        )
        if rc_sp != 0 or v_sp["verified_principal"] != "auditor@example.test" or "spoofed-ceo" in v_sp["display_state"]:
            rep.fail("tools/_art_sign.py", "ART-PRINCIPAL-SOURCE", "signer identity used signer_hint instead of allowed_signers: %r" % v_sp,
                     "resolve principal strictly via ssh-keygen -Y find-principals")
        if subprocess.run([sys.executable, "-I", art_py, "verify", fd_sig_html, "--allowed-signers", wrong_allowed], capture_output=True, timeout=20).returncode != 1:
            rep.fail("tools/_art_sign.py", "ART-WRONG-SIGNER", "wrong allowed_signers accepted signature", "reject unauthorized key")

        # 2. Recipes 03 and 07 + portal build-site self-reported check
        ws3 = try_mod.stage_recipe("03-claim-tieout", os.path.join(tmp, "r3"), check_bounds=False)
        bp = os.path.join(ws3, "brief.md")
        btxt = open(bp, encoding="utf-8").read()
        open(bp, "w", encoding="utf-8").write(btxt.replace("1,248", "1,284"))
        m_r3, rc_r3, _ = _pack_and_verify(art_py, ws3, os.path.join(tmp, "r3.artifact.html"))
        if rc_r3 != 0 or m_r3["verification_state"] != "PENDING_HUMAN_RULING":
            rep.fail("lib/artpack_ws.py", "ART-R03-PENDING", "03-claim-tieout expected PENDING_HUMAN_RULING, got %r" % m_r3, "treat pending sign-off as open ruling")

        ws7 = try_mod.stage_recipe("07-multisession-itops", os.path.join(tmp, "r7"), check_bounds=False)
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
        r7_s1 = os.path.join(tmp, "r7-s1.artifact.html")
        m_r7_1, _, _ = _pack_and_verify(art_py, ws7, r7_s1)
        cp = json.load(open(os.path.join(ws7, ".agents", "state", "checkpoint.json"), encoding="utf-8"))
        roles = ["Engagement Lead", "Client Process Owner"]
        open(os.path.join(ws7, "pack", "rulings.md"), "a", encoding="utf-8").write(
            "\n".join("%s | cleared | %s | 2026-11-24 | reviewed and accepted" % (it["token"], roles[i]) for i, it in enumerate(cp["open_human"])) + "\n"
        )
        open(os.path.join(ws7, "pack", "readout.md"), "w", encoding="utf-8").write(
            base_r7 + "## Sign-off\n\nPrepared for: Engagement Lead (2026-11-24)\nGovernance status: Client reviewed (2026-11-24)\n"
        )
        r7_s2 = os.path.join(tmp, "r7-s2.artifact.html")
        _, rc_r7_2, v_r7_2 = _pack_and_verify(
            art_py, ws7, r7_s2, extra_pack=["--parent", r7_s1, "--sign", kfile],
            extra_verify=["--allowed-signers", allowed, "--require-verified"],
        )
        if m_r7_1["verification_state"] != "PENDING_HUMAN_RULING" or rc_r7_2 != 0 or not v_r7_2["signature_verified"]:
            rep.fail("lib/artpack_ws.py", "ART-R07-FLOW", "07-multisession-itops two-round flow failed: %r / %r" % (m_r7_1, v_r7_2), "check rulings flow")

        p_in, p_out = os.path.join(tmp, "portal-in"), os.path.join(tmp, "portal-out")
        os.makedirs(p_in, exist_ok=True)
        shutil.copyfile(fd_sig_html, os.path.join(p_in, "signed.artifact.html"))
        s_res = json.loads(subprocess.run([sys.executable, "-I", art_py, "build-site", p_in, "--out", p_out, "--json"],
                                          capture_output=True, text=True, check=True, timeout=30).stdout)
        idx_html = open(s_res["index"], encoding="utf-8").read()
        if any("(self-reported)" not in it["display_state"] for it in s_res["items"]) or "st-green" in idx_html:
            rep.fail("tools/_art_site.py", "ART-PORTAL-SELF", "portal page did not label states self-reported", "keep browser states self-reported")
        AC.assert_airgapped(rep, "tools/_art_site.py", idx_html)

        # 3. Sanitizer/MIME/page-parity/all-desks-and-recipes sign-off + bounds/refusal/staged-script/scrub cases
        ASN.run_sanitizer_and_mime_cases(rep, tmp, art_py, AP)
        ASN.run_all_desk_and_recipe_signoff_cases(rep, root, tmp, art_py, STG, try_mod)
        AC.run_bounds_and_security_cases(rep, root, tmp, art_py, AP, AB, STG, try_mod, allowed)
        ADF.run_diff_cases(rep, root, tmp, art_py, AP, STG, try_mod)
        AH.run_hardening_cases(rep, tmp, art_py, AP, fd_sig_html, fd_fail_html, allowed)


if __name__ == "__main__":
    sys.exit(K.main("artpack", __doc__.split("\n")[2], body))
