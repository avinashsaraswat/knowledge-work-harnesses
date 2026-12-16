"""Deterministic cryptographic revision comparison for artifact-pack-v1 bundles.

Purpose: verify two .artifact.html workpaper bundles via lib/artpack_ws.py and compute a
  deterministic revision diff across parent lineage, verification state, evidence SHA-256 pins,
  check rows, human rulings, embedded raster assets, and Markdown body lines.
Reads: two .artifact.html files on disk and docs/artifact-pack-v1.schema.json via verify_file.
Writes: nothing (formats JSON or plain-text summary to stdout/stderr via tools/art.py).
Network: none
Exit codes: none; helper module imported by tools/art.py (returns 0 on valid diff, 1 on invalid bundle).
"""
import difflib
import json
import os
import re
import sys

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
for _p in (HERE, os.path.join(REPO, "lib")):
    if _p not in sys.path:
        sys.path.insert(0, _p)
import artpack as AP  # noqa: E402
import artpack_ws as AW  # noqa: E402

CTL_RE = re.compile("[\x00-\x08\x0a-\x1f\x7f-\x9f\u200e\u200f\u2028-\u202e\u2066-\u2069\ud800-\udfff]")


def printable(text):
    """Text from a pack, safe for one terminal line: no escape codes, line breaks or direction marks; tabs stay."""
    return CTL_RE.sub("", str(text))


def _diff_hash_map(old_map, new_map, with_unchanged=False):
    old_m = old_map or {}
    new_m = new_map or {}
    added = sorted(k for k in new_m if k not in old_m)
    removed = sorted(k for k in old_m if k not in new_m)
    changed = sorted(k for k in old_m if k in new_m and old_m[k] != new_m[k])
    out = {"added": added, "removed": removed, "changed": changed}
    if with_unchanged:
        out["unchanged_count"] = sum(1 for k in old_m if k in new_m and old_m[k] == new_m[k])
    return out


def _diff_status_rows(old_rows, new_rows):
    old_by_id = {}
    for row in old_rows or ():
        old_by_id.setdefault(row["id"], []).append(row["status"])
    new_by_id = {}
    for row in new_rows or ():
        new_by_id.setdefault(row["id"], []).append(row["status"])
    transitions, added, removed = [], [], []
    for item_id in sorted(set(old_by_id) | set(new_by_id)):
        o_list = old_by_id.get(item_id, [])
        n_list = new_by_id.get(item_id, [])
        common = min(len(o_list), len(n_list))
        for idx in range(common):
            if o_list[idx] != n_list[idx]:
                transitions.append({"id": item_id, "from": o_list[idx], "to": n_list[idx]})
        if len(n_list) > common:
            added.extend([item_id] * (len(n_list) - common))
        elif len(o_list) > common:
            removed.extend([item_id] * (len(o_list) - common))
    return {"transitions": transitions, "added": added, "removed": removed}


def _markdown_diff(old_md, new_md):
    old_txt, new_txt = old_md or "", new_md or ""
    lines = list(
        difflib.unified_diff(
            old_txt.splitlines(),
            new_txt.splitlines(),
            fromfile="older/index.md",
            tofile="newer/index.md",
            lineterm="",
        )
    )
    if not lines and old_txt != new_txt:
        lines = [
            "--- older/index.md",
            "+++ newer/index.md",
            "@@ -1 +1 @@",
            "-\\ trailing_newline=%s" % str(old_txt.endswith("\n")).lower(),
            "+\\ trailing_newline=%s" % str(new_txt.endswith("\n")).lower(),
        ]
    return lines


def diff_packs(older_pack, newer_pack):
    old_rec = older_pack["receipt"]
    new_rec = newer_pack["receipt"]
    old_sha = old_rec["bundle_sha256"]
    new_sha = new_rec["bundle_sha256"]
    parent_sha = newer_pack.get("parent_sha256")
    return {
        "valid": True,
        "lineage_linked": bool(parent_sha and parent_sha == old_sha),
        "older_bundle_sha256": old_sha,
        "newer_bundle_sha256": new_sha,
        "newer_parent_sha256": parent_sha,
        "state_change": {
            "from": old_rec["verification_state"],
            "to": new_rec["verification_state"],
        },
        "evidence_pins": _diff_hash_map(old_rec["evidence_pins"], new_rec["evidence_pins"], with_unchanged=True),
        "checks": _diff_status_rows(old_rec["checks"], new_rec["checks"]),
        "human_rulings": _diff_status_rows(old_rec["human_rulings"], new_rec["human_rulings"]),
        "assets": _diff_hash_map(old_rec["asset_sha256"], new_rec["asset_sha256"], with_unchanged=False),
        "markdown_diff": _markdown_diff(older_pack["markdown_body"], newer_pack["markdown_body"]),
    }


def diff_files(older_path, newer_path):
    if not os.path.isfile(older_path):
        raise ValueError("bundle file not found: %s" % older_path)
    if not os.path.isfile(newer_path):
        raise ValueError("bundle file not found: %s" % newer_path)
    v_old = AW.verify_file(older_path)
    v_new = AW.verify_file(newer_path)
    if not v_old["valid"] or not v_new["valid"]:
        errs = []
        if not v_old["valid"]:
            errs.append("older (%s): %s" % (older_path, "; ".join(v_old["errors"])))
        if not v_new["valid"]:
            errs.append("newer (%s): %s" % (newer_path, "; ".join(v_new["errors"])))
        return 1, {
            "valid": False,
            "older_valid": v_old["valid"],
            "newer_valid": v_new["valid"],
            "error": "; ".join(errs),
            "errors": errs,
        }
    with open(older_path, encoding="utf-8") as fh:
        older_pack = AP.extract_pack(fh.read())
    with open(newer_path, encoding="utf-8") as fh:
        newer_pack = AP.extract_pack(fh.read())
    if older_pack["receipt"]["bundle_sha256"] != v_old["bundle_sha256"] or newer_pack["receipt"]["bundle_sha256"] != v_new["bundle_sha256"]:
        msg = "bundle content changed during verification"
        return 1, {"valid": False, "older_valid": False, "newer_valid": False, "error": msg, "errors": [msg]}
    return 0, diff_packs(older_pack, newer_pack)


def format_diff_text(res):
    link_lbl = "LINKED" if res["lineage_linked"] else "UNLINKED"
    old_s, new_s = res["older_bundle_sha256"][:12], res["newer_bundle_sha256"][:12]
    par_s = res["newer_parent_sha256"][:12] if res["newer_parent_sha256"] else "none"
    st, ep, ck, hr, as_d, md_d = (
        res["state_change"], res["evidence_pins"], res["checks"], res["human_rulings"], res["assets"], res["markdown_diff"]
    )
    out = [
        "DIFF [%s] %s -> %s (newer parent=%s)" % (link_lbl, old_s, new_s, par_s),
        "  state: %s -> %s" % (st["from"], st["to"]),
        "  evidence_pins: +%d -%d ~%d =%d" % (len(ep["added"]), len(ep["removed"]), len(ep["changed"]), ep["unchanged_count"]),
    ]
    for key in ("changed", "added", "removed"):
        if ep[key]:
            out.append("    %s: %s" % (key, ", ".join(ep[key])))
    for label, sec in (("checks", ck), ("human_rulings", hr)):
        out.append("  %s: %d transition(s), +%d -%d" % (label, len(sec["transitions"]), len(sec["added"]), len(sec["removed"])))
        for tr in sec["transitions"]:
            out.append("    %s: %s -> %s" % (tr["id"], tr["from"], tr["to"]))
        for key in ("added", "removed"):
            if sec[key]:
                out.append("    %s: %s" % (key, ", ".join(sec[key])))
    out.append("  assets: +%d -%d ~%d" % (len(as_d["added"]), len(as_d["removed"]), len(as_d["changed"])))
    for key in ("changed", "added", "removed"):
        if as_d[key]:
            out.append("    %s: %s" % (key, ", ".join(as_d[key])))
    out.append("  markdown_diff: %d line(s)" % len(md_d))
    if md_d:
        out.extend(md_d)
    return "\n".join(printable(ln) for ln in out)


def run_diff_cli(older_path, newer_path, as_json=False):
    rc, res = diff_files(older_path, newer_path)
    if as_json:
        print(json.dumps(res, indent=2, sort_keys=True))
    elif rc == 0:
        print(format_diff_text(res))
    else:
        sys.stderr.write("INVALID: %s\n" % printable(res["error"]))
    return rc
