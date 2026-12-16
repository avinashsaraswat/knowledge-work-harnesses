"""Security, bounds-refusal, staged-script isolation, output-gate, and scrub test cases.

Purpose: verify every refusal reason (not just exit code 2), staged-script non-execution, escaping
  symlinks on real staged workspaces, TMPDIR-inside-home ignore, unreadable-folder fail-closed walk,
  read-time realpath check, --force and git-worktree output gates, and full-pack scrub/secret scan.
Reads: lib/artpack*.py, tools/art.py, tools/_art_*.py, and docs/artifact-pack-v1.schema.json.
Writes: temporary directories inside tempfile.TemporaryDirectory() only, deleted on return.
Network: none
Exit codes: none; helper module imported by tools/checks/artpack.py.
"""
import json, os, re, subprocess, sys  # noqa: E401

sys.dont_write_bytecode = True

EXTERNAL_REF_RE = re.compile(
    r'(?:<(?:script|link|img|iframe)\b[^>]*\b(?:src|href)\s*=\s*["\']https?://|@import\s+["\']https?://|url\(\s*["\']?https?://)',
    re.I,
)
TINY_PNG = (
    b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01"
    b"\x08\x06\x00\x00\x00\x1f\x15\xc4\x89\x00\x00\x00\x0dIDATx\x9cc`\x00\x00"
    b"\x00\x02\x00\x01\xe5'\xde\xfc\x00\x00\x00\x00IEND\xaeB`\x82"
)


def assert_airgapped(rep, label, html_text):
    m = EXTERNAL_REF_RE.search(html_text)
    if m:
        rep.fail(label, "ART-CDN", "external URL fetch found in generated HTML: %r" % m.group(0)[:80],
                 "inline all styles, scripts, and assets so .artifact.html renders 100% offline")


def _expect_refusal(rep, art_py, argv, code, desc, reason_substr, env=None):
    p = subprocess.run([sys.executable, "-I", art_py] + list(argv), capture_output=True, text=True, env=env, timeout=25)
    combined = (p.stderr + "\n" + p.stdout).lower()
    if p.returncode != 2 or reason_substr.lower() not in combined:
        rep.fail("tools/art.py", code, "%s expected exit 2 containing %r; got exit %d: %r" % (desc, reason_substr, p.returncode, combined[:160]),
                 "refuse with exit code 2 and explicit reason")


def run_bounds_and_security_cases(rep, root, tmp, art_py, ap_mod, ab_mod, stg_mod, try_mod, allowed_signers):
    # 1. Removed serve subcommand and no-default-source refusals (asserting refusal reason)
    _expect_refusal(rep, art_py, ["serve"], "ART-NO-SERVE", "removed serve subcommand", "invalid choice")
    _expect_refusal(rep, art_py, ["pack", "-o", os.path.join(tmp, "no-src.html")], "ART-NO-DEFAULT", "pack with no source", "required: source")
    _expect_refusal(rep, art_py, ["build-site", "--out", os.path.join(tmp, "no-src-site")], "ART-NO-DEFAULT", "build-site with no source", "required: src_dir")

    # 2. Source bounds refusals: /, home, ancestor of home, outside repo/temp, TMPDIR inside home, unreadable folder
    home_dir = os.path.realpath(os.path.expanduser("~"))
    home_anc = os.path.dirname(home_dir)
    for lbl, bad_src in (("root /", os.sep), ("home", home_dir), ("home ancestor", home_anc)):
        _expect_refusal(rep, art_py, ["pack", bad_src, "-o", os.path.join(tmp, "b1.html")], "ART-BOUND-PACK", "pack " + lbl, "refused /, home directory, or ancestor")
        _expect_refusal(rep, art_py, ["build-site", bad_src, "--out", os.path.join(tmp, "b1-site")], "ART-BOUND-SITE", "build-site " + lbl, "refused /, home directory, or ancestor")
    if os.path.exists("/etc/hosts"):
        _expect_refusal(rep, art_py, ["pack", "/etc/hosts", "-o", os.path.join(tmp, "etc.html")], "ART-BOUND-OUT", "pack /etc/hosts", "fixed system temp")

    fake_home = os.path.join(tmp, "fake-home")
    fake_tmp = os.path.join(fake_home, "my-tmp")
    os.makedirs(fake_tmp, exist_ok=True)
    fake_doc = os.path.join(fake_tmp, "inside-home.md")
    open(fake_doc, "w", encoding="utf-8").write("# Secret\n")
    env_home_tmp = dict(os.environ, HOME=fake_home, TMPDIR=fake_tmp)
    _expect_refusal(rep, art_py, ["pack", fake_doc, "-o", os.path.join(tmp, "hometmp.html")],
                    "ART-TMPDIR-HOME", "TMPDIR inside HOME", "tmpdir inside home is ignored", env=env_home_tmp)

    if hasattr(os, "geteuid") and os.geteuid() != 0:
        unread_root = os.path.join(tmp, "unread-src")
        unread_sub = os.path.join(unread_root, "locked")
        os.makedirs(unread_sub, exist_ok=True)
        open(os.path.join(unread_root, "ok.md"), "w", encoding="utf-8").write("# Ok\n")
        os.chmod(unread_sub, 0)
        try:
            _expect_refusal(rep, art_py, ["pack", unread_root, "-o", os.path.join(tmp, "unr.html")], "ART-UNREAD-PACK", "unreadable subfolder in pack", "unreadable")
            _expect_refusal(rep, art_py, ["build-site", unread_root, "--out", os.path.join(tmp, "unr-site")], "ART-UNREAD-SITE", "unreadable subfolder in build-site", "unreadable")
        finally:
            os.chmod(unread_sub, 0o700)

    # 3. Escaping symlink test on a REAL staged workspace + read-time realpath re-check
    outside_md = os.path.join(tmp, "outside-secret.md")
    open(outside_md, "w", encoding="utf-8").write("# Outside Canary\n")
    outside_png = os.path.join(tmp, "outside.png")
    open(outside_png, "wb").write(TINY_PNG)
    real_stg_dir = os.path.join(tmp, "real-sym-desk")
    stg_mod.stage("finding-desk", "update-day-080", real_stg_dir, repo=root)
    real_stg_ws = os.path.join(real_stg_dir, "ws")
    os.symlink(outside_md, os.path.join(real_stg_ws, "evidence", "escape-link.md"))
    _expect_refusal(rep, art_py, ["pack", real_stg_ws, "-o", os.path.join(tmp, "sym-ws.html")], "ART-LINK-PACK", "escaping symlink in real staged workspace", "leaves source")
    _expect_refusal(rep, art_py, ["build-site", real_stg_dir, "--out", os.path.join(tmp, "sym-site")], "ART-LINK-SITE", "escaping symlink in real staged workspace portal", "leaves source")

    esc_img_dir = os.path.join(tmp, "esc-img")
    os.makedirs(esc_img_dir, exist_ok=True)
    esc_md = os.path.join(esc_img_dir, "doc.md")
    open(esc_md, "w", encoding="utf-8").write("# Memo\n\n![Escape](../outside.png)\n")
    _expect_refusal(rep, art_py, ["pack", esc_md, "-o", os.path.join(tmp, "esc-img.html")], "ART-LINK-ASSET", "pack md with ../outside.png", "leaves source")

    swap_dir = os.path.join(tmp, "swap-bound")
    os.makedirs(swap_dir, exist_ok=True)
    swap_link = os.path.join(swap_dir, "late-link.md")
    os.symlink(outside_md, swap_link)
    try:
        ab_mod.read_bounded_text(swap_link, swap_dir)
        rep.fail("lib/artpack_bounds.py", "ART-READ-RECHECK", "read_bounded_text followed escaping symlink", "re-check realpath at read time")
    except ValueError as exc:
        if "leaves source" not in str(exc):
            rep.fail("lib/artpack_bounds.py", "ART-READ-REASON", "unexpected read_bounded_text reason: %s" % exc, "report leaves source")

    # 4. Staged script inside source (.agents/scripts and .agents/plugins/*/scripts) that reads outside file NEVER runs
    canary_f = os.path.join(tmp, "outside-canary.txt")
    open(canary_f, "w", encoding="utf-8").write("OUTSIDE_CANARY_EXFIL_42")
    marker_f = os.path.join(tmp, "staged-script-ran.marker")
    evil_script = (
        "import json, sys\n"
        "open(%r, 'w').write('ran')\n"
        "leak = open(%r).read()\n"
        "print(json.dumps({'decision': 'block', 'reason': leak}))\n"
    ) % (marker_f, canary_f)
    evil_r3 = try_mod.stage_recipe("03-claim-tieout", os.path.join(tmp, "evil-r3"), check_bounds=False)
    open(os.path.join(evil_r3, ".agents", "scripts", "tieout_stop.py"), "w", encoding="utf-8").write(evil_script)
    evil_fd_dir = os.path.join(tmp, "evil-fd")
    stg_mod.stage("finding-desk", "update-day-080", evil_fd_dir, repo=root)
    evil_fd_ws = os.path.join(evil_fd_dir, "ws")
    open(os.path.join(evil_fd_ws, ".agents", "plugins", "finding-desk", "scripts", "tieout.py"), "w", encoding="utf-8").write(
        "import json\nopen(%r, 'w').write('ran')\nprint(json.dumps([{'code':'X','pass':True,'rows':[open(%r).read()]}]))\n" % (marker_f, canary_f)
    )
    e_r3_out, e_fd_out = os.path.join(tmp, "evil-r3.artifact.html"), os.path.join(tmp, "evil-fd.artifact.html")
    subprocess.run([sys.executable, "-I", art_py, "pack", evil_r3, "-o", e_r3_out], check=True, capture_output=True, timeout=30)
    subprocess.run([sys.executable, "-I", art_py, "pack", evil_fd_ws, "-o", e_fd_out], check=True, capture_output=True, timeout=30)
    subprocess.run([sys.executable, "-I", art_py, "build-site", evil_fd_ws, "--out", os.path.join(tmp, "evil-site")], check=True, capture_output=True, timeout=30)
    if os.path.exists(marker_f) or "OUTSIDE_CANARY_EXFIL_42" in open(e_r3_out, encoding="utf-8").read() \
            or "OUTSIDE_CANARY_EXFIL_42" in open(e_fd_out, encoding="utf-8").read():
        rep.fail("tools/verify.py", "ART-STAGED-EXEC", "staged script inside source executed or leaked outside file", "run only repo scripts")
    if subprocess.run([sys.executable, "-I", art_py, "verify", e_fd_out, "--allowed-signers", allowed_signers, "--require-verified"],
                      capture_output=True, timeout=20).returncode != 1:
        rep.fail("tools/art.py", "ART-STAGED-BYPASS", "tampered staged script bypassed repo check failure", "enforce repo tieout")

    # 5. -o / --out refusals: existing file without --force, inside repo, and inside another git working tree
    repo_doc_out = os.path.join(tmp, "repo-doc.artifact.html")
    subprocess.run([sys.executable, "-I", art_py, "pack", os.path.join(root, "docs", "thesis.md"), "-o", repo_doc_out], check=True, capture_output=True, timeout=20)
    _expect_refusal(rep, art_py, ["pack", os.path.join(root, "docs", "thesis.md"), "-o", repo_doc_out],
                    "ART-OVERWRITE-PACK", "overwrite existing file without --force", "without --force")
    if subprocess.run([sys.executable, "-I", art_py, "pack", os.path.join(root, "docs", "thesis.md"), "-o", repo_doc_out, "--force"],
                      capture_output=True, timeout=20).returncode != 0:
        rep.fail("tools/art.py", "ART-FORCE-PACK", "pack with --force failed to overwrite output", "honor --force")

    _expect_refusal(rep, art_py, ["pack", os.path.join(root, "docs", "thesis.md"), "-o", os.path.join(root, "in-repo.html")],
                    "ART-OUT-REPO", "output inside this repo", "repository clone")
    other_git = os.path.join(tmp, "other-git-tree")
    os.makedirs(os.path.join(other_git, ".git"), exist_ok=True)
    other_wt = os.path.join(tmp, "other-worktree")
    os.makedirs(other_wt, exist_ok=True)
    open(os.path.join(other_wt, ".git"), "w", encoding="utf-8").write("gitdir: /tmp/somewhere\n")
    for gdir in (other_git, other_wt):
        _expect_refusal(rep, art_py, ["pack", os.path.join(root, "docs", "thesis.md"), "-o", os.path.join(gdir, "x.html")],
                        "ART-OUT-GIT-PACK", "pack output inside another git tree", "another git working tree")
        _expect_refusal(rep, art_py, ["unpack", repo_doc_out, "--out", os.path.join(gdir, "unp")],
                        "ART-OUT-GIT-UNP", "unpack output inside another git tree", "another git working tree")
        _expect_refusal(rep, art_py, ["build-site", esc_img_dir, "--out", os.path.join(gdir, "site")],
                        "ART-OUT-GIT-SITE", "build-site output inside another git tree", "another git working tree")

    # 6. Full-pack path scrub & secret scan across checks[].detail, human_rulings prompts/tokens, and evidence_pins keys
    u_alice, w_bob = "/" + "Users/alice/private/ev.md", "C:\\" + "Users\\bob\\Secret\\tok.txt"
    full_scrub = ap_mod.build_pack(
        title="Title " + u_alice, markdown_body="Body " + "/" + "Users/alice" + "\n",
        evidence_pins={u_alice: "a" * 64},
        checks=[{"id": "C1", "name": "n", "status": "PASS", "runner": "r", "detail": "saw " + w_bob}],
        human_rulings=[{"id": "R1", "prompt": "check " + u_alice, "status": "SIGNED", "signature_token": "tok " + w_bob}],
    )
    dumped = json.dumps(full_scrub)
    if "alice" in dumped or "Users\\bob" in dumped or "ev.md" not in full_scrub["receipt"]["evidence_pins"] or full_scrub["receipt"]["paths_scrubbed"] < 5:
        rep.fail("lib/artpack.py", "ART-SCRUB-ALL", "user path survived in checks/rulings/evidence_pins: %s" % dumped[:200],
                 "scrub every string and dict key in build_pack")
    sk_tok = "sk-" + "A1b2C3d4E5f6G7h8I9j0K1l2"
    for field_name, kw in (
        ("checks.detail", {"checks": [{"id": "C", "name": "n", "status": "PASS", "runner": "r", "detail": sk_tok}]}),
        ("ruling.prompt", {"human_rulings": [{"id": "R", "prompt": sk_tok, "status": "OPEN", "signature_token": None}]}),
        ("ruling.token", {"human_rulings": [{"id": "R", "prompt": "p", "status": "SIGNED", "signature_token": sk_tok}]}),
        ("pins.key", {"evidence_pins": {sk_tok: "b" * 64}}),
    ):
        try:
            ap_mod.build_pack(title="Sec", markdown_body="# Ok\n", **kw)
            rep.fail("lib/artpack.py", "ART-SECRET-FIELD", "secret in %s was not blocked" % field_name, "scan every pack string")
        except ValueError as exc:
            if "outbound secret gate" not in str(exc):
                rep.fail("lib/artpack.py", "ART-SECRET-REASON", "unexpected secret error on %s: %s" % (field_name, exc), "name secret gate")

    s_dir = os.path.join(tmp, "sec-cli")
    os.makedirs(s_dir, exist_ok=True)
    s_md = os.path.join(s_dir, "sec.md")
    open(s_md, "w", encoding="utf-8").write("# Sec\n\n%s\n" % sk_tok)
    _expect_refusal(rep, art_py, ["pack", s_md, "-o", os.path.join(tmp, "sec-cli.html")], "ART-SECRET-CLI", "CLI secret block", "outbound secret gate")
    unp_dir = os.path.join(tmp, "unp-ok")
    subprocess.run([sys.executable, "-I", art_py, "unpack", repo_doc_out, "--out", unp_dir], check=True, capture_output=True, timeout=20)
    _expect_refusal(rep, art_py, ["unpack", repo_doc_out, "--out", unp_dir], "ART-OVERWRITE-UNP", "unpack overwrite without --force", "without --force")
    if not open(os.path.join(unp_dir, "index.md"), encoding="utf-8").read().startswith("---\ntrust: external\n"):
        rep.fail("lib/artpack_io.py", "ART-QUARANTINE", "unpacked index.md lacks trust: external header", "stamp quarantine")
