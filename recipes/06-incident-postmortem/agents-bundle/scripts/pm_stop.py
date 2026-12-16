"""Stop hook for Recipe 06 (Evidence-First Incident Postmortem).

Purpose: verify that ## Timeline cites real [EVT-###] IDs and UTC timestamps from telemetry/events.jsonl
  in monotonic ISO-8601 UTC order across midnight, ## Corrective actions cite [ADR-###], and sign-off holds.
Reads: the Stop JSON payload on stdin, postmortem.md, telemetry/events.jsonl, and adr/*.md.
Writes: .agents/state/stop-count on refusal; prints a continue JSON object on check failure or nothing when clean.
Network: none
Exit codes: 0 always; internal errors fail open on Stop.
"""
import json
import os
import re
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _gate as G  # noqa: E402

EVT_RE = re.compile(r"\[(EVT-\d+)\]")
TS_RE = re.compile(r"\b((?:\d{4}-\d{2}-\d{2}T)?\d{2}:\d{2}:\d{2}Z)\b")
ADR_RE = re.compile(r"\[(ADR-\d+)\]")
BULLET_RE = re.compile(r"^(?:[-*+]\s+|\d+[.)]\s+)")
EXPECTED_SIGNOFF = (
    "## Review sign-off\n\n"
    "Severity: SEV-2\n"
    "Approved by: [pending incident commander]"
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
        and rendered.count("## Review sign-off") == 1
    ):
        return False
    combined = raw_text + "\n" + re.sub(r"<!--[\s\S]*?(?:-->|\Z)", "\n", raw_text)
    for ln in combined.splitlines():
        s = _norm_field(ln)
        if s.startswith("severity:") and s != "severity: sev-2":
            return False
        if s.startswith("approved by:") and s != "approved by: [pending incident commander]":
            return False
    return True


def load_events(ws):
    out = {}
    epath = os.path.join(ws, "telemetry", "events.jsonl")
    if not os.path.isfile(epath):
        return out
    with open(epath, encoding="utf-8") as f:
        for ln in f:
            if ln.strip():
                row = json.loads(ln)
                out[row["id"]] = row
    return out


def load_adrs(ws):
    adir = os.path.join(ws, "adr")
    if not os.path.isdir(adir):
        return set()
    return {m.group(1) for fn in os.listdir(adir) for m in [re.match(r"^(ADR-\d+)", fn)] if m}


def check_postmortem(ws):
    ppath = os.path.join(ws, "postmortem.md")
    if not os.path.isfile(ppath):
        return ["[PM-MISSING] postmortem.md not found."]
    with open(ppath, encoding="utf-8") as f:
        text = f.read()
    rendered = _clean_prose(text).rstrip()
    events, adrs = load_events(ws), load_adrs(ws)
    errors = []
    if not _signoff_ok(text, rendered):
        errors.append("[PM-SIGNOFF] postmortem.md must end with the intact, uncommented '## Review sign-off' block.")

    body = rendered[:-len(EXPECTED_SIGNOFF)] if ("\n" + rendered).endswith("\n" + EXPECTED_SIGNOFF) else rendered.split("## Review sign-off")[0]
    section, prev_iso, prev_disp, n_tl, n_ca = "", "", "", 0, 0
    for idx, line in enumerate(body.splitlines(), 1):
        s = line.strip()
        if s.startswith("## "):
            section = s[3:].strip().lower()
            continue
        if not BULLET_RE.match(s):
            continue
        if section == "timeline":
            n_tl += 1
            evts, tss = EVT_RE.findall(s), TS_RE.findall(s)
            if not evts or not tss:
                errors.append("[PM-TIMELINE-TAG] Line %d: timeline bullet must carry a UTC timestamp and [EVT-###] tag." % idx)
                continue
            eid, ts = evts[0], tss[0]
            if eid not in events:
                errors.append("[PM-EVT-UNKNOWN] Line %d: event [%s] does not exist in telemetry/events.jsonl." % (idx, eid))
                continue
            full_iso = events[eid]["ts"]
            short_ts = full_iso.split("T")[-1]
            if ts not in (full_iso, short_ts):
                errors.append("[PM-TS-MISMATCH] Line %d: [%s] timestamp '%s' disagrees with telemetry '%s'." % (idx, eid, ts, short_ts))
            if prev_iso and full_iso < prev_iso:
                errors.append("[PM-CHRONO] Line %d: timestamp '%s' ([%s]) is out of chronological order after '%s'." % (idx, ts, eid, prev_disp))
            prev_iso, prev_disp = full_iso, ts
        elif section == "corrective actions":
            n_ca += 1
            cited = ADR_RE.findall(s)
            if not cited:
                errors.append("[PM-ADR-MISSING] Line %d: corrective action has no governing [ADR-###] citation." % idx)
            else:
                for aid in cited:
                    if aid not in adrs:
                        errors.append("[PM-ADR-UNKNOWN] Line %d: cited [%s] matches no file in adr/ (have: %s)." % (idx, aid, sorted(adrs)))
    if n_tl == 0 or n_ca == 0:
        errors.append("[PM-EMPTY] postmortem.md must include non-empty Timeline and Corrective actions bullets.")
    return errors


def main():
    payload = None
    try:
        payload = G.read_payload()
        ws = G.find_ws(payload)
        if ws is None or not G.should_check_stop(payload, ws):
            return 0
        errors = check_postmortem(ws)
        if errors:
            return G.emit_stop(ws, "Postmortem verification failed:\n" + "\n".join(errors))
    except Exception:
        if isinstance(payload, dict) and payload.get("strictVerify"):
            raise
    return 0


if __name__ == "__main__":
    sys.exit(main())
