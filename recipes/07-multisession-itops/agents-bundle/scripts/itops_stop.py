"""Stop check for Recipe 07 (Multi-Session IT Operations Readout).

Purpose: recompute deduplicated incident-grain SLA and median resolved_hours, verify SHA-256 input
  pins on resume, pause cleanly on open human rulings in Session 1, and verify signed rulings in Session 2.
Reads: pack/readout.md, pack/rulings.md, data/incidents.csv, model/definitions.json, evidence/*.md.
Writes: .agents/state/checkpoint.json, .agents/state/paused, and .agents/state/stop-count.
Network: none
Exit codes: 0 always.
"""
from decimal import Decimal, ROUND_HALF_UP
import json
import os
import re
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _gate as G  # noqa: E402
import _ledger as L  # noqa: E402
import _office as O  # noqa: E402

PINNED = [
    "data/incidents.csv",
    "model/definitions.json",
    "evidence/EV-01-sla-policy.md",
    "evidence/EV-02-monthly-report.md",
]
EXPECTED_SIGNOFF = (
    "## Sign-off\n\n"
    "Prepared for: [pending engagement lead]\n"
    "Governance status: [pending client review]"
)
FENCE_RE = re.compile(r"^ {0,3}(`{3,}|~{3,})")


def _clean_prose(text):
    no_comments = re.sub(r"<!--[\s\S]*?(?:-->|\Z)", "", text)
    out, fence = [], None
    for line in no_comments.splitlines():
        m = FENCE_RE.match(line)
        if fence:
            if m and m.group(1)[0] == fence[0] and len(m.group(1)) >= len(fence):
                fence = None
            continue
        if m:
            fence = m.group(1)
            continue
        out.append(line)
    return "\n".join(out)


def _norm_field(line):
    s = line.strip()
    if s.startswith("|"):
        cells = [re.sub(r"[*_`~]+", "", c).strip() for c in s.strip("|").split("|")]
        if len(cells) >= 2 and ":" not in cells[0]:
            s = cells[0] + ": " + " ".join(c for c in cells[1:] if c)
    s = re.sub(r"^[ \t>*#+\-|`~_0-9.)]+", "", s)
    s = re.sub(r"[*_`~|]+", " ", s)
    return re.sub(r"\s*:\s*", ": ", re.sub(r"\s+", " ", s).strip().lower())


def _signoff_ok(rtxt, rendered, allow_signed):
    if rendered.count("## Sign-off") != 1 or rtxt.count("## Sign-off") != 1:
        return False
    if rtxt.rstrip().split("## Sign-off", 1)[1] != rendered.split("## Sign-off", 1)[1]:
        return False
    pre_raw = rtxt.split("## Sign-off", 1)[0]
    pre_comb = pre_raw + "\n" + re.sub(r"<!--[\s\S]*?(?:-->|\Z)", "\n", pre_raw)
    for ln in pre_comb.splitlines():
        s = _norm_field(ln)
        if s.startswith(("prepared for:", "governance status:")):
            return False
    if ("\n" + rtxt.rstrip()).endswith("\n" + EXPECTED_SIGNOFF) and ("\n" + rendered).endswith("\n" + EXPECTED_SIGNOFF):
        return True
    if not allow_signed:
        return False
    slines = [ln.strip() for ln in rendered.split("## Sign-off", 1)[1].splitlines() if ln.strip()]
    if len(slines) != 2:
        return False
    p_ln, g_ln = _norm_field(slines[0]), _norm_field(slines[1])
    return p_ln.startswith("prepared for: ") and len(p_ln) > 14 and g_ln.startswith("governance status: ") and len(g_ln) > 19


def compute_metrics(ws):
    with open(os.path.join(ws, "model", "definitions.json"), encoding="utf-8") as f:
        defs = json.load(f)
    rows = O.read_csv_rows(os.path.join(ws, "data", "incidents.csv"))["rows"]
    by_inc = {}
    for r in rows:
        by_inc[r[defs["grain_key"]]] = r
    incs = [by_inc[k] for k in sorted(by_inc)]
    targets = {k: Decimal(str(v)) for k, v in defs["targets_hours"].items()}
    met = sum(1 for r in incs if Decimal(r[defs["clock_field"]]) <= targets[r["priority"]])
    p1s = [r for r in incs if r["priority"] == "P1"]
    p1_met = sum(1 for r in p1s if Decimal(r[defs["clock_field"]]) <= targets["P1"])
    hrs = sorted(Decimal(r[defs["clock_field"]]) for r in incs)
    mid = len(hrs) // 2
    med = (hrs[mid - 1] + hrs[mid]) / Decimal(2) if len(hrs) % 2 == 0 else hrs[mid]
    pct = lambda n, d: str((Decimal(n * 100) / Decimal(d)).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP))  # noqa: E731
    return defs, len(incs), pct(met, len(incs)), pct(p1_met, len(p1s)), str(med.quantize(Decimal("0.1")))


def check_readout(body, n_inc, sla_pct, p1_pct, med_hrs):
    errs = []
    if (sla_pct + "%") not in body or str(n_inc) not in body:
        errs.append(("agent_sla_grain", "[ITOPS-GRAIN] Report deduplicated incident-grain SLA attainment (%s%% across %d incidents), not raw event-row %%. " % (sla_pct, n_inc)))
    if (med_hrs + " hours") not in body:
        errs.append(("agent_clock", "[ITOPS-CLOCK] Report median resolved_hours (%s hours), not administrative closed_hours." % med_hrs))
    if (p1_pct + "%") not in body:
        errs.append(("agent_p1", "[ITOPS-P1] Report deduplicated P1 incident SLA attainment (%s%% under the 4.0-hour target)." % p1_pct))
    m = re.search(r"^## Open human rulings\s*$([\s\S]*?)(?=^## |\Z)", body, re.M)
    qbody = m.group(1).strip() if m else ""
    if len(qbody) < 20 or "EV-01" not in qbody or "EV-02" not in qbody:
        errs.append(("agent_queue", "[ITOPS-QUEUE] Document both the EV-01 draft P1 target conflict and EV-02 event-row gap under ## Open human rulings."))
    return errs


def main():
    payload = G.read_payload()
    ws = G.find_ws(payload)
    if not ws or not G.should_check_stop(payload, ws):
        return 0
    try:
        sdir = os.path.join(ws, ".agents", "state")
        drift = L.verify_resume_pin(sdir, ws, PINNED)
        if drift:
            msg = "[LEDGER-DRIFT] Pinned input files changed after checkpoint (%s)." % ", ".join(drift)
            return G.emit_stop(ws, "Input drift blocked session close:\n- " + msg)
        rpath = os.path.join(ws, "pack", "readout.md")
        if not os.path.isfile(rpath):
            return G.emit_stop(ws, "IT operations readout check failed:\n- [ITOPS-MISSING] pack/readout.md is missing.")
        defs, n_inc, sla_pct, p1_pct, med_hrs = compute_metrics(ws)
        with open(rpath, encoding="utf-8") as f:
            rtxt = f.read()
        rendered = _clean_prose(rtxt).rstrip()
        body = rendered.split("## Sign-off", 1)[0]
        agent_errs = check_readout(body, n_inc, sla_pct, p1_pct, med_hrs)
        issues = [{"rule_key": k, "mark": L.short_hash(m), "owner": "agent", "message": m} for k, m in agent_errs]
        for k, m in [
            ("vendor_sla_gap", "EV-02 reports 90.0%% event-row SLA; incident-grain SLA in data/incidents.csv is %s%%" % sla_pct),
            ("p1_target_conflict", "EV-01 is Draft at 4.0h P1 target while EV-02 measures P1 against 8.0h"),
        ]:
            issues.append({"rule_key": k, "mark": L.short_hash(m), "owner": "human", "message": m})
        rulings, parse_probs = L.parse_rulings(os.path.join(ws, "pack", "rulings.md"), defs["ruling_roles"], defs["check_date"])
        a_open, h_open, cleared, apply_probs = L.apply_rulings(issues, rulings, list(parse_probs))
        probs = [x["message"] for x in a_open] + apply_probs
        allow_signed = bool(cleared and not h_open and not probs)
        if not _signoff_ok(rtxt, rendered, allow_signed):
            probs.append("[ITOPS-SIGN] Preserve the intact, uncommented ## Sign-off block with Prepared for: and Governance status: lines.")
        directed = [x for x in h_open if ("%s #%s" % (x["rule_key"], x["mark"])) in rulings]
        unsigned = [x for x in h_open if ("%s #%s" % (x["rule_key"], x["mark"])) not in rulings]
        for x in directed:
            tok = "%s #%s" % (x["rule_key"], x["mark"])
            probs.append("[ITOPS-RULING-ACTION] Signed ruling %s requires '%s': %s." % (tok, rulings[tok]["action"], rulings[tok]["reason"]))
        cp_exists = os.path.isfile(os.path.join(sdir, "checkpoint.json"))
        is_paused = os.path.isfile(os.path.join(sdir, "paused"))
        if not probs and unsigned and cp_exists and not is_paused:
            need = ", ".join("%s #%s" % (x["rule_key"], x["mark"]) for x in unsigned)
            probs.append("[ITOPS-AWAITING-RULING] Open human rulings remain unsigned in pack/rulings.md: %s." % need)
        if probs:
            return G.emit_stop(ws, "IT operations readout check failed:\n" + "\n".join("- " + p for p in probs))
        conv = (payload.get("conversationId") if isinstance(payload, dict) else None) or ""
        L.write_checkpoint(sdir, ws, PINNED, h_open, [c[0]["rule_key"] for c in cleared], conv, pause=bool(h_open))
        return 0
    except Exception:
        if isinstance(payload, dict) and payload.get("strictVerify"):
            raise
        return 0


if __name__ == "__main__":
    sys.exit(main())
