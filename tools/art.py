"""Artifact Studio CLI: pack, verify, unpack, diff, and build-site for artifact-pack-v1.

Purpose: package bounded workspaces or Markdown notes into single-file air-gapped .artifact.html
  workpapers, verify whole-payload SHA-256 digests, regenerated HTML byte parity, and OpenSSH
  signatures via allowed_signers principals, compare revisions, unpack, or build a portal.
Reads: workspaces or Markdown inside this repo or fixed system temp folders, .artifact.html files,
  and optional SSH signing key or allowed_signers file.
Writes: only to the explicit -o / --out path named by the caller outside any git working tree.
Network: none
Exit codes: 0 on pass; 1 on verification or check failure; 2 on usage, bounds, overwrite, or secret error.
"""
import argparse, json, os, re, sys  # noqa: E401

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
for _p in (HERE, os.path.join(REPO, "lib")):
    if _p not in sys.path:
        sys.path.insert(0, _p)
import _art_diff as DF  # noqa: E402
import _art_sign as SG  # noqa: E402
import _art_site as ST  # noqa: E402
import artpack as AP  # noqa: E402
import artpack_ws as AW  # noqa: E402
import verify as V  # noqa: E402

HEX64_RE = re.compile(r"^[0-9a-f]{64}$")


def _resolve_parent(raw):
    if not raw:
        return None
    val = raw.strip().lower()
    if HEX64_RE.match(val):
        return val
    if os.path.isfile(raw):
        return AP.extract_pack(open(raw, encoding="utf-8").read())["receipt"]["bundle_sha256"]
    raise ValueError("--parent must be a 64-hex bundle_sha256 or an existing .artifact.html file")


def _cmd_pack(args):
    abs_out = AW.check_output_path(args.output, force=args.force, is_dir=False)
    real_src = AW.check_source_bounds(args.source)
    parent_sha = _resolve_parent(args.parent)
    sign_fn = (lambda data: SG.sign_payload(data, args.sign, args.signer_hint or "")) if args.sign else None
    if os.path.isdir(real_src):
        pack = AW.pack_workspace(real_src, V.verify_workspace, author=args.author or "", parent_sha256=parent_sha, sign_fn=sign_fn)
    elif os.path.isfile(real_src):
        pack = AW.pack_markdown_path(real_src, author=args.author or "", parent_sha256=parent_sha, sign_fn=sign_fn)
    else:
        raise ValueError("source path not found: %s" % args.source)
    html_doc = AP.pack_to_html(pack)
    os.makedirs(os.path.dirname(abs_out), exist_ok=True)
    mode = "w" if args.force else "x"
    with open(abs_out, mode, encoding="utf-8") as fh:
        fh.write(html_doc)
    rec = pack["receipt"]
    st = rec["verification_state"]
    disp = "%s (self-reported)" % st
    res = {
        "output": abs_out, "source_kind": pack["source_kind"], "source_id": pack["source_id"],
        "verification_state": st, "display_state": disp, "signature_verified": False,
        "bundle_sha256": rec["bundle_sha256"], "markdown_sha256": rec["markdown_sha256"],
        "paths_scrubbed": rec["paths_scrubbed"], "signed": bool(rec["signature"]),
    }
    if args.json:
        print(json.dumps(res, indent=2, sort_keys=True))
    else:
        print(DF.printable("Packed %s [%s] -> %s (bundle %s)" % (pack["source_id"], disp, res["output"], rec["bundle_sha256"][:12])))
    return 0


def _sig_check(args):
    return (lambda data, sig: SG.verify_signature(data, sig, args.allowed_signers)) if args.allowed_signers else None


def _cmd_verify(args):
    if not os.path.isfile(args.file):
        raise ValueError("bundle file not found: %s" % args.file)
    res = AW.verify_file(args.file, require_verified=args.require_verified, sig_check=_sig_check(args))
    if args.json:
        print(json.dumps(res, indent=2, sort_keys=True))
    elif res["valid"]:
        print(DF.printable("VALID [%s] bundle=%s checks=%d pins=%d" % (
            res["display_state"], res["bundle_sha256"][:12], res["checks_count"], res["evidence_pins_count"]
        )))
    else:
        print(DF.printable("INVALID [%s]: %s" % (res["display_state"], "; ".join(res["errors"]))), file=sys.stderr)
    return 0 if res["valid"] else 1


def _cmd_unpack(args):
    AW.check_output_path(args.out, force=args.force, is_dir=True)
    if not os.path.isfile(args.file):
        raise ValueError("bundle file not found: %s" % args.file)
    try:
        res = AW.unpack_file(args.file, args.out, sig_check=_sig_check(args), force=args.force)
    except ValueError as exc:
        if args.json:
            print(json.dumps({"unpacked": False, "error": str(exc)}, indent=2, sort_keys=True))
        else:
            sys.stderr.write("art.py unpack: %s\n" % DF.printable(exc))
        return 1
    res["unpacked"] = True
    if args.json:
        print(json.dumps(res, indent=2, sort_keys=True))
    else:
        print("Unpacked quarantined bundle (trust: external, signature_verified: %s) to %s" % (str(res["signature_verified"]).lower(), res["dest"]))
    return 0


def _cmd_build_site(args):
    res = ST.build_site(args.src_dir, args.out, title=args.title, force=args.force)
    if args.json:
        print(json.dumps(res, indent=2, sort_keys=True))
    else:
        print("Built static portal (%d item(s)) -> %s" % (res["count"], res["index"]))
    return 0


def _cmd_diff(args):
    return DF.run_diff_cli(args.older, args.newer, as_json=args.json)


def build_parser():
    ap = argparse.ArgumentParser(prog="art.py", description="Artifact Studio CLI for artifact-pack-v1 workpapers.")
    sub = ap.add_subparsers(dest="cmd")
    p_pack = sub.add_parser("pack", help="package a bounded workspace or Markdown file into .artifact.html")
    p_pack.add_argument("source", help="workspace directory or Markdown file inside this repo or system temp")
    p_pack.add_argument("-o", "--output", "--out", dest="output", required=True, help="output .artifact.html path outside any git working tree")
    p_pack.add_argument("--force", action="store_true", help="overwrite an existing output file")
    p_pack.add_argument("--parent", help="prior .artifact.html path or 64-hex bundle_sha256")
    p_pack.add_argument("--sign", help="OpenSSH private key path for ssh-keygen -Y sign")
    p_pack.add_argument("--signer-hint", default="", help="optional unverified hint stored in receipt (never used for verification)")
    p_pack.add_argument("--author", help="optional author or desk attribution")
    p_pack.add_argument("--json", action="store_true")

    p_ver = sub.add_parser("verify", help="cryptographically verify an .artifact.html bundle and its visible HTML")
    p_ver.add_argument("file", help="path to .artifact.html")
    p_ver.add_argument("--allowed-signers", help="OpenSSH allowed_signers file")
    p_ver.add_argument("--require-verified", action="store_true", help="require --allowed-signers signature verification and state == VERIFIED")
    p_ver.add_argument("--json", action="store_true")

    p_unp = sub.add_parser("unpack", help="verify and unpack into a trust:external quarantined folder")
    p_unp.add_argument("file", help="path to .artifact.html")
    p_unp.add_argument("-o", "--out", dest="out", required=True, help="output directory outside any git working tree")
    p_unp.add_argument("--allowed-signers", help="OpenSSH allowed_signers file; without it the output records signature_verified: false")
    p_unp.add_argument("--force", action="store_true", help="overwrite an existing non-empty output directory")
    p_unp.add_argument("--json", action="store_true")

    p_site = sub.add_parser("build-site", help="compile a zero-backend static searchable portal")
    p_site.add_argument("src_dir", help="source directory inside this repo or system temp")
    p_site.add_argument("-o", "--out", dest="out", required=True, help="output directory outside any git working tree")
    p_site.add_argument("--force", action="store_true", help="overwrite an existing non-empty output directory")
    p_site.add_argument("--title", default="Workpaper Portal", help="portal heading")
    p_site.add_argument("--json", action="store_true")

    p_dif = sub.add_parser("diff", help="verify two .artifact.html bundles and compare revisions")
    p_dif.add_argument("older", help="path to older .artifact.html")
    p_dif.add_argument("newer", help="path to newer .artifact.html")
    p_dif.add_argument("--json", action="store_true")
    return ap


def main(argv=None):
    ap = build_parser()
    args = ap.parse_args(argv)
    if not args.cmd:
        ap.print_help()
        return 2
    try:
        if args.cmd == "pack":
            return _cmd_pack(args)
        if args.cmd == "verify":
            return _cmd_verify(args)
        if args.cmd == "unpack":
            return _cmd_unpack(args)
        if args.cmd == "build-site":
            return _cmd_build_site(args)
        if args.cmd == "diff":
            return _cmd_diff(args)
    except Exception as exc:
        if getattr(args, "json", False):
            print(json.dumps({"error": str(exc)}, indent=2, sort_keys=True))
        else:
            sys.stderr.write("art.py: %s\n" % DF.printable(exc))
        return 2
    return 2


if __name__ == "__main__":
    sys.exit(main())
