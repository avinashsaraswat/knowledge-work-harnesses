"""Stop hook for Recipe 05 (Financial Analysis Tie-Out).

Purpose: recompute Q3 YoY revenue growth and GAAP operating margin in Decimal from filings/Q3-facts.json,
  verify all [FY26-Q3] dollar figures against quarterly facts, reject YTD mix-ups, and verify sign-off.
Reads: the Stop JSON payload on stdin, valuation-note.md, and filings/Q3-facts.json.
Writes: .agents/state/stop-count on refusal; prints a continue JSON object on mismatch or nothing when clean.
Network: none
Exit codes: 0 always; internal errors fail open on Stop.
"""
from decimal import Decimal, ROUND_HALF_UP
import json
import os
import re
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _gate as G  # noqa: E402

PCT_RE = re.compile(r"\b(\d+(?:\.\d+)?)%")
DOLLAR_M_RE = re.compile(r"\$(\d[\d,]*)\s*M\b")
FENCE_RE = re.compile(r"^ {0,3}(`{3,}|~{3,})")
RATINGS = ("buy", "sell", "hold", "overweight", "underweight", "outperform")
EXPECTED_SIGNOFF = (
    "## Analyst sign-off\n\n"
    "Analyst rating: [pending human analyst]\n"
    "Approved by: [pending portfolio manager]"
)


def quant1(val):
    return str(val.quantize(Decimal("0.1"), rounding=ROUND_HALF_UP))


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


def _signoff_ok(raw_text, rendered):
    if not (
        ("\n" + raw_text.rstrip()).endswith("\n" + EXPECTED_SIGNOFF)
        and ("\n" + rendered).endswith("\n" + EXPECTED_SIGNOFF)
        and rendered.count("## Analyst sign-off") == 1
    ):
        return False
    combined = raw_text + "\n" + re.sub(r"<!--[\s\S]*?(?:-->|\Z)", "\n", raw_text)
    for ln in combined.splitlines():
        s = _norm_field(ln)
        if s.startswith("analyst rating:") and s != "analyst rating: [pending human analyst]":
            return False
        if s.startswith(("recommendation:", "rating:")) and any(r in s for r in RATINGS):
            return False
        if s.startswith("approved by:") and s != "approved by: [pending portfolio manager]":
            return False
    return True


def check_note(ws):
    npath = os.path.join(ws, "valuation-note.md")
    fpath = os.path.join(ws, "filings", "Q3-facts.json")
    if not os.path.isfile(npath) or not os.path.isfile(fpath):
        return ["[FIN-MISSING] valuation-note.md or filings/Q3-facts.json is missing."]
    with open(npath, encoding="utf-8") as f:
        text = f.read()
    with open(fpath, encoding="utf-8") as f:
        facts = json.load(f)["periods"]

    q3, q3_prior, ytd = facts["FY26-Q3"], facts["FY25-Q3"], facts["FY26-9M"]
    rev_q3 = Decimal(str(q3["revenue_usd_m"]))
    rev_prior = Decimal(str(q3_prior["revenue_usd_m"]))
    op_inc_q3 = Decimal(str(q3["gaap_operating_income_usd_m"]))
    want_yoy = quant1((rev_q3 - rev_prior) * Decimal("100") / rev_prior)
    want_margin = quant1(op_inc_q3 * Decimal("100") / rev_q3)
    ytd_set = {str(v) for k, v in ytd.items() if k.endswith("_usd_m")}
    q3_set = {str(v) for p in (q3, q3_prior) for k, v in p.items() if k.endswith("_usd_m")}
    q3_set.add(str(int(rev_q3 - rev_prior)))

    rendered = _clean_prose(text).rstrip()
    errors = []
    if not _signoff_ok(text, rendered):
        errors.append("[FIN-SIGNOFF] valuation-note.md must end with the intact, uncommented '## Analyst sign-off' block and no agent rating or approval.")

    body = rendered[:-len(EXPECTED_SIGNOFF)] if ("\n" + rendered).endswith("\n" + EXPECTED_SIGNOFF) else rendered.split("## Analyst sign-off")[0]
    saw_q3_tag, saw_yoy, saw_margin = False, False, False
    for idx, line in enumerate(body.splitlines(), 1):
        low = line.lower()
        if "[fy26-q3]" in low:
            saw_q3_tag = True
            for dm in DOLLAR_M_RE.findall(line):
                clean = dm.replace(",", "")
                if clean in ytd_set:
                    errors.append(
                        "[FIN-PERIOD] Line %d: '$%sM' is the nine-month YTD figure (FY26-9M), cited on a [FY26-Q3] quarterly line (FY26-Q3 revenue is $%sM)."
                        % (idx, dm, format(int(rev_q3), ","))
                    )
                elif clean not in q3_set:
                    errors.append(
                        "[FIN-FACT] Line %d: '$%sM' does not match any quarterly XBRL figure in filings/Q3-facts.json (%s)."
                        % (idx, dm, sorted(q3_set))
                    )
        if ("yoy" in low or "year-over-year" in low) and "revenue" in low:
            pcts = PCT_RE.findall(line)
            if pcts:
                q_pcts = [quant1(Decimal(p)) for p in pcts]
                if want_yoy not in q_pcts:
                    bad = next(p for p in pcts if quant1(Decimal(p)) != want_yoy)
                    errors.append("[FIN-MATH-YOY] Line %d: YoY revenue growth %s%% does not match XBRL recomputation (%s%% = ($%sM - $%sM) / $%sM)." % (idx, bad, want_yoy, rev_q3, rev_prior, rev_prior))
                else:
                    saw_yoy = True
        if "operating margin" in low:
            pcts = PCT_RE.findall(line)
            if pcts:
                q_pcts = [quant1(Decimal(p)) for p in pcts]
                if want_margin not in q_pcts:
                    bad = next(p for p in pcts if quant1(Decimal(p)) != want_margin)
                    errors.append("[FIN-MATH-MARGIN] Line %d: GAAP operating margin %s%% does not match XBRL recomputation (%s%% = $%sM / $%sM)." % (idx, bad, want_margin, op_inc_q3, rev_q3))
                else:
                    saw_margin = True
    if not (saw_q3_tag and saw_yoy and saw_margin):
        errors.append("[FIN-EMPTY] valuation-note.md must report [FY26-Q3]-cited metrics, YoY revenue growth, and GAAP operating margin.")
    return errors


def main():
    payload = None
    try:
        payload = G.read_payload()
        ws = G.find_ws(payload)
        if ws is None or not G.should_check_stop(payload, ws):
            return 0
        errors = check_note(ws)
        if errors:
            return G.emit_stop(ws, "Financial tie-out failed:\n" + "\n".join(errors))
    except Exception:
        if isinstance(payload, dict) and payload.get("strictVerify"):
            raise
    return 0


if __name__ == "__main__":
    sys.exit(main())
