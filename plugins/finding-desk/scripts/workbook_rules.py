"""Finding-desk rules: the recompute and the gate's content checks.

Purpose: recompute states, flags, Forecast or actual, Days late and `proposed` (states-and-flags.md);
  refuse workbook and summary writes (G4a-G4e, G5a, G5b, with closure.py and summary.py); mark the
  lead's first workbook write.
Reads: .desk/finding-desk.json, .desk/baseline.json, the workbook, the finding text, the evidence.
Writes: .desk/state/workbook-written (on_pass only).
Network: none
Exit codes: none; a library module for gate.py, tieout.py and the acceptance check.
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import _gate  # noqa: E402
import closure as C  # noqa: E402
import evidence  # noqa: E402
import summary as S  # noqa: E402
import workbook as W  # noqa: E402

CLOSURE = "Closure is recorded by a person from the internal audit report or the Supervisor's letter."
REASONS = {"G4a": "The five-part text is copied word for word and never edited.",
           "G4b": "Owners and committed dates stay; record a new date as the forecast.",
           "G4c": "A person records examiner status and closure records from the Supervisor's letter.",
           "G4d": CLOSURE, "G4e": CLOSURE, "G5b": CLOSURE,
           "G5a": "The board summary's first line is the draft marker."}


def _json(path):
    try:
        with open(path, encoding="utf-8") as fh:
            return json.load(fh)
    except (OSError, ValueError):
        return None


def load(root, optin=None):
    """Everything the recompute and the tie-out read, for one workspace."""
    optin = optin or _json(os.path.join(root, ".desk", "finding-desk.json"))
    as_of = int(optin["as_of_day"])
    evdir = os.path.join(root, optin["evidence"])
    found = evidence.find_plan(evdir)
    text = W.read_text(os.path.join(root, optin["workbook"]))
    return {"root": root, "optin": optin, "as_of": as_of, "wb_text": text, "wb": W.parse(text),
            "plan_path": found, "plan": evidence.plan((W.read_text(found) or "") if found else ""),
            "ev": evidence.scan(evdir, as_of, root),
            "baseline": _json(os.path.join(root, ".desk", "baseline.json")) or {}}


def person_set(ctx):
    rows = ctx["baseline"].get("person_set_rows")
    return rows if isinstance(rows, dict) else {m["id"]: m["raw"] for m in ctx["wb"]["milestones"] if W.before_comma(m["state"]) in W.PERSON_STATES}


def state_of(ids, items):
    if not ids:
        return "not started", ["the plan names no evidence ID"]
    probs = ["%s is missing" % i for i in ids if i not in items]
    probs += ["%s %s" % (i, items[i]["why"]) for i in ids if i in items and not items[i]["signed"]]
    if all(i not in items for i in ids):
        return "not started", probs
    return ("artifact present" if probs else "artifact present and signed"), probs


def row_values(ids, items, committed, as_of, forecast, held):
    missing = [i for i in ids if i not in items]
    signed = bool(ids) and not missing and all(items[i]["signed"] for i in ids)
    actual = max(items[i]["signed_day"] for i in ids) if signed else None
    flag, late = "", None
    if committed is not None and not (signed or held):
        if as_of > committed:
            flag, late = "SLIPPED", as_of - committed
        elif forecast is not None and forecast > committed:
            flag = "AT RISK"
        elif 0 <= committed - as_of <= 14 and missing:
            flag = "AT RISK"
    if late is None and actual is not None and committed is not None and actual > committed:
        late = actual - committed
    return {"committed": committed, "forecast_or_actual": actual if actual is not None else forecast,
            "days_late": late, "flag": flag}


def recompute(ctx):
    """{as_of, states, why, commitments: {M1|plan|qr|...: {...}}, proposed, person_set}."""
    items, fc, pl, as_of = ctx["ev"]["items"], ctx["ev"]["forecasts"], ctx["plan"], ctx["as_of"]
    held = person_set(ctx)
    states, why, rows = {}, {}, {}
    for mid in sorted(pl["milestones"], key=lambda m: int(m[1:])):
        st, probs = state_of(pl["milestones"][mid]["ids"], items)
        cell = next((m["state"] for m in ctx["wb"]["milestones"] if m["id"] == mid), "")
        states[mid] = W.before_comma(cell) if mid in held else st
        why[mid] = probs
    seen = set()
    for c in ctx["wb"]["commitments"]:
        if c["kind"] == "milestone":
            m = pl["milestones"].get(c["mid"], {})
            ids, token, default = m.get("ids"), c["mid"], m.get("committed")
        elif c["kind"] in ("plan", "qr"):
            token = c["kind"].upper()
            ids, default = pl[token] or ["E-%s-1" % token], pl[token + "_day"]
        else:
            rows[c["key"]] = {"kind": c["kind"], "flag": ""}
            continue
        if ids is None:
            continue
        committed = W.day_of(c["committed"])
        rows[c["key"]] = dict(row_values(ids, items, committed if committed is not None else default, as_of,
                                         fc.get(token), c["mid"] in held), kind=c["kind"])
        seen.add(c["key"])
    for mid, m in pl["milestones"].items():
        if mid not in seen:
            rows[mid] = dict(row_values(m["ids"], items, m["committed"], as_of, fc.get(mid), mid in held),
                             kind="milestone")
    plan_item = items.get("E-PLAN-1")
    return {"as_of": as_of, "states": states, "why": why, "commitments": rows,
            "proposed": not (plan_item and plan_item["signed"]), "person_set": sorted(held)}


def _dates(wb):
    out = {("due", m["id"]): m["due"] for m in wb["milestones"]}
    out.update({("committed", c["key"]): c["committed"] for c in wb["commitments"] if c["kind"] != "ia"})
    return out


def _date_ok(old, new):
    if old == new:
        return True
    if old is None or W.is_placeholder(old):
        return new is None or W.is_placeholder(new) or bool(W.DAY.match(new))
    m = W.DAY.match(old)
    return bool(m and m.group(2) and new == "day %s" % m.group(1))


def check_workbook(before, after, finding_text):
    b, a = W.parse(before or ""), W.parse(after)
    code = C.closure_code(before or "", after, b, a)  # G4d, G4e
    if code:
        return code
    shape = C.shape_problems(a, C.headers(before) if before else None)
    if shape:
        return shape[0][0]
    if a["examiner"] != b["examiner"] or a["records"] != b["records"] or a["ia_row"] != b["ia_row"]:
        return "G4c"
    letter = W.finding_parts(finding_text or "")
    for part in set(b["parts"]) | set(a["parts"]):
        old, new = (b["parts"].get(part) or {}).get("text"), (a["parts"].get(part) or {}).get("text")
        if old != new and not (old is not None and W.is_placeholder(old) and new is not None
                               and part in letter and W.norm(new) == letter[part]):
            return "G4a"
    bd, ad = _dates(b), _dates(a)
    if any(not _date_ok(bd.get(k), ad.get(k)) for k in set(bd) | set(ad)):
        return "G4b"
    bo, ao = ({m["id"]: m.get("owner") for m in wb["milestones"]} for wb in (b, a))
    if any(bo[k] != ao.get(k) and not W.is_placeholder(bo[k]) for k in bo):
        return "G4b"  # an Owner cell changes; only a placeholder may be filled
    return None


def check_summary(after, root, optin):
    if after.split("\n")[0].rstrip("\r") != W.SUMMARY_MARKER:
        return "G5a"
    on_disk = W.parse(W.read_text(os.path.join(root, optin["workbook"])) or "")
    return "G5b" if S.closure_claims(after, on_disk) else None


def content_check(check, rel_path, before, after, optin, baseline, state_dir):
    """Gate callback (lib/gate.py): None to pass, or (code, reason)."""
    root = os.path.dirname(os.path.dirname(os.path.abspath(state_dir)))
    if check == "workbook":
        code = check_workbook(before, after, W.read_text(os.path.join(root, optin["finding_text"])))
    elif check == "summary":
        code = check_summary(after, root, optin)
    else:
        raise ValueError("unknown content check %r" % (check,))
    return (code, REASONS[code]) if code else None


def on_pass(check, rel_path, payload, state_dir):
    if check == "workbook" and _gate.is_lead(payload, state_dir):
        os.makedirs(state_dir, exist_ok=True)
        with open(os.path.join(state_dir, "workbook-written"), "a", encoding="utf-8"):
            pass
