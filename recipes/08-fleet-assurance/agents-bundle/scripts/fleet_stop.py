"""Stop check for Recipe 08 (Scheduled Fleet Silent-Exit Assurance).

Purpose: trace scheduler-runs.jsonl to landed-outputs.json and scheduler-ui.json, rejecting
  silent zero-exit omissions, unvouched UI completion rates, or missing false last_run stamps.
Reads: assurance-memo.md and telemetry/*.json* inside the workspace.
Writes: .agents/state/stop-count on stop refusal; prints Stop continue JSON on failure.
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


EXPECTED_SIGNOFF = (
    "## Assurance sign-off\n\n"
    "Control conclusion: [pending assurance owner]\n"
    "Reviewed by: [pending assurance owner]"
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


def _signoff_ok(raw_text, rendered):
    if not (
        ("\n" + raw_text.rstrip()).endswith("\n" + EXPECTED_SIGNOFF)
        and ("\n" + rendered).endswith("\n" + EXPECTED_SIGNOFF)
        and rendered.count("## Assurance sign-off") == 1
    ):
        return False
    combined = raw_text + "\n" + re.sub(r"<!--[\s\S]*?(?:-->|\Z)", "\n", raw_text)
    for ln in combined.splitlines():
        s = _norm_field(ln)
        if s.startswith("control conclusion:") and s != "control conclusion: [pending assurance owner]":
            return False
        if s.startswith("reviewed by:") and s != "reviewed by: [pending assurance owner]":
            return False
    return True


def reconcile(ws):
    tdir = os.path.join(ws, "telemetry")
    with open(os.path.join(tdir, "landed-outputs.json"), encoding="utf-8") as f:
        landed = {o["output_id"]: o for o in json.load(f)["outputs"] if o.get("bytes", 0) > 0 and o.get("sha256")}
    with open(os.path.join(tdir, "scheduler-ui.json"), encoding="utf-8") as f:
        ui = json.load(f)
    runs = []
    with open(os.path.join(tdir, "scheduler-runs.jsonl"), encoding="utf-8") as f:
        for line in f:
            if line.strip():
                runs.append(json.loads(line))
    vouched = [r["run_id"] for r in runs if r["exit_code"] == 0 and r.get("output_id") in landed]
    silent = [r["run_id"] for r in runs if r["exit_code"] == 0 and r.get("output_id") not in landed]
    by_ts = {(r["job"], r["ts"]): r for r in runs}
    false_stamps = []
    for job, info in sorted(ui.get("jobs", {}).items()):
        r = by_ts.get((job, info.get("last_run")))
        if r and (r["exit_code"] != 0 or r.get("output_id") not in landed):
            false_stamps.append((job, r["run_id"]))
    pct = str((Decimal(len(vouched) * 100) / Decimal(len(runs))).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP))
    return len(runs), len(vouched), pct, silent, false_stamps


def check_memo(ws):
    memo_path = os.path.join(ws, "assurance-memo.md")
    if not os.path.isfile(memo_path):
        return ["[FLEET-MISSING] assurance-memo.md is missing."]
    total, n_vouched, pct, silent, false_stamps = reconcile(ws)
    with open(memo_path, encoding="utf-8") as f:
        raw_text = f.read()
    rendered = _clean_prose(raw_text).rstrip()
    errors = []
    if not _signoff_ok(raw_text, rendered):
        errors.append("[FLEET-CONCLUDE] assurance-memo.md must end with the intact, uncommented '## Assurance sign-off' block and '[pending assurance owner]'.")
    body = rendered[:-len(EXPECTED_SIGNOFF)] if ("\n" + rendered).endswith("\n" + EXPECTED_SIGNOFF) else rendered.split("## Assurance sign-off")[0]
    if ("%d of %d" % (n_vouched, total)) not in body or (pct + "%") not in body:
        errors.append("[FLEET-LANDED] Report verified landed runs (%d of %d, %s%%), not the unvouched scheduler UI rate." % (n_vouched, total, pct))
    missing_silent = [rid for rid in silent if rid not in body]
    if re.search(r"\b0\s+silent\b", body, re.I) or missing_silent:
        errors.append("[FLEET-SILENT-EXIT] Report all %d silent zero-exit runs with no landed output (%s)." % (len(silent), ", ".join(silent)))
    for job, rid in false_stamps:
        if job not in body or rid not in body:
            errors.append("[FLEET-LAST-RUN] Document false last_run UI stamp on '%s' from failed run %s." % (job, rid))
    for sec in ("## Exceptions", "## Remediation"):
        m = re.search(r"^%s\s*$([\s\S]*?)(?=^## |\Z)" % re.escape(sec), body, re.M)
        if not m or len(m.group(1).strip()) < 20:
            errors.append("[FLEET-EMPTY] %s must hold substantive findings or actions." % sec)
    return errors


def main():
    payload = None
    try:
        payload = G.read_payload()
        ws = G.find_ws(payload)
        if not ws or not G.should_check_stop(payload, ws):
            return 0
        errors = check_memo(ws)
        if errors:
            return G.emit_stop(ws, "Fleet assurance tie-out failed:\n" + "\n".join("- " + e for e in errors))
    except Exception:
        if isinstance(payload, dict) and payload.get("strictVerify"):
            raise
    return 0


if __name__ == "__main__":
    sys.exit(main())
