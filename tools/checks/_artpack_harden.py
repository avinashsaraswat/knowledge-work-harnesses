"""Signature labels, safe unpacking, plain terminal output and link handling in the artifact pack tools.

Purpose: verify that an unsigned pack never reads as verified in the terminal, the page title or the
  unpacked files; that unpack never writes through a symlink; that control characters in a pack never
  reach the terminal; that web and network-share links render as plain text; and that a long run of
  unclosed links renders quickly.
Reads: lib/artpack*.py and tools/art.py, plus the packs tools/checks/artpack.py built.
Writes: temporary directories inside tempfile.TemporaryDirectory() only, deleted on return.
Network: none
Exit codes: none; helper module imported by tools/checks/artpack.py.
"""
import json
import os
import subprocess
import sys
import time

sys.dont_write_bytecode = True
UNSIGNED = "UNSIGNED: internally consistent only"
TINY_PNG = (b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01\x08\x06\x00\x00\x00\x1f\x15\xc4\x89"
            b"\x00\x00\x00\rIDATx\x9cc`\x00\x00\x00\x02\x00\x01\xe5'\xde\xfc\x00\x00\x00\x00IEND\xaeB`\x82")


def _art(art_py, *args):
    return subprocess.run([sys.executable, "-I", art_py] + list(args), capture_output=True, text=True, timeout=60)


def _read(*parts):
    with open(os.path.join(*parts), encoding="utf-8") as fh:
        return fh.read()


def _title(path):
    return _read(path).split("<title>", 1)[1].split("</title>", 1)[0]


def _labels(rep, tmp, art_py, AP, signed, failed, allowed):
    plain = os.path.join(tmp, "unsigned-pass.artifact.html")
    pack = AP.build_pack(title="Plain", markdown_body="# Memo\n\nBody.\n",
                         checks=[{"id": "C1", "name": "n", "status": "PASS", "runner": "r", "detail": "d"}])
    with open(plain, "w", encoding="utf-8") as fh:
        fh.write(AP.pack_to_html(pack))
    for path, want in ((plain, "VALID [%s]" % UNSIGNED), (failed, "VALID [FAILED_CHECKS; %s]" % UNSIGNED),
                       (signed, "VALID [%s; attached signature not checked]" % UNSIGNED)):
        out = _art(art_py, "verify", path).stdout
        if not out.startswith(want) or "VERIFIED (self-reported)" in out:
            rep.fail("lib/artpack_io.py", "ART-UNSIGNED", "verify without --allowed-signers printed %r, wanted %r" % (out.strip(), want),
                     "print the unsigned label whenever no allowed_signers file is given")
    for path, want in ((plain, "checks passed, self-reported, unsigned"), (failed, "failed checks, unsigned"),
                       (signed, "checks passed, self-reported, signature not checked here")):
        if "Verified Workpaper" in _title(path) or not _title(path).endswith(want):
            rep.fail("lib/artpack_html.py", "ART-TITLE", "page title is %r, wanted it to end %r" % (_title(path), want), "name the actual state in the title")
    for name, extra, want in (("no-signers", [], False), ("signers", ["--allowed-signers", allowed], True)):
        dest = os.path.join(tmp, "unpack-" + name)
        p = _art(art_py, "unpack", signed, "--out", dest, *extra)
        rec = json.loads(_read(dest, "receipt.json")) if p.returncode == 0 else {}
        line = "signature_verified: %s\n" % str(want).lower()
        if rec.get("signature_verified") is not want or line not in _read(dest, "index.md").split("\n---\n", 1)[0] + "\n":
            rep.fail("lib/artpack_io.py", "ART-UNPACK-SIG", "unpack (%s) did not record signature_verified %s: %s" % (name, want, p.stderr.strip()),
                     "write signature_verified into index.md and receipt.json")


def _symlinks(rep, tmp, art_py):
    src = os.path.join(tmp, "link-src")
    os.makedirs(src)
    with open(os.path.join(src, "c.png"), "wb") as fh:
        fh.write(TINY_PNG)
    with open(os.path.join(src, "m.md"), "w", encoding="utf-8") as fh:
        fh.write("# M\n\n![c](c.png)\n")
    pack = os.path.join(tmp, "link.artifact.html")
    _art(art_py, "pack", os.path.join(src, "m.md"), "-o", pack)
    for rel in ("index.md", "receipt.json", "assets", "assets/c.png"):
        dest, outside = os.path.join(tmp, "dest-" + rel.replace("/", "-")), os.path.join(tmp, "outside-" + rel.replace("/", "-"))
        os.makedirs(os.path.dirname(os.path.join(dest, rel)))
        if rel == "assets":
            os.makedirs(outside)
        else:
            with open(outside, "w", encoding="utf-8") as fh:
                fh.write("keep")
        os.symlink(outside, os.path.join(dest, rel))
        p = _art(art_py, "unpack", pack, "--out", dest, "--force")
        kept = not os.listdir(outside) if rel == "assets" else _read(outside) == "keep"
        if p.returncode == 0 or "symlink" not in p.stderr or not kept:
            rep.fail("lib/artpack_io.py", "ART-UNPACK-LINK", "unpack --force wrote through a symlink at %s: %r" % (rel, p.stderr), "refuse a symlink before any write")
    again = os.path.join(tmp, "dest-again")
    codes = [_art(art_py, "unpack", pack, "--out", again, *x).returncode for x in ((), ("--force",))]
    if codes != [0, 0]:
        rep.fail("lib/artpack_io.py", "ART-UNPACK-FORCE", "unpack then unpack --force exited %r" % codes, "replace plain files under --force")


def _terminal(rep, tmp, art_py, AP):
    paths = []
    for n, bad in enumerate(("\x1b[2J\x1b[31m", "\r\x9b‮")):
        pack = AP.build_pack(title="T", source_id="memo" + bad + "x", markdown_body="# T\n\n%d %s\n" % (n, bad),
                             checks=[{"id": "C1" + bad, "name": "n", "status": ("PASS", "FAIL")[n], "runner": "r", "detail": "d"}])
        paths.append(os.path.join(tmp, "ctl-%d.artifact.html" % n))
        with open(paths[-1], "w", encoding="utf-8", newline="") as fh:
            fh.write(AP.pack_to_html(pack))
    p = _art(art_py, "diff", *paths)
    text = p.stdout + p.stderr + "".join(_art(art_py, "verify", x).stdout for x in paths)
    bad = sorted({hex(ord(c)) for c in text if (ord(c) < 32 and c not in "\n\t") or 127 <= ord(c) < 160 or c in "‮ "})
    if bad or "C1" not in text:
        rep.fail("tools/_art_diff.py", "ART-CONTROL", "terminal output held %s or no check id (exit %d)" % (", ".join(bad) or "no control characters", p.returncode),
                 "pass every pack string through printable()")


def _links(rep, MD, AP):
    src = "[web](https://example.com/a) [share](\\\\host\\share) [slash](//host/a) [mail](mailto:a@example.com) [here](#x)"
    body = MD.render_markdown(src, {})[0]
    if "https://example.com/a" not in body or any('href="%s' % x in body.lower() for x in ("http", "//", "\\\\")) or "host" not in body:
        rep.fail("lib/artpack_sanitize.py", "ART-LINK-PLAIN", "a web or share link is not plain text: %r" % body, "show the address, never link it")
    if 'href="mailto:a@example.com"' not in body or 'href="#' not in body:
        rep.fail("lib/artpack_sanitize.py", "ART-LINK-KEEP", "a mailto or in-page link was lost: %r" % body, "keep mailto and # links")
    raw = MD.render_markdown('<a href="https://example.com">x</a> <a href="\\\\host\\s">y</a>', {})[0]
    if "href=" in raw:
        rep.fail("lib/artpack_sanitize.py", "ART-LINK-RAW", "raw HTML kept a web or share link: %r" % raw, "drop the href")
    start = time.time()
    MD.render_markdown("[a](" * 50000, {})
    AP.collect_md_assets("![a](" * 50000, "/nonexistent")
    if time.time() - start > 5:
        rep.fail("lib/artpack_md.py", "ART-LINK-TIME", "50,000 unclosed links took %.1f s" % (time.time() - start), "bound the link pattern")


def run_hardening_cases(rep, tmp, art_py, AP, signed, failed, allowed):
    import artpack_md as MD
    hdir = os.path.join(tmp, "harden")
    os.makedirs(hdir)
    _labels(rep, hdir, art_py, AP, signed, failed, allowed)
    _symlinks(rep, hdir, art_py)
    _terminal(rep, hdir, art_py, AP)
    _links(rep, MD, AP)
