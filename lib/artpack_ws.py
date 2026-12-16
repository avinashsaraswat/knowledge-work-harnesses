"""Workspace and standalone Markdown bundler for artifact-pack-v1.

Purpose: bundle bounded desk workspaces, starter-recipe workspaces, and standalone Markdown files
  into artifact-pack-v1 dictionaries, re-checking realpath on every file read and detecting blank
  human sign-off sections across every desk and starter recipe.
Reads: workspace deliverables, evidence files, checkpoint.json, and rulings.md via artpack_bounds.py.
Writes: quarantined index.md, assets/, and receipt.json via lib/artpack_io.py when unpacking.
Network: none
Exit codes: none; library module.
"""
import fnmatch, json, os, sys  # noqa: E401

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import artpack as AP  # noqa: E402
import artpack_bounds as AB  # noqa: E402
import artpack_io as AIO  # noqa: E402
import ledger as L  # noqa: E402
import md as M  # noqa: E402

DESK_EVIDENCE = {
    "finding-desk": ["finding", "evidence"],
    "control-test-desk": ["plan.md", "plan", "population", "evidence", "doa"],
    "filing-desk": ["Inbox", "Methods"],
    "recon-desk": ["plan", "ledger", "statements", "policy", "deck", "workpaper/rulings.md"],
}
RECIPE_SPEC = {
    "01-verified-filing": (None, ["Inbox", "_Log.md"]),
    "02-readonly-standup": (["Action-Board.md"], ["Action-Board.md", "Projects", "_Log.md"]),
    "03-claim-tieout": (["brief.md"], ["evidence"]),
    "04-adversarial-critic": (["memo.md"], ["sources.md"]),
    "05-financial-tieout": (["valuation-note.md"], ["filings"]),
    "06-incident-postmortem": (["postmortem.md"], ["telemetry", "adr"]),
    "07-multisession-itops": (["pack/readout.md"], ["data", "model", "evidence", "pack/rulings.md"]),
    "08-fleet-assurance": (["assurance-memo.md"], ["telemetry"]),
}
check_source_bounds = AB.check_source_bounds
detect_signoff_rulings = AB.detect_signoff_rulings
check_output_path = AIO.check_output_path
verify_pack_obj = AIO.verify_pack_obj
verify_file = AIO.verify_file
unpack_file = AIO.unpack_file


def _title_and_summary(md_text, fallback):
    hs = M.headings(md_text)
    title = hs[0][1] if hs else fallback
    plain = [ln.strip() for _, ln, hid in M._body(md_text) if not hid and ln.strip() and not ln.lstrip().startswith(("#", "|", ">", "!"))]
    return title, (plain[0][:180] if plain else title)


def _bounded_pins(ws, rel_list):
    pins = {}
    for rel in rel_list:
        full = os.path.join(ws, *rel.split("/"))
        if not os.path.lexists(full):
            continue
        real_full = os.path.realpath(full)
        if not AB.inside(real_full, ws):
            raise ValueError("evidence path leaves workspace (%s -> %s)" % (rel, real_full))
        if os.path.isfile(real_full):
            k = os.path.relpath(real_full, ws).replace(os.sep, "/")
            pins[k] = AP.sha256_bytes(AB.read_bounded_bytes(real_full, ws))
        elif os.path.isdir(real_full):
            for cur, dirs, files in os.walk(real_full, onerror=AB.raise_walk_error):
                dirs[:] = sorted(d for d in dirs if not d.startswith("."))
                for fn in sorted(files):
                    if fn.startswith("."):
                        continue
                    fp = os.path.join(cur, fn)
                    k = os.path.relpath(fp, ws).replace(os.sep, "/")
                    pins[k] = AP.sha256_bytes(AB.read_bounded_bytes(fp, ws))
    return pins


def _desk_deliverables(ws, target, opt):
    rels = [opt[k] for k in ("workbook", "workpaper") if isinstance(opt.get(k), str)]
    if target == "finding-desk" and isinstance(opt.get("workbook"), str) and opt.get("finding"):
        wb_dir = os.path.join(ws, os.path.dirname(opt["workbook"]))
        pat = "board-summary-%s-day-*.md" % opt["finding"]
        if os.path.isdir(wb_dir):
            for fn in sorted(os.listdir(wb_dir)):
                if fnmatch.fnmatchcase(fn, pat):
                    rels.append(os.path.dirname(opt["workbook"]) + "/" + fn)
    if target == "filing-desk":
        sec = opt.get("section") or ""
        sec_dir = os.path.join(ws, sec) if sec else ""
        if sec and os.path.isdir(sec_dir):
            for fn in sorted(os.listdir(sec_dir)):
                if fn.endswith(".md") and not fn.startswith("."):
                    rels.append(sec + "/" + fn)
        if isinstance(opt.get("log"), str):
            rels.append(opt["log"])
    if os.path.isfile(os.path.join(ws, "out", "run-report.md")):
        rels.append("out/run-report.md")
    return rels


def _recipe_deliverables(ws, target):
    cands, ev_dirs = RECIPE_SPEC.get(target, ([], []))
    if target == "01-verified-filing":
        rels = [fn for fn in sorted(os.listdir(ws))
                if fn.endswith(".md") and not fn.startswith(".") and fn not in ("WORKSPACE-AGENTS.md",)]
        return rels, ev_dirs
    rels = [r for r in (cands or []) if os.path.isfile(os.path.join(ws, *r.split("/")))]
    if target == "02-readonly-standup" and os.path.isdir(os.path.join(ws, "Projects")):
        for fn in sorted(os.listdir(os.path.join(ws, "Projects"))):
            if fn.endswith(".md") and not fn.startswith("."):
                rels.append("Projects/" + fn)
    return rels, ev_dirs


def pack_markdown_path(md_path, author="", parent_sha256=None, sign_fn=None, source_bound=None):
    real_md = check_source_bounds(md_path)
    bound = os.path.realpath(source_bound) if source_bound else os.path.dirname(real_md)
    raw_txt = AB.read_bounded_text(real_md, bound)
    norm_md, assets = AP.collect_md_assets(raw_txt, os.path.dirname(real_md), source_bound=bound)
    title, summary = _title_and_summary(norm_md, os.path.splitext(os.path.basename(real_md))[0])
    return AP.build_pack(title=title, markdown_body=norm_md, source_kind="standalone", source_id="standalone",
                         author=author, summary=summary, tags=["standalone"], parent_sha256=parent_sha256,
                         assets=assets, human_rulings=detect_signoff_rulings(norm_md), sign_fn=sign_fn)


def pack_workspace(ws, verify_fn, author="", parent_sha256=None, sign_fn=None):
    ws = check_source_bounds(ws)
    vres = verify_fn(ws)
    kind, target = vres["kind"], vres["target"]
    runner = "tools/verify.py (%s:%s)" % (kind, target)
    checks = [
        {"id": c["code"], "name": "%s check %s" % (target, c["code"]), "status": "PASS" if c["pass"] else "FAIL",
         "runner": runner, "detail": "; ".join(c.get("rows") or []) or ("passed" if c["pass"] else "failed")}
        for c in vres.get("checks", [])
    ]
    rulings = []
    if kind == "desk":
        opt = json.loads(AB.read_bounded_text(os.path.join(ws, ".desk", target + ".json"), ws))
        ev_dirs = DESK_EVIDENCE.get(target, [])
        md_rels = _desk_deliverables(ws, target, opt)
        for it in vres.get("open_human") or []:
            rulings.append({"id": it["token"].split()[0], "prompt": it["message"], "status": "OPEN", "signature_token": None})
        rul_rel = opt.get("rulings")
        if isinstance(rul_rel, str) and os.path.lexists(os.path.join(ws, *rul_rel.split("/"))):
            rul_p = os.path.join(ws, *rul_rel.split("/"))
            AB.read_bounded_bytes(rul_p, ws)
            smap, _ = L.parse_rulings(rul_p, ["Financial Controller", "Chief Financial Officer"], "")
            for tok, rinfo in sorted(smap.items()):
                if rinfo.get("action") == "cleared":
                    rulings.append({"id": rinfo["key"], "prompt": rinfo["reason"], "status": "SIGNED", "signature_token": tok})
    else:
        md_rels, ev_dirs = _recipe_deliverables(ws, target)
        cp_p, rul_p, defs_p = os.path.join(ws, ".agents", "state", "checkpoint.json"), os.path.join(ws, "pack", "rulings.md"), os.path.join(ws, "model", "definitions.json")
        cp_items = vres.get("open_human")
        if cp_items is None and os.path.lexists(cp_p):
            cp_items = json.loads(AB.read_bounded_text(cp_p, ws)).get("open_human", [])
        for it in cp_items or []:
            rulings.append({"id": it["token"].split()[0], "prompt": it["message"], "status": "OPEN", "signature_token": None})
        if os.path.lexists(rul_p) and os.path.lexists(defs_p):
            AB.read_bounded_bytes(rul_p, ws)
            defs = json.loads(AB.read_bounded_text(defs_p, ws))
            smap, _ = L.parse_rulings(rul_p, defs.get("ruling_roles", []), defs.get("check_date", ""))
            for tok, rinfo in sorted(smap.items()):
                if rinfo.get("action") == "cleared":
                    rulings.append({"id": rinfo["key"], "prompt": rinfo["reason"], "status": "SIGNED", "signature_token": tok})
    pins = _bounded_pins(ws, ev_dirs) if ev_dirs else {}
    parts, all_assets = [], {}
    for rel in md_rels:
        fp = os.path.join(ws, *rel.split("/"))
        if os.path.lexists(fp):
            raw_md = AB.read_bounded_text(fp, ws)
            txt, a = AP.collect_md_assets(raw_md, os.path.dirname(os.path.realpath(fp)), source_bound=ws)
            parts.append(txt)
            all_assets.update(a)
    combined = "\n\n---\n\n".join(parts) if parts else ("# %s\n\nWorkspace summary." % target)
    rulings.extend(detect_signoff_rulings(combined))
    title, summary = _title_and_summary(combined, target)
    return AP.build_pack(title=title, markdown_body=combined, source_kind=kind, source_id=target,
                         author=author or target, summary=summary, tags=[kind, target], parent_sha256=parent_sha256,
                         assets=all_assets, evidence_pins=pins, checks=checks, human_rulings=rulings, sign_fn=sign_fn)
