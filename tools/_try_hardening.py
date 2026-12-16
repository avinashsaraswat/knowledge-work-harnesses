"""Offline tests that the readers, gates and stagers refuse hostile input.

Purpose: prove that the Office readers refuse a DTD, an oversized member and a far column; that the
  recipe 01 gate refuses .git/ and non-Markdown targets; that receipt scoring runs no git command on
  settings changed since staging; that the recon tie-out refuses an opt-in path outside the workspace;
  and that dropin.py and showcase.py refuse a non-empty --out and quote the paths they write.
Reads: lib/office.py, plugins/, evals/ and recipes/ staged into a temp directory.
Writes: temporary directories only, removed on exit.
Network: none
Exit codes: none; imported by tools/_try_cases.py.
"""
import json
import os
import shlex
import subprocess
import sys
import zipfile

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
for _p in (HERE, os.path.join(REPO, "lib")):
    if _p not in sys.path:
        sys.path.insert(0, _p)
import _receipt  # noqa: E402
import office  # noqa: E402
import stage  # noqa: E402

DOC = "<w:document xmlns:w='w'><w:body><w:p><w:r><w:t>ok</w:t></w:r></w:p></w:body></w:document>"
SLIDE = "<p:sld xmlns:p='p' xmlns:a='a'><a:p><a:t>ok</a:t></a:p></p:sld>"
SHEET = "<worksheet><sheetData><row r='1'><c r='%s'><v>1</v></c></row></sheetData></worksheet>"
DTD = "<!DOCTYPE x [<!ENTITY a 'b'>]>"


def _run(argv, payload=None, cwd=None):
    return subprocess.run(argv, input=None if payload is None else json.dumps(payload), capture_output=True, text=True, cwd=cwd, timeout=90)


def _refused(fn, path, word):
    try:
        fn(path)
    except ValueError as exc:
        assert word in str(exc), exc
        return
    raise AssertionError("%s read %s without refusing it" % (fn.__name__, os.path.basename(path)))


def _zip(path, members):
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as zf:
        for name, data in members.items():
            zf.writestr(name, data)
    return path


def _office(tmp):
    path = os.path.join(tmp, "hostile.zip")
    rels = {"ppt/slides/slide1.xml": SLIDE, "ppt/slides/_rels/slide1.xml.rels": DTD + "<Relationships/>"}
    notes = {"ppt/slides/slide1.xml": SLIDE, "ppt/notesSlides/notesSlide1.xml": DTD + SLIDE}
    shared = {"xl/sharedStrings.xml": DTD + "<sst/>", "xl/worksheets/sheet1.xml": SHEET % "A1"}
    for fn, members in ((office.read_docx, {"word/document.xml": DTD + DOC}),
                        (office.read_docx, {"word/document.xml": "<!doctype x>" + DOC}),
                        (office.read_docx, {"word/document.xml": ("<?xml version='1.0' encoding='UTF-16'?>" + DTD + DOC).encode("utf-16")}),
                        (office.read_pptx, {"ppt/slides/slide1.xml": DTD + SLIDE}), (office.read_pptx, rels), (office.read_pptx, notes),
                        (office.read_xlsx, {"xl/worksheets/sheet1.xml": DTD + SHEET % "A1"}), (office.read_xlsx, shared)):
        _refused(fn, _zip(path, members), "<!DOCTYPE")
    big = " " * (office.MAX_MEMBER + 1)
    for fn, name in ((office.read_docx, "word/document.xml"), (office.read_pptx, "ppt/slides/slide1.xml"), (office.read_xlsx, "xl/worksheets/sheet1.xml")):
        _refused(fn, _zip(path, {name: big}), "unpacks to")
    _refused(office.read_xlsx, _zip(path, {"xl/worksheets/sheet1.xml": SHEET % "XFE1"}), "past column 16384")
    assert len(office.read_xlsx(_zip(path, {"xl/worksheets/sheet1.xml": SHEET % "XFD1"}))[0]["rows"][0]) == 16384
    assert office.read_docx(_zip(path, {"word/document.xml": DOC})) == ["ok"]


def _filing_gate(stage_fn, tmp):
    ws = stage_fn("01-verified-filing", os.path.join(tmp, "gate-r1"), check_bounds=False)
    gate = os.path.join(ws, ".agents", "scripts", "gate.py")
    os.makedirs(os.path.join(ws, "Notes", ".private"))
    for rel in ("plain.txt", ".hidden.md", "Notes/.private/a.md", "Notes/ok.md"):
        with open(os.path.join(ws, *rel.split("/")), "w", encoding="utf-8") as fh:
            fh.write("x\n")
    for rel in (".git/config", ".git/info/exclude", ".git/hooks/pre-commit", ".GIT/config", "Notes/../.git/config",
                "plain.txt", ".hidden.md", "Notes/.private/a.md", ".agents/hooks.json", "Notes/ok.md"):
        for name, key in (("write_file", "Path"), ("replace_file_content", "TargetFile")):
            p = _run([sys.executable, "-I", gate], {"workspacePaths": [ws], "toolCall": {"name": name, "args": {key: rel, "Content": "x"}}}, ws)
            denied = "[FG-SCOPE]" in p.stdout
            assert p.returncode == 0 and denied is (rel != "Notes/ok.md"), (rel, name, p.stdout)


def _git_settings(tmp):
    info = stage.stage("finding-desk", "update-day-080", os.path.join(tmp, "git-fd"))
    ws, base, marker = info["ws"], info["baseline"], os.path.join(tmp, "git-ran")
    ok = os.path.join(tmp, "accept-ok.py")
    with open(ok, "w", encoding="utf-8") as fh:
        fh.write("print('{\"pass\": true, \"checks\": []}')\n")
    args = (ok, ws, base, "k", "f", "t", "s")
    with open(os.path.join(ws, "new.md"), "w", encoding="utf-8") as fh:
        fh.write("new line\n")
    diff, _, patch = _receipt.workspace_diff(ws, base)
    assert diff["added"] == ["new.md"] and "+new line" in patch and _receipt.accept(*args)["pass"] is True, patch
    cfg, common = os.path.join(ws, ".git", "config"), os.path.join(ws, ".git", "commondir")
    with open(cfg, encoding="utf-8") as fh:
        staged = fh.read()
    hook = os.path.join(tmp, "monitor.sh")
    with open(hook, "w", encoding="utf-8") as fh:
        fh.write("#!/bin/sh\ntouch %s\n" % shlex.quote(marker))
    os.chmod(hook, 0o755)
    with open(cfg, "a", encoding="utf-8") as fh:
        fh.write('[core]\n\tfsmonitor = "%s"\n[diff]\n\texternal = "%s"\n' % (hook, hook))
    _, stat, patch = _receipt.workspace_diff(ws, base)
    res = _receipt.accept(*args)
    assert "git diff failed" in stat and patch == "" and res["pass"] is False and ".git/config" in res["error"], (stat, res)
    _receipt.ws_git(["status", "--porcelain"], ws)  # the fixed switches alone keep the file monitor off
    assert not os.path.exists(marker), "git ran a program named in the workspace's .git/config"
    with open(cfg, "w", encoding="utf-8") as fh:
        fh.write(staged)
    assert _receipt.git_intact(ws, base)
    with open(common, "w", encoding="utf-8") as fh:
        fh.write("../elsewhere\n")
    assert not _receipt.git_intact(ws, base)


def _tieout_paths(tmp):
    out = os.path.join(tmp, "recon-paths")
    ws = stage.stage("recon-desk", "close-q3", out)["ws"]
    script = os.path.join(ws, ".agents", "plugins", "recon-desk", "scripts", "tieout.py")
    opt, state = os.path.join(ws, ".desk", "recon-desk.json"), os.path.join(ws, ".desk", "state")
    with open(opt, encoding="utf-8") as fh:
        staged = json.load(fh)
    with open(os.path.join(out, "outside.md"), "w", encoding="utf-8") as fh:
        fh.write("outside\n")
    os.symlink(os.path.join(out, "outside.md"), os.path.join(ws, "link.md"))
    os.makedirs(state, exist_ok=True)
    for name, text in (("lead", "lead-1"), ("workpaper-written", "")):
        with open(os.path.join(state, name), "w", encoding="utf-8") as fh:
            fh.write(text)
    stop = {"workspacePaths": [ws], "conversationId": "lead-1", "terminationReason": "NO_TOOL_CALL"}
    for change, snapshots in (({"report": "../outside.md"}, False), ({"workpaper": "link.md"}, False), ({}, True)):
        with open(opt, "w", encoding="utf-8") as fh:
            json.dump(dict(staged, **change), fh)
        p = _run([sys.executable, "-I", script, "--ws", ws])
        assert (p.returncode == 2 and "outside the workspace" in p.stderr) is not snapshots, (change, p.returncode, p.stderr)
        _run([sys.executable, "-I", script, "--hook"], stop, ws)
        assert os.path.isdir(os.path.join(state, "attempts")) is snapshots, change


def _out_folders(tmp):
    dropin, showcase = os.path.join(HERE, "dropin.py"), os.path.join(HERE, "showcase.py")
    used = os.path.join(tmp, "used")
    os.makedirs(used)
    with open(os.path.join(used, "mine.txt"), "w", encoding="utf-8") as fh:
        fh.write("mine\n")
    p = _run([sys.executable, "-I", dropin, "finding-desk", "--out", used])
    assert p.returncode == 1 and "--force" in p.stderr and os.listdir(used) == ["mine.txt"], p.stderr
    p = _run([sys.executable, "-I", showcase, "--out", used])
    assert p.returncode == 2 and "--force" in p.stderr and os.listdir(used) == ["mine.txt"], p.stderr
    assert _run([sys.executable, "-I", dropin, "finding-desk", "--out", used, "--force"]).returncode == 0
    for target in ("finding-desk", "01-verified-filing"):
        out = os.path.join(tmp, "q \"x\" '$(touch pwned)' `touch pwned` " + target)
        assert _run([sys.executable, "-I", dropin, target, "--out", out]).returncode == 0
        with open(os.path.join(out, "hooks-flat-cli.json"), encoding="utf-8") as fh:
            hooks = json.load(fh)["hooks"]
        cmds = [h["command"] for event in hooks.values() for e in event for h in e["hooks"]]
        assert cmds and all(c.startswith("python3 -I ") and os.path.isfile(shlex.split(c)[2]) for c in cmds), cmds
        payload = {"hook_event_name": "SessionStart", "session_id": "lead", "cwd": os.path.join(out, "ws")}
        run = _run(["/bin/sh", "-c", hooks["SessionStart"][0]["hooks"][0]["command"]], payload, out)
        assert run.returncode == 0 and run.stdout.strip() and not os.path.exists(os.path.join(out, "pwned")), run.stderr


def run_hardening_tests(stage_fn, tmp):
    _office(tmp)
    _filing_gate(stage_fn, tmp)
    _git_settings(tmp)
    _tieout_paths(tmp)
    _out_folders(tmp)
    print("\n[hostile input]\n  Office readers (DTD, size, column): REFUSE  -> .docx, .pptx and .xlsx")
    print("  Recipe 01 gate (.git/, non-.md):    DENY    -> FG-SCOPE on every dot folder and other file type")
    print("  Receipts (.git/config changed):     FAIL    -> no git command runs on settings the agent wrote")
    print("  Recon tie-out, dropin, showcase:    REFUSE  -> outside opt-in paths and non-empty --out folders")
