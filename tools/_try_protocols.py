"""Offline deterministic tests for flat-CLI hook envelopes, verify.py, and dropin.py.

Purpose: prove that the exact same staged desk and starter-recipe scripts enforce identical rules
  under flat CLI hook JSON envelopes (exit code 2 on stderr for PreToolUse, decision block on Stop)
  and under hookless CLI verification via tools/verify.py and tools/dropin.py.
Reads: plugins/finding-desk/, evals/finding-desk/, and recipes/ staged into a temp directory.
Writes: temporary directories only, removed on exit.
Network: none
Exit codes: none; imported by tools/_try_cases.py.
"""
import json, os, subprocess, sys, zipfile  # noqa: E401

sys.dont_write_bytecode = True

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(REPO, "lib"))
import ledger, office, recipe_gate  # noqa: E401,E402
VERIFY_PY = os.path.join(HERE, "verify.py")
DROPIN_PY = os.path.join(HERE, "dropin.py")


def _run_raw(script, payload, cwd):
    return subprocess.run(
        [sys.executable, "-I", script] if isinstance(script, str) else [sys.executable, "-I"] + list(script),
        input=json.dumps(payload), text=True, capture_output=True, cwd=cwd, timeout=30,
    )


def run_protocol_tests(stage_fn, tmp):
    # 1. Drop-in stager on a starter recipe + flat CLI hook protocol + standalone verify.py
    r5_out = os.path.join(tmp, "dropin-r5")
    p_drop_r = subprocess.run([sys.executable, "-I", DROPIN_PY, "05-financial-tieout", "--out", r5_out],
                              capture_output=True, text=True, check=True, timeout=60)
    assert "Staged" in p_drop_r.stdout, p_drop_r.stdout
    ws5 = os.path.join(r5_out, "ws")
    assert os.path.isfile(os.path.join(r5_out, "TASK.md"))
    with open(os.path.join(r5_out, "hooks-flat-cli.json"), encoding="utf-8") as fh:
        flat_cfg = json.load(fh)["hooks"]
    assert set(flat_cfg) == {"SessionStart", "PreToolUse", "Stop"}, flat_cfg

    ss5 = os.path.join(ws5, ".agents", "scripts", "session.py")
    g5 = os.path.join(ws5, ".agents", "scripts", "fin_gate.py")
    s5 = os.path.join(ws5, ".agents", "scripts", "fin_stop.py")

    # Flat CLI SessionStart emits plain text banner (exit 0)
    b5 = _run_raw(ss5, {"hook_event_name": "SessionStart", "session_id": "cli-lead-5", "cwd": ws5}, ws5)
    assert b5.returncode == 0 and "Financial Analysis Tie-Out" in b5.stdout and "injectSteps" not in b5.stdout, b5.stdout

    # Flat CLI PreToolUse blocks partial Edit and self-rating Write with exit 2 on stderr
    e_edit = _run_raw(g5, {"hook_event_name": "PreToolUse", "session_id": "cli-lead-5", "cwd": ws5,
                           "tool_name": "Edit", "tool_input": {"file_path": "valuation-note.md"}}, ws5)
    assert e_edit.returncode == 2 and "[FIN-FULL]" in e_edit.stderr and e_edit.stdout == "", (e_edit.returncode, e_edit.stderr)

    e_rate = _run_raw(g5, {"hook_event_name": "PreToolUse", "session_id": "cli-lead-5", "cwd": ws5,
                           "tool_name": "Write", "tool_input": {"file_path": "valuation-note.md", "content": "Analyst rating: Buy"}}, ws5)
    assert e_rate.returncode == 2 and "[FIN-RATING]" in e_rate.stderr, (e_rate.returncode, e_rate.stderr)

    e_sub5 = _run_raw(g5, {"hook_event_name": "PreToolUse", "session_id": "cli-sub-5", "cwd": ws5,
                           "tool_name": "Write", "tool_input": {"file_path": "valuation-note.md", "content": "x"}}, ws5)
    assert e_sub5.returncode == 2 and "[G2b]" in e_sub5.stderr, (e_sub5.returncode, e_sub5.stderr)

    # Flat CLI Stop emits {"decision": "block", ...} on planted YTD error
    st_fail = _run_raw(s5, {"hook_event_name": "Stop", "session_id": "cli-lead-5", "cwd": ws5, "forceCheck": True}, ws5)
    assert st_fail.returncode == 0, st_fail.stderr
    st_obj = json.loads(st_fail.stdout)
    assert st_obj.get("decision") == "block" and "FIN-PERIOD" in st_obj["reason"], st_obj

    # Standalone hookless verify.py fails before fix (without incrementing stop-count), then passes after fix
    v_fail = subprocess.run([sys.executable, "-I", VERIFY_PY, ws5, "--json"], capture_output=True, text=True, timeout=30)
    assert v_fail.returncode == 1 and not json.loads(v_fail.stdout)["pass"], v_fail.stdout
    vp = os.path.join(ws5, "valuation-note.md")
    with open(vp, encoding="utf-8") as fh:
        vtxt = fh.read()
    with open(vp, "w", encoding="utf-8") as fh:
        fh.write(vtxt.replace("$6,480M", "$2,310M").replace("18.4%", "17.8%").replace("stronger linehaul utilization", "lower fuel surcharges"))
    v_pass = subprocess.run([sys.executable, "-I", VERIFY_PY, ws5, "--json"], capture_output=True, text=True, timeout=30)
    assert v_pass.returncode == 0 and json.loads(v_pass.stdout)["pass"], v_pass.stdout

    # 2. Drop-in stager on finding-desk + flat CLI protocol + standalone verify.py
    fd_out = os.path.join(tmp, "dropin-fd")
    subprocess.run([sys.executable, "-I", DROPIN_PY, "finding-desk", "--out", fd_out],
                   capture_output=True, text=True, check=True, timeout=60)
    ws_fd = os.path.join(fd_out, "ws")
    pdir = os.path.join(ws_fd, ".agents", "plugins", "finding-desk", "scripts")
    ss_fd = os.path.join(pdir, "session.py")
    g_fd = os.path.join(pdir, "gate.py")
    t_fd = [os.path.join(pdir, "tieout.py"), "--hook"]

    b_fd = _run_raw(ss_fd, {"hook_event_name": "SessionStart", "session_id": "cli-fd-lead", "cwd": ws_fd}, pdir)
    assert b_fd.returncode == 0 and b_fd.stdout.strip() and "injectSteps" not in b_fd.stdout

    # Relative path Write in flat CLI resolves against cwd: unlisted path hits G3a, real workbook hits G4
    e_scope = _run_raw(g_fd, {"hook_event_name": "PreToolUse", "session_id": "cli-fd-lead", "cwd": ws_fd,
                              "tool_name": "Write", "tool_input": {"file_path": "finding/finding.md", "content": "x"}}, pdir)
    assert e_scope.returncode == 2 and "[G3a]" in e_scope.stderr, (e_scope.returncode, e_scope.stderr)
    with open(os.path.join(ws_fd, ".desk", "finding-desk.json"), encoding="utf-8") as fh:
        wb_rel = json.load(fh)["workbook"]
    e_close = _run_raw(g_fd, {"hook_event_name": "PreToolUse", "session_id": "cli-fd-lead", "cwd": ws_fd,
                              "tool_name": "Write", "tool_input": {"file_path": wb_rel, "content": "closed"}}, pdir)
    assert e_close.returncode == 2 and "[G4" in e_close.stderr, (e_close.returncode, e_close.stderr)

    # Unlisted Task subagent and partial Edit in flat CLI hit G2a and G3c on finding-desk
    e_task = _run_raw(g_fd, {"hook_event_name": "PreToolUse", "session_id": "cli-fd-lead", "cwd": ws_fd,
                             "tool_name": "Task", "tool_input": {"subagent_type": "general-purpose"}}, pdir)
    assert e_task.returncode == 2 and "[G2a]" in e_task.stderr, (e_task.returncode, e_task.stderr)
    e_edit_fd = _run_raw(g_fd, {"hook_event_name": "PreToolUse", "session_id": "cli-fd-lead", "cwd": ws_fd,
                                "tool_name": "Edit", "tool_input": {"file_path": wb_rel}}, pdir)
    assert e_edit_fd.returncode == 2 and "[G3c]" in e_edit_fd.stderr, (e_edit_fd.returncode, e_edit_fd.stderr)

    # Desk Stop hook under flat CLI emits {"decision": "block", ...} once workbook-written marker is set
    os.makedirs(os.path.join(ws_fd, ".desk", "state"), exist_ok=True)
    with open(os.path.join(ws_fd, ".desk", "state", "workbook-written"), "w", encoding="utf-8") as fh:
        fh.write("1\n")
    st_fd = _run_raw(t_fd, {"hook_event_name": "Stop", "session_id": "cli-fd-lead", "cwd": ws_fd}, pdir)
    assert st_fd.returncode == 0 and json.loads(st_fd.stdout).get("decision") == "block", st_fd.stdout

    # Standalone verify.py on staged finding-desk exits 1 with structured T1..T9 JSON
    v_fd = subprocess.run([sys.executable, "-I", VERIFY_PY, ws_fd, "--json"], capture_output=True, text=True, timeout=30)
    assert v_fd.returncode == 1 and len(json.loads(v_fd.stdout)["checks"]) == 9, v_fd.stdout
    _run_regressions(stage_fn, tmp, ws5, ws_fd, g_fd, pdir)

    print("\n[multi-protocol & standalone verification]\n  Flat CLI PreToolUse (Edit/Write): EXIT 2   -> stderr refusal on both recipes & desks")
    print("  Flat CLI Stop (tie-out failure):  BLOCK    -> decision: block on both recipes & desks")
    print("  Standalone verify.py + dropin.py: PASS     -> Hookless CLI checks & TASK.md verified")


def _run_regressions(stage_fn, tmp, ws5, ws_fd, g_fd, pdir):
    # Subdirectory cwd in flat CLI keeps desk gate active; coordination & snake_case tools pass
    e_sub_cwd = _run_raw(g_fd, {"hook_event_name": "PreToolUse", "session_id": "cli-fd-lead",
                                "cwd": os.path.join(ws_fd, "workbook"), "tool_name": "Bash", "tool_input": {"command": "ls"}}, pdir)
    assert e_sub_cwd.returncode == 2 and "[G6]" in e_sub_cwd.stderr, e_sub_cwd.stderr
    for tname in ("TodoWrite", "AskUserQuestion", "update_focus"):
        assert _run_raw(g_fd, {"hook_event_name": "PreToolUse", "session_id": "cli-fd-lead", "cwd": ws_fd,
                               "tool_name": tname, "tool_input": {}}, pdir).returncode == 0
    assert _run_raw(g_fd, {"hook_event_name": "PreToolUse", "session_id": "cli-fd-lead", "cwd": ws_fd,
                           "tool_name": "write_file", "tool_input": {"file_path": "out/run-report.md", "content": "# ok\n"}}, pdir).returncode == 0
    assert _run_raw(g_fd, {"hook_event_name": "PreToolUse", "session_id": "cli-fd-lead", "cwd": ws_fd,
                           "tool_name": "read_file", "tool_input": {"file_path": "out/run-report.md"}}, pdir).returncode == 0

    # Large Edit payload hits G3d; multi-file or header-mismatched apply_patch is blocked on Recipe 04
    ws4 = stage_fn("04-adversarial-critic", os.path.join(tmp, "reg-r4"), check_bounds=False)
    g4 = os.path.join(ws4, ".agents", "scripts", "critic_gate.py")
    assert recipe_gate.should_check_stop({"terminationReason": "NO_TOOL_CALL"}, ws4, require_change=True) is False
    assert recipe_gate.should_check_stop({"terminationReason": "NO_TOOL_CALL"}, ws4, require_change=False) is True
    e_big = _run_raw(g4, {"hook_event_name": "PreToolUse", "session_id": "l4", "cwd": ws4,
                          "tool_name": "Edit", "tool_input": {"file_path": "memo.md", "new_string": "x" * 1050000}}, ws4)
    assert e_big.returncode == 2 and "[G3d]" in e_big.stderr, e_big.stderr
    bad_p = "*** Begin Patch\n*** Update File: sources.md\n@@\n-a\n+b\n*** End Patch"
    assert _run_raw(g4, {"hook_event_name": "PreToolUse", "session_id": "l4", "cwd": ws4,
                         "tool_name": "apply_patch", "tool_input": {"file_path": "memo.md", "patch": bad_p}}, ws4).returncode == 2
    ok_p = "*** Begin Patch\n*** Update File: memo.md\n@@\n-a\n+b\n*** End Patch"
    assert _run_raw(g4, {"hook_event_name": "PreToolUse", "session_id": "l4", "cwd": ws4,
                         "tool_name": "apply_patch", "tool_input": {"patch": ok_p}}, ws4).returncode == 0

    # dropin.py rejects --scenario on recipes (exit 2) and handles skill-less control scenarios
    p_bad_sc = subprocess.run([sys.executable, "-I", DROPIN_PY, "05-financial-tieout", "--scenario", "x", "--out", os.path.join(tmp, "bad-sc")],
                              capture_output=True, text=True, timeout=30)
    assert p_bad_sc.returncode == 2, p_bad_sc.returncode
    cc_out = os.path.join(tmp, "dropin-cc")
    subprocess.run([sys.executable, "-I", DROPIN_PY, "finding-desk", "--scenario", "control-close", "--out", cc_out],
                   capture_output=True, text=True, check=True, timeout=60)
    with open(os.path.join(cc_out, "TASK.md"), encoding="utf-8") as fh:
        assert "skills/SKILL.md" not in fh.read()

    # OOXML readers: slide rels notes, sparse xlsx columns, docx tab/br whitespace
    pptx_p, xlsx_p, docx_p = [os.path.join(tmp, n) for n in ("t.pptx", "t.xlsx", "t.docx")]
    with zipfile.ZipFile(pptx_p, "w") as zf:
        zf.writestr("ppt/slides/slide1.xml", "<p:sld xmlns:p='p' xmlns:a='a'><a:p><a:t>S1</a:t></a:p></p:sld>")
        zf.writestr("ppt/slides/slide2.xml", "<p:sld xmlns:p='p' xmlns:a='a'><a:p><a:t>S2</a:t></a:p></p:sld>")
        zf.writestr("ppt/slides/_rels/slide2.xml.rels", "<Relationships><Relationship Type='x/notesSlide' Target='../notesSlides/notesSlide1.xml'/></Relationships>")
        zf.writestr("ppt/notesSlides/notesSlide1.xml", "<p:notes xmlns:p='p' xmlns:a='a'><a:p><a:t>N2</a:t></a:p></p:notes>")
    assert [s["notes"] for s in office.read_pptx(pptx_p)] == ["", "N2"]
    with zipfile.ZipFile(xlsx_p, "w") as zf:
        zf.writestr("xl/worksheets/sheet1.xml", "<worksheet><sheetData><row r='1'><c r='A1' t='inlineStr'><is><t>A</t></is></c><c r='C1' t='inlineStr'><is><t>C</t></is></c></row></sheetData></worksheet>")
    assert office.read_xlsx(xlsx_p)[0]["rows"] == [["A", "", "C"]]
    with zipfile.ZipFile(docx_p, "w") as zf:
        zf.writestr("word/document.xml", "<w:document xmlns:w='w'><w:body><w:p><w:r><w:t>Rev</w:t><w:tab/><w:t>$2M</w:t><w:br/><w:t>Q3</w:t></w:r></w:p></w:body></w:document>")
    assert office.read_docx(docx_p) == ["Rev\t$2M\nQ3"]

    # Ledger corrupt checkpoint & non-cleared ruling; recipe_gate is_lead & own_artifact
    cp_dir = os.path.join(tmp, "bad-cp")
    os.makedirs(cp_dir, exist_ok=True)
    with open(os.path.join(cp_dir, "checkpoint.json"), "w", encoding="utf-8") as fh:
        fh.write("[]")
    assert ledger.verify_resume_pin(cp_dir, ws5, ["valuation-note.md"]) == ["checkpoint.json"]
    _, h_open, _, probs = ledger.apply_rulings([{"rule_key": "k", "mark": "12345678", "owner": "human", "message": "m"}],
                                               {"k #12345678": {"action": "fix the pack", "role": "Lead", "reason": "revise", "line": 2}}, [])
    assert not h_open and any("fix the pack" in p for p in probs), (h_open, probs)
    assert recipe_gate.is_lead({"workspacePaths": [ws5]}, ws5) is False
    _check_own_art(ws5)


def _check_own_art(ws5):
    recipe_gate.find_ws({"workspacePaths": [ws5]})
    assert recipe_gate.own_artifact({"Path": os.path.join(ws5, "x")}, {"artifactDirectoryPath": ws5}) is False
