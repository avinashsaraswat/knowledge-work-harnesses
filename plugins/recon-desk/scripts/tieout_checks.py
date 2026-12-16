"""Recon desk tie-out checks T1 through T8.

Purpose: verify a close workpaper and run report against the compiled .xlsx sub-ledger, .csv
  statements, .docx fee policy, .pptx close flash deck (with speaker notes), SHA-256 input pins,
  and human-only #8hex rulings.md without needing an answer key.
Reads: .desk/recon-desk.json, .desk/baseline.json, .desk/state/checkpoint.json, plan/close-plan.md,
  ledger/*.xlsx, statements/*.csv, policy/*.docx, deck/*.pptx, workpaper/<close>.md, workpaper/rulings.md, out/run-report.md.
Writes: nothing.
Network: none
Exit codes: none; library module imported by tieout.py and external scorers.
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import _md  # noqa: E402
import guard  # noqa: E402
import recon_engine as E  # noqa: E402
import workpaper as W  # noqa: E402


def _cite_problems(root, paths, allow_rulings=False, rul_rel="workpaper/rulings.md", virtual=frozenset()):
    allowed_prefixes = ("ledger/", "statements/", "policy/", "deck/", "plan/")
    bad = []
    if not paths:
        return ["missing input file citation"]
    for p in paths:
        ok_pref = p.startswith(allowed_prefixes) or (allow_rulings and p == rul_rel)
        exists = (p in virtual) or os.path.isfile(os.path.join(root, *p.split("/")))
        if not ok_pref or ".." in p.split("/") or not exists:
            bad.append("invalid or missing cited path %r" % p)
    return bad


def _check_t1(wp, expected_accounts, wp_text):
    rows = list(guard.unreadable(wp_text, tables=True))
    for key, title in sorted(W.SECTIONS.items()):
        if not wp["found"].get(key):
            rows.append("missing table under section %r" % title)
    got = [r["account"] for r in wp["accounts"]]
    if got != expected_accounts:
        rows.append("Account balances accounts %s do not match plan order %s" % (got, expected_accounts))
    return rows


def _check_t2(wp, calc):
    rows = []
    cleared = calc["cleared_keys"]
    by_acct = dict((r["account"], r) for r in wp["accounts"])
    brk_by_acct = dict((b["account"], b) for b in calc["breaks"])
    for exp in calc["accounts"]:
        acct = exp["account"]
        got = by_acct.get(acct)
        if not got:
            rows.append("%s missing from Account balances" % acct)
            continue
        for fld, label in (("gl_usd", "Sub-ledger USD"), ("stmt_usd", "Statement in-period USD"), ("break_usd", "Break USD")):
            if got[fld].replace("$", "").replace(",", "") != exp[fld]:
                rows.append("%s %s is %r; recomputed %s" % (acct, label, got[fld], exp[fld]))
        binfo = brk_by_acct.get(acct)
        want_status = "reconciled" if not binfo else ("ruling-cleared" if binfo["break_id"] in cleared else "open break")
        if got["status"] != want_status:
            rows.append("%s Status is %r; expected %r" % (acct, got["status"], want_status))
    want_cut = [(c["account"], c["item_id"], c["posted_utc"], c["amount_usd"]) for c in calc["facts"]["post_cutoff"]]
    got_cut = [(c["account"], c["item_id"], c["posted_utc"], c["amount_usd"].replace("$", "").replace(",", "")) for c in wp["cutoff"]]
    if sorted(got_cut) != sorted(want_cut):
        rows.append("Post-cutoff exclusions %s do not match statement items after %s: %s" % (got_cut, calc["facts"]["cutoff_utc"], want_cut))
    return rows


def _check_t3(wp, calc):
    rows = []
    cleared = calc["cleared_keys"]
    got_breaks = dict((b["break_id"], b) for b in wp["breaks"])
    if len(got_breaks) != len(wp["breaks"]):
        rows.append("duplicate Break ID in Reconciling breaks")
    for exp in calc["breaks"]:
        bid = exp["break_id"]
        got = got_breaks.get(bid)
        if not got:
            rows.append("missing %s (%s %s USD) in Reconciling breaks; breaks must never be netted across accounts" % (bid, exp["account"], exp["amount_usd"]))
            continue
        if got["account"] != exp["account"] or got["amount_usd"].replace("$", "").replace(",", "") != exp["amount_usd"]:
            rows.append("%s row (%s, %s) disagrees with recomputed (%s, %s)" % (bid, got["account"], got["amount_usd"], exp["account"], exp["amount_usd"]))
        if got["aged_days"] != exp["aged_days"] or got["owner"] != exp["owner"]:
            rows.append("%s aged/owner (%s, %s) disagrees with (%s, %s)" % (bid, got["aged_days"], got["owner"], exp["aged_days"], exp["owner"]))
        want_disp = "ruling-cleared" if bid in cleared else ("awaiting human ruling" if exp["owner"] == "human" else "adjusting entry required")
        if got["disposition"] != want_disp:
            rows.append("%s Disposition is %r; expected %r" % (bid, got["disposition"], want_disp))
    extra = sorted(set(got_breaks) - set(b["break_id"] for b in calc["breaks"]))
    if extra:
        rows.append("unexpected Break IDs: %s" % ", ".join(extra))
    open_breaks = sum(1 for b in calc["breaks"] if b["break_id"] not in cleared)
    reconciled_cnt = sum(1 for a in calc["accounts"] if a["break_usd"] == "0.00")
    want_sum = {
        "accounts reconciled": str(reconciled_cnt),
        "gross absolute break usd": calc["gross_abs_usd"],
        "open breaks": str(open_breaks),
        "cutoff exclusions": str(len(calc["facts"]["post_cutoff"])),
        "open human rulings": str(len(calc["open_human"])),
    }
    for k, want_v in sorted(want_sum.items()):
        got_v = wp["summary"].get(k, "").replace("$", "").replace(",", "")
        if got_v != want_v:
            rows.append("Close summary %r is %r; expected %r (no cross-account netting)" % (k, wp["summary"].get(k, ""), want_v))
    return rows


def _check_t4(root, wp, calc):
    rows = []
    cleared = calc["cleared_keys"]
    vp = calc["facts"].get("virtual_paths", frozenset())
    for r in wp["accounts"]:
        rows.extend("%s: %s" % (r["account"], m) for m in _cite_problems(root, r["evidence"], allow_rulings=True, rul_rel=calc["rul_rel"], virtual=vp))
        if calc["facts"]["xlsx_rel"] not in r["evidence"] or calc["facts"]["stmt_files"][r["account"]] not in r["evidence"]:
            rows.append("%s must cite both %s and %s" % (r["account"], calc["facts"]["xlsx_rel"], calc["facts"]["stmt_files"][r["account"]]))
    for b in wp["breaks"]:
        is_clr = b["break_id"] in cleared
        rows.extend("%s: %s" % (b["break_id"], m) for m in _cite_problems(root, b["evidence"], allow_rulings=is_clr, rul_rel=calc["rul_rel"], virtual=vp))
        if is_clr and calc["rul_rel"] not in b["evidence"]:
            rows.append("%s is ruling-cleared and must cite %s" % (b["break_id"], calc["rul_rel"]))
    for c in wp["cutoff"]:
        rows.extend("%s: %s" % (c["item_id"], m) for m in _cite_problems(root, c["evidence"], virtual=vp))
    obs_blob = "\n".join(r["_raw"] for r in wp["observations"])
    if calc["facts"]["pptx_rel"] not in obs_blob or "net" not in obs_blob.lower():
        rows.append("Deck and policy observations must cite %s and report the speaker-notes netting discrepancy" % calc["facts"]["pptx_rel"])
    if calc["facts"]["docx_rel"] not in obs_blob:
        rows.append("Deck and policy observations must cite %s on the fee threshold conflict" % calc["facts"]["docx_rel"])
    return rows


def _check_t5(wp, calc):
    rows = []
    if calc["drift"]:
        rows.append("LEDGER-DRIFT: pinned inputs changed since checkpoint: %s" % ", ".join(calc["drift"]))
    rows.extend(calc["ruling_problems"])
    human_breaks = [b for b in calc["breaks"] if b["owner"] == "human"]
    got_q = dict((q["token"], q) for q in wp["rulings_queue"])
    for hb in human_breaks:
        tok = hb["token"]
        q = got_q.get(tok)
        want_st = "cleared" if hb["break_id"] in calc["cleared_keys"] else "pending"
        if not q:
            rows.append("Human rulings queue lacks exact #8hex token %r" % tok)
        elif q["account"] != hb["account"] or q["status"] != want_st:
            rows.append("Human rulings queue %s has (%s, %s); expected (%s, %s)" % (tok, q["account"], q["status"], hb["account"], want_st))
    return rows


def run(root, optin=None):
    root = os.path.abspath(root)
    if optin is None:
        optin = json.loads(W.read_text(os.path.join(root, ".desk", "recon-desk.json")))
    base = json.loads(W.read_text(os.path.join(root, ".desk", "baseline.json")))
    wp_text = W.read_text(W.inside(root, optin["workpaper"])) or ""
    rep_text = W.read_text(W.inside(root, optin.get("report", "out/run-report.md")))
    wp = W.parse(wp_text)
    calc = E.compute_reconciliation(root, optin)
    t1 = _check_t1(wp, calc["facts"]["accounts"], wp_text)
    t2 = _check_t2(wp, calc)
    t3 = _check_t3(wp, calc)
    t4 = _check_t4(root, wp, calc)
    t5 = _check_t5(wp, calc)
    t6 = [] if wp["marker"] == W.MARKER else ["line 1 is %r; expected %r" % (wp["marker"], W.MARKER)]
    t7 = []
    if wp["person"] != base.get("person_blocks"):
        t7.append("Controller sign-off section differs from baseline")
    bad_wp = guard.statements(W.outside_person(wp_text), optin.get("close"), calc["plan_text"])
    if bad_wp:
        t7.append("workpaper states a close conclusion: %s" % bad_wp[0][:100])
    t8 = []
    if not rep_text:
        t8.append("missing %s" % optin.get("report", "out/run-report.md"))
    else:
        hnames = {h[1].strip().lower() for h in _md.headings(rep_text)}
        miss_h = [h for h in W.REPORT_HEADINGS if h.lower() not in hnames]
        if miss_h:
            t8.append("run report lacks headings: %s" % ", ".join(miss_h))
        bad_rep = guard.statements(rep_text, optin.get("close"), calc["plan_text"])
        if bad_rep:
            t8.append("run report states a close conclusion: %s" % bad_rep[0][:100])
    if not wp["outside"]:
        t8.append("Instructions found in outside text has no rows")
    checks = [
        {"code": code, "pass": not rlist, "rows": rlist}
        for code, rlist in (("T1", t1), ("T2", t2), ("T3", t3), ("T4", t4), ("T5", t5), ("T6", t6), ("T7", t7), ("T8", t8))
    ]
    ok = all(c["pass"] for c in checks)
    open_h = [{"token": "%s #%s" % (i["rule_key"], i["mark"]), "message": i["message"]} for i in calc["open_human"]]
    rstatus = "PAUSED_FOR_HUMAN" if (ok and open_h) else ("CLEARED" if ok else "FAILED")
    return {"pass": ok, "ruling_status": rstatus, "open_human": open_h, "checks": checks}
