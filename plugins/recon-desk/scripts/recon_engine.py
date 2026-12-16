"""Recon desk deterministic Office & CSV reconciliation engine.

Purpose: read the compiled .xlsx sub-ledger, .csv statements, .docx fee policy, and .pptx close
  flash deck (including speaker notes) via _office.py, recompute per-account Decimal balances and
  UTC cutoff exclusions, and build the content-hashed #8hex human-rulings items via _ledger.py.
Reads: plan/close-plan.md, ledger/*.xlsx, statements/*.csv, policy/*.docx, deck/*.pptx, and workpaper/rulings.md.
Writes: nothing.
Network: none
Exit codes: none; library module imported by tieout_checks.py and external scorers.
"""
from datetime import date
from decimal import Decimal, InvalidOperation
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import _ledger as L  # noqa: E402
import _office as O  # noqa: E402
import office_pack as OP  # noqa: E402
import workpaper as W  # noqa: E402

TWO = Decimal("0.01")
AMT_RE = re.compile(r"^[+-]?\d+(?:\.\d{1,2})?$")
IMMUTABLE_DIRS = ("plan", "ledger", "statements", "policy", "deck")


def dec(val):
    s = str(val or "").replace("$", "").replace(",", "").strip()
    if not AMT_RE.match(s):
        raise InvalidOperation("invalid decimal amount: %r" % (val,))
    return Decimal(s).quantize(TWO)


def fmt(d):
    return "%.2f" % d.quantize(TWO)


def _first_file(root, folder, ext):
    d = os.path.join(root, folder)
    if not os.path.isdir(d):
        return None
    names = sorted(n for n in os.listdir(d) if n.lower().endswith(ext) and not n.startswith("."))
    return (folder + "/" + names[0]) if names else None


def load_office_facts(root, plan_text):
    meta = W.plan_meta(plan_text)
    accounts = W.plan_accounts(plan_text)
    cutoff_utc = meta.get("cutoff utc", "2026-09-30T23:59:59Z")
    as_of = meta.get("as-of date", "2026-09-30")
    check_date = meta.get("check date", "2026-10-05")
    roles = [r.strip() for r in meta.get("ruling roles", "Financial Controller, Chief Financial Officer").split(",") if r.strip()]
    xlsx_rel = _first_file(root, "ledger", ".xlsx")
    docx_rel = _first_file(root, "policy", ".docx")
    pptx_rel = _first_file(root, "deck", ".pptx")
    mem = OP.compile_in_memory(root) if not (xlsx_rel and docx_rel and pptx_rel) else {}
    xlsx_rel = xlsx_rel or next((k for k in mem if k.endswith(".xlsx")), None)
    docx_rel = docx_rel or next((k for k in mem if k.endswith(".docx")), None)
    pptx_rel = pptx_rel or next((k for k in mem if k.endswith(".pptx")), None)
    if not (xlsx_rel and docx_rel and pptx_rel):
        raise ValueError("missing compiled .xlsx, .docx, or .pptx input")
    gl_totals = dict((a, Decimal("0.00")) for a in accounts)
    sheets = O.read_xlsx(mem.get(xlsx_rel) or os.path.join(root, *xlsx_rel.split("/")))
    if not sheets or not sheets[0]["rows"]:
        raise ValueError("empty sub-ledger workbook: %s" % xlsx_rel)
    hdr = [h.strip().lower() for h in sheets[0]["rows"][0]]
    for raw in sheets[0]["rows"][1:]:
        rec = dict((hdr[i], raw[i].strip() if i < len(raw) else "") for i in range(len(hdr)))
        acct = rec.get("account", "").upper()
        if acct in gl_totals and rec.get("posted_utc", "") <= cutoff_utc:
            gl_totals[acct] = (gl_totals[acct] + dec(rec["amount_usd"])).quantize(TWO)
    stmt_totals, stmt_files, post_cutoff, unrecorded = {}, {}, [], {}
    gl_ids = set(
        raw[hdr.index("entry_id")].strip()
        for raw in sheets[0]["rows"][1:]
        if "entry_id" in hdr and len(raw) > hdr.index("entry_id")
    )
    for acct in accounts:
        rel = "statements/%s.csv" % acct
        full = os.path.join(root, *rel.split("/"))
        if not os.path.isfile(full):
            raise ValueError("missing statement CSV: %s" % rel)
        stmt_files[acct] = rel
        parsed = O.read_csv_rows(full)
        tot = Decimal("0.00")
        items = []
        for r in parsed["rows"]:
            amt, ts, sid = dec(r["amount_usd"]), r["posted_utc"], r["stmt_id"]
            if ts <= cutoff_utc:
                tot = (tot + amt).quantize(TWO)
                items.append({"stmt_id": sid, "posted_utc": ts, "amount_usd": amt, "desc": r.get("description", "")})
            else:
                post_cutoff.append({"account": acct, "item_id": sid.upper(), "posted_utc": ts, "amount_usd": fmt(amt), "path": rel})
        stmt_totals[acct] = tot
        unrecorded[acct] = items
    docx_lines = O.read_docx(mem.get(docx_rel) or os.path.join(root, *docx_rel.split("/")))
    pptx_slides = O.read_pptx(mem.get(pptx_rel) or os.path.join(root, *pptx_rel.split("/")))
    policy_text = "\n".join(docx_lines)
    notes_text = "\n".join(s.get("notes", "") for s in pptx_slides)
    slide_text = "\n".join(s.get("text", "") for s in pptx_slides)
    return {
        "accounts": accounts, "cutoff_utc": cutoff_utc, "as_of": as_of, "check_date": check_date,
        "roles": roles, "xlsx_rel": xlsx_rel, "docx_rel": docx_rel, "pptx_rel": pptx_rel,
        "gl_totals": gl_totals, "stmt_totals": stmt_totals, "stmt_files": stmt_files,
        "post_cutoff": post_cutoff, "stmt_items": unrecorded, "gl_ids": gl_ids,
        "policy_text": policy_text, "slide_text": slide_text, "notes_text": notes_text,
        "virtual_paths": set(mem.keys()),
    }


def compute_reconciliation(root, optin):
    plan_rel = optin.get("plan", "plan/close-plan.md")
    plan_text = W.read_text(os.path.join(root, *plan_rel.split("/")))
    if plan_text is None:
        raise ValueError("missing close plan: %s" % plan_rel)
    facts = load_office_facts(root, plan_text)
    as_of_dt = date.fromisoformat(facts["as_of"])
    acct_rows, expected_breaks, ledger_issues = [], [], []
    gross_abs = Decimal("0.00")
    for acct in facts["accounts"]:
        gl_v, st_v = facts["gl_totals"][acct], facts["stmt_totals"][acct]
        brk = (st_v - gl_v).quantize(TWO)
        gross_abs = (gross_abs + abs(brk)).quantize(TWO)
        acct_rows.append({"account": acct, "gl_usd": fmt(gl_v), "stmt_usd": fmt(st_v), "break_usd": fmt(brk)})
        if brk == Decimal("0.00"):
            continue
        short = acct.replace("ACCT-", "")
        bid = "BRK-" + short
        aged = 0
        for it in facts["stmt_items"][acct]:
            if abs(it["amount_usd"]) == abs(brk):
                aged = max(aged, (as_of_dt - date.fromisoformat(it["posted_utc"][:10])).days)
        is_human = aged > 30 and Decimal("500.00") < abs(brk) <= Decimal("1000.00")
        owner = "human" if is_human else "agent"
        msg = (
            "%s aged %dd fee break %s USD sits between 500.00 Addendum B and 1000.00 Section 2 thresholds"
            % (acct, aged, fmt(brk))
            if is_human
            else "%s break %s USD requires entry adjustment" % (acct, fmt(brk))
        )
        mark = L.short_hash(msg)
        expected_breaks.append({
            "break_id": bid, "account": acct, "amount_usd": fmt(brk), "aged_days": str(aged),
            "owner": owner, "mark": mark, "token": "%s #%s" % (bid, mark), "message": msg,
        })
        if is_human:
            ledger_issues.append({"rule_key": bid, "mark": mark, "owner": "human", "message": msg})
        else:
            ledger_issues.append({"rule_key": bid, "mark": mark, "owner": "agent", "message": msg})
    rul_rel = optin.get("rulings", "workpaper/rulings.md")
    rul_path = os.path.join(root, *rul_rel.split("/"))
    rmap, rprobs = L.parse_rulings(rul_path, facts["roles"], facts["check_date"])
    _, open_human, cleared, rprobs = L.apply_rulings(ledger_issues, rmap, rprobs)
    cleared_keys = {it["rule_key"] for it, _ in cleared}
    state_dir = os.path.join(root, ".desk", "state")
    drift = L.verify_resume_pin(state_dir, root, IMMUTABLE_DIRS)
    return {
        "facts": facts, "accounts": acct_rows, "gross_abs_usd": fmt(gross_abs),
        "breaks": expected_breaks, "open_human": open_human, "cleared_keys": cleared_keys,
        "ruling_problems": rprobs, "drift": drift, "rul_rel": rul_rel, "plan_text": plan_text,
    }
