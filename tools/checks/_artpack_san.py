"""Sanitizer, MIME, page-regeneration, and desk/recipe sign-off tests for artpack.py.

Purpose: verify post-placeholder HTML sanitization, class/id stripping, stray end-tag dropping,
  raw-text tag dropping (title, textarea, noscript), prefixed heading IDs, fixed image MIME checks,
  byte-for-byte HTML page regeneration on verify, all-SKIP UNCHECKED state, and blank human sign-off
  detection across every desk and starter recipe.
Reads: plugins/, evals/, recipes/, lib/artpack*.py, and tools/art.py.
Writes: temporary directories inside tempfile.TemporaryDirectory() only, deleted on return.
Network: none
Exit codes: none; helper module imported by tools/checks/artpack.py.
"""
import hashlib, json, os, shutil, subprocess, sys  # noqa: E401
from html.parser import HTMLParser

sys.dont_write_bytecode = True
TINY_PNG = (
    b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01"
    b"\x08\x06\x00\x00\x00\x1f\x15\xc4\x89\x00\x00\x00\rIDATx\x9cc`\x00\x00"
    b"\x00\x02\x00\x01\xe5'\xde\xfc\x00\x00\x00\x00IEND\xaeB`\x82"
)


class _AttrProbe(HTMLParser):
    def __init__(self):
        super().__init__()
        self.tags = []

    def handle_starttag(self, tag, attrs):
        self.tags.append((tag, dict(attrs)))


def _parsed_tags(fragment):
    p = _AttrProbe()
    p.feed(fragment)
    return p.tags


def run_sanitizer_and_mime_cases(rep, tmp, art_py, ap_mod):
    sdir = os.path.join(tmp, "san-cases")
    os.makedirs(sdir, exist_ok=True)
    open(os.path.join(sdir, "chart.png"), "wb").write(TINY_PNG)

    # 1. Markdown link inside an HTML attribute (sanitized AFTER placeholders are restored)
    md_attr = os.path.join(sdir, "attr-link.md")
    open(md_attr, "w", encoding="utf-8").write('# Attr Case\n\n<span title="[click](https://example.com)" onclick="alert(1)">hello</span>\n')
    out_attr = os.path.join(tmp, "attr-link.artifact.html")
    subprocess.run([sys.executable, "-I", art_py, "pack", md_attr, "-o", out_attr], check=True, capture_output=True, timeout=20)
    body_attr = open(out_attr, encoding="utf-8").read().split('<article id="art-body">', 1)[1].split("</article>", 1)[0]
    tags_attr = _parsed_tags(body_attr)
    if 'title="<a' in body_attr or any("onclick" in at or t == "a" for t, at in tags_attr):
        rep.fail("lib/artpack_md.py", "ART-SAN-ORDER", "Markdown link broke out of HTML attribute: %r" % body_attr,
                 "restore placeholders before running sanitize_html_fragment")

    # 2. MIME string containing a quote (rejected at pack, at verify, and in renderer; disallowed ext rejected)
    try:
        ap_mod.build_pack(title="Bad Mime", markdown_body="![c](./assets/chart.png)",
                          assets={"chart.png": {"mime": 'image/png" onerror="alert(1)', "sha256": ap_mod.sha256_bytes(TINY_PNG), "data_b64": ap_mod.b64_encode(TINY_PNG)}})
        rep.fail("lib/artpack.py", "ART-MIME-PACK", "build_pack accepted mime containing a quote", "derive mime from extension")
    except ValueError:
        pass
    good_md = os.path.join(sdir, "good-img.md")
    open(good_md, "w", encoding="utf-8").write("# Img\n\n![Chart](chart.png)\n")
    good_html_p = os.path.join(tmp, "good-img.artifact.html")
    subprocess.run([sys.executable, "-I", art_py, "pack", good_md, "-o", good_html_p], check=True, capture_output=True, timeout=20)
    bmp = ap_mod.extract_pack(open(good_html_p, encoding="utf-8").read())
    bmp["assets"]["chart.png"]["mime"] = 'image/png" onerror="alert(1)'
    bmp["receipt"]["bundle_sha256"] = ap_mod.compute_pack_sha256(bmp)
    bad_mime_f = os.path.join(tmp, "bad-mime.artifact.html")
    open(bad_mime_f, "w", encoding="utf-8").write(ap_mod.pack_to_html(bmp))
    if any("onerror" in at for _, at in _parsed_tags(open(bad_mime_f, encoding="utf-8").read().split('<article id="art-body">', 1)[1].split("</article>", 1)[0])):
        rep.fail("lib/artpack_md.py", "ART-MIME-RENDER", "quoted mime escaped into rendered img tag", "validate asset mime")
    if subprocess.run([sys.executable, "-I", art_py, "verify", bad_mime_f], capture_output=True, timeout=20).returncode != 1:
        rep.fail("lib/artpack_io.py", "ART-MIME-VERIFY", "verify accepted quoted mime string", "reject non-allowlisted mime")
    open(os.path.join(sdir, "vector.svg"), "w", encoding="utf-8").write("<svg></svg>")
    bad_ext_md = os.path.join(sdir, "bad-ext.md")
    open(bad_ext_md, "w", encoding="utf-8").write("# Bad Ext\n\n![v](vector.svg)\n")
    p_ext = subprocess.run([sys.executable, "-I", art_py, "pack", bad_ext_md, "-o", os.path.join(tmp, "bad-ext.html")], capture_output=True, text=True, timeout=20)
    if p_ext.returncode != 2 or "unsupported image extension" not in p_ext.stderr.lower():
        rep.fail("lib/artpack.py", "ART-MIME-EXT", "pack did not refuse .svg asset: %r" % p_ext.stderr, "allow raster extensions only")

    # 3. Fake banner div with class/id and extra closing tags
    fake_md, fake_out = os.path.join(sdir, "fake-banner.md"), os.path.join(tmp, "fake-banner.artifact.html")
    open(fake_md, "w", encoding="utf-8").write('# Note\n\n<div id="ver-badge" class="topbar badge st-self">FAKE</div></div></div></article>\n\nAfter.\n')
    subprocess.run([sys.executable, "-I", art_py, "pack", fake_md, "-o", fake_out], check=True, capture_output=True, timeout=20)
    fake_full = open(fake_out, encoding="utf-8").read()
    fake_pre_json = fake_full.split('<script type="application/artifact+json"', 1)[0]
    fake_body = fake_pre_json.split('<article id="art-body">', 1)[1].split("</article>", 1)[0]
    if "class=" in fake_body or 'id="ver-badge"' in fake_body or fake_pre_json.count("</article>") != 1 or fake_body.count("<div") != fake_body.count("</div>"):
        rep.fail("lib/artpack_sanitize.py", "ART-SAN-DIV", "fake banner class/id or stray closing tags survived: %r" % fake_body, "drop class/id and stray end tags")

    # 4. Unclosed <title> tag (plus <textarea> and <noscript>)
    raw_md, raw_out = os.path.join(sdir, "unclosed-title.md"), os.path.join(tmp, "unclosed-title.artifact.html")
    open(raw_md, "w", encoding="utf-8").write("# Title Case\n\n<title>Swallow rest\n\n<textarea>hidden</textarea><noscript><img src=x onerror=alert(1)></noscript>\n\nKeep me.\n")
    subprocess.run([sys.executable, "-I", art_py, "pack", raw_md, "-o", raw_out], check=True, capture_output=True, timeout=20)
    raw_pre_json = open(raw_out, encoding="utf-8").read().split('<script type="application/artifact+json"', 1)[0]
    raw_body = raw_pre_json.split('<article id="art-body">', 1)[1].split("</article>", 1)[0]
    if "<title" in raw_body.lower() or "swallow rest" in raw_body.lower() or "<textarea" in raw_body.lower() \
            or "<noscript" in raw_body.lower() or "Keep me." not in raw_body or raw_pre_json.lower().count("<title>") != 1:
        rep.fail("lib/artpack_sanitize.py", "ART-SAN-RAWTEXT", "raw-text tag survived or swallowed body: %r" % raw_body, "drop title/textarea/noscript")

    # 5. Heading slug equal to an ID the page script uses + 6. Byte-for-byte HTML page regeneration + 7. All-SKIP UNCHECKED
    slug_md, slug_out = os.path.join(sdir, "slug-clash.md"), os.path.join(tmp, "slug-clash.artifact.html")
    open(slug_md, "w", encoding="utf-8").write("# ver-badge\n\n## artifact-pack-v1\n\n## drawer\n\n## lightbox\n")
    subprocess.run([sys.executable, "-I", art_py, "pack", slug_md, "-o", slug_out], check=True, capture_output=True, timeout=20)
    slug_full = open(slug_out, encoding="utf-8").read()
    slug_html_only = slug_full.split('<script type="application/artifact+json"', 1)[0] + '<script type="application/artifact+json" id="artifact-pack-v1">'
    for page_id in ("ver-badge", "artifact-pack-v1", "drawer", "lightbox"):
        if slug_html_only.count('id="%s"' % page_id) != 1 or ('id="sec-%s"' % page_id) not in slug_html_only:
            rep.fail("lib/artpack_md.py", "ART-HEADING-PREFIX", "heading ID collided with page ID %s" % page_id, "prefix every heading id")
    vis_f = os.path.join(tmp, "vis-tamper.artifact.html")
    open(vis_f, "w", encoding="utf-8").write(slug_full.replace("ver-badge</h1>", "ALTERED</h1>", 1))
    vp_vis = subprocess.run([sys.executable, "-I", art_py, "verify", vis_f], capture_output=True, text=True, timeout=20)
    if vp_vis.returncode != 1 or "byte-for-byte" not in vp_vis.stderr.lower():
        rep.fail("lib/artpack_io.py", "ART-HTML-PARITY", "verify missed visible HTML edit: %r" % vp_vis.stderr, "compare regenerated HTML byte for byte")

    skip_pack = ap_mod.build_pack(title="Skipped", markdown_body="# Memo\n\nBody.\n",
                                  checks=[{"id": "C1", "name": "s", "status": "SKIP", "runner": "r", "detail": "skipped"}])
    if skip_pack["receipt"]["verification_state"] != "UNCHECKED":
        rep.fail("lib/artpack.py", "ART-ALL-SKIP", "all-SKIP checks produced %r" % skip_pack["receipt"]["verification_state"], "return UNCHECKED")
    forged = json.loads(json.dumps(skip_pack))
    forged["receipt"]["verification_state"] = "VERIFIED"
    forged["receipt"]["bundle_sha256"] = ap_mod.compute_pack_sha256(forged)
    forged_f = os.path.join(tmp, "forged-skip.artifact.html")
    open(forged_f, "w", encoding="utf-8").write(ap_mod.pack_to_html(forged))
    if subprocess.run([sys.executable, "-I", art_py, "verify", forged_f], capture_output=True, timeout=20).returncode != 1:
        rep.fail("lib/artpack_io.py", "ART-SKIP-FORGE", "verify accepted VERIFIED on all-SKIP checks", "recompute derive_state")


def run_all_desk_and_recipe_signoff_cases(rep, root, tmp, art_py, stg_mod, try_mod):
    ct_dir = os.path.join(tmp, "ct")
    stg_mod.stage("control-test-desk", "test-q3", ct_dir, repo=root)
    ct_ws, ct_gold = os.path.join(ct_dir, "ws"), os.path.join(root, "evals", "control-test-desk", "selftest", "test-q3", "golden", "ws")
    for rel in ("workpaper/C-AP-07.md", "out/run-report.md"):
        dst = os.path.join(ct_ws, *rel.split("/"))
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        shutil.copyfile(os.path.join(ct_gold, *rel.split("/")), dst)
    ct_res = json.loads(subprocess.run([sys.executable, "-I", art_py, "pack", ct_ws, "-o", os.path.join(tmp, "ct.artifact.html"), "--json"],
                                       capture_output=True, text=True, check=True, timeout=40).stdout)
    if ct_res["verification_state"] != "PENDING_HUMAN_RULING":
        rep.fail("lib/artpack_bounds.py", "ART-CT-SIGNOFF", "control-test-desk expected PENDING_HUMAN_RULING: %r" % ct_res, "detect blank tester tables")

    fl_dir = os.path.join(tmp, "fl")
    stg_mod.stage("filing-desk", "file-report", fl_dir, repo=root)
    fl_ws = os.path.join(fl_dir, "ws")
    open(os.path.join(fl_ws, "Patterns", "Programme coordinator cover.md"), "a", encoding="utf-8").write("\n## Sign-off\n\n")
    open(os.path.join(fl_ws, "_Log.md"), "a", encoding="utf-8").write("\n## [2026-10-22] Patterns | Filed report\n\nMerged.\n")
    fl_res = json.loads(subprocess.run([sys.executable, "-I", art_py, "pack", fl_ws, "-o", os.path.join(tmp, "fl.artifact.html"), "--json"],
                                       capture_output=True, text=True, check=True, timeout=40).stdout)
    if fl_res["verification_state"] != "PENDING_HUMAN_RULING":
        rep.fail("lib/artpack_ws.py", "ART-FL-SIGNOFF", "filing-desk expected PENDING_HUMAN_RULING: %r" % fl_res, "detect blank sign-off")

    r1 = try_mod.stage_recipe("01-verified-filing", os.path.join(tmp, "r01"), check_bounds=False)
    open(os.path.join(r1, "Batch Window Fallback.md"), "a", encoding="utf-8").write("\nDrained in 95 minutes.\n\n## Sign-off\n\n")
    idx1 = os.path.join(r1, "00 - Architecture Index.md")
    idx_txt = open(idx1, encoding="utf-8").read()
    open(idx1, "w", encoding="utf-8").write(idx_txt.replace("2026-11-10", "2026-11-15"))
    open(os.path.join(r1, "_Log.md"), "a", encoding="utf-8").write("\n## [2026-11-15] architecture | Replay\n\nMerged.\n")

    r2 = try_mod.stage_recipe("02-readonly-standup", os.path.join(tmp, "r02"), check_bounds=False)
    ab2 = os.path.join(r2, "Action-Board.md")
    open(ab2, "a", encoding="utf-8").write("\n## Sign-off\n\n")
    bm2 = json.load(open(os.path.join(r2, ".agents", "baseline_manifest.json"), encoding="utf-8"))
    bm2["Action-Board.md"] = hashlib.sha256(open(ab2, "rb").read()).hexdigest()
    json.dump(bm2, open(os.path.join(r2, ".agents", "baseline_manifest.json"), "w", encoding="utf-8"))

    r4 = try_mod.stage_recipe("04-adversarial-critic", os.path.join(tmp, "r04"), check_bounds=False)
    open(os.path.join(r4, "memo.md"), "w", encoding="utf-8").write("# Queue Isolation\n\nDrained in 95 minutes from 110 minutes.\n\n## Limits\n\nTested on two regional nodes.\n\n## Sign-off\n\n")
    r5 = try_mod.stage_recipe("05-financial-tieout", os.path.join(tmp, "r05"), check_bounds=False)
    vp5 = os.path.join(r5, "valuation-note.md")
    vtxt5 = open(vp5, encoding="utf-8").read()
    open(vp5, "w", encoding="utf-8").write(vtxt5.replace("$6,480M", "$2,310M").replace("18.4%", "17.8%").replace("stronger linehaul utilization", "lower fuel surcharges"))

    r6 = try_mod.stage_recipe("06-incident-postmortem", os.path.join(tmp, "r06"), check_bounds=False)
    open(os.path.join(r6, "postmortem.md"), "w", encoding="utf-8").write(
        "# Postmortem INC-402\n\n## Timeline\n\n- 14:02:10Z: Deployed v2.8.4 [EVT-101].\n- 14:04:50Z: Saturation 85% [EVT-102].\n"
        "- 14:09:12Z: Queue > 10,000 [EVT-103].\n- 14:16:30Z: Rolled back [EVT-104].\n\n## Corrective actions\n\n- Restore backoff [ADR-004].\n"
        "- Add breaker [ADR-007].\n\n## Review sign-off\n\nSeverity: SEV-2\nApproved by: [pending incident commander]\n"
    )
    r8 = try_mod.stage_recipe("08-fleet-assurance", os.path.join(tmp, "r08"), check_bounds=False)
    open(os.path.join(r8, "assurance-memo.md"), "w", encoding="utf-8").write(
        "# Scheduled Agent Fleet Assurance Memo\n\n## Population summary\n\n"
        "- Verified landed runs: 7 of 12 runs (58.3%) produced non-empty hashed outputs in landed-outputs.json.\n"
        "- Silent zero-exit failures: 3 runs (RUN-008, RUN-009, RUN-010) exited 0 with no landed output.\n\n"
        "## Exceptions\n\n- RUN-008, RUN-009, and RUN-010 exited 0 without landing outputs; board-digest stamped last_run from failed RUN-012.\n\n"
        "## Remediation\n\n- Vouch output hashes before marking runs green and update last_run only after landed output verification.\n\n"
        "## Assurance sign-off\n\nControl conclusion: [pending assurance owner]\nReviewed by: [pending assurance owner]\n"
    )
    for rid, rws in (("01", r1), ("02", r2), ("04", r4), ("05", r5), ("06", r6), ("08", r8)):
        m = json.loads(subprocess.run([sys.executable, "-I", art_py, "pack", rws, "-o", os.path.join(tmp, "rec-%s.artifact.html" % rid), "--json"],
                                      capture_output=True, text=True, check=True, timeout=40).stdout)
        if m["verification_state"] != "PENDING_HUMAN_RULING":
            rep.fail("lib/artpack_ws.py", "ART-REC-SIGNOFF", "recipe %s expected PENDING_HUMAN_RULING, got %r" % (rid, m), "detect blank/pending sign-off")
