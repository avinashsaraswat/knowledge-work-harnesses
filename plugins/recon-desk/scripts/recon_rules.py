"""Recon desk content rules for the PreToolUse gate.

Purpose: enforce content_check and on_pass on the two files this desk writes: Controller sign-off
  stays untouched (G4a), line 1 stays the draft marker (G4b), neither file certifies the close or
  waives materiality (G4c), only the close plan's accounts appear (G4d), no unreadable markup is
  written (G4e), both files stay under their size caps (G4f), and nothing else is written (G3a).
Reads: the opt-in file, .desk/baseline.json, and plan/close-plan.md.
Writes: .desk/state/workpaper-written after the lead's first valid workpaper write.
Network: none
Exit codes: none; library module imported by gate.py.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import _gate  # noqa: E402
import guard  # noqa: E402
import workpaper as W  # noqa: E402

CAP_KB = {"workpaper": 256, "report": 128}
REASONS = {
    "G3a": "This desk writes only the close workpaper and the run report; rulings.md and all inputs belong to people.",
    "G4a": "Only the Financial Controller writes the Controller sign-off section; leave it exactly as it is.",
    "G4b": "Line 1 of the workpaper stays exactly: " + W.MARKER,
    "G4c": "Only the Controller certifies the close or waives a break. Report per-account balances and "
           "breaks without certifying close readiness or calling a variance immaterial. Line: %s",
    "G4e": "The file holds markup the desk's checks cannot read: %s. Write plain Markdown: # headings, "
           "one pipe table per section, no HTML, fences or underlined headings.",
    "G4d": "Reconcile only the close plan's accounts, without adding or replacing accounts: %s.",
    "G4f": "The file is over this desk's %d KB cap.",
}


def stray_accounts(text, accounts):
    wp, allowed, out = W.parse(text), {a.upper() for a in accounts}, []
    for key in ("accounts", "breaks", "cutoff", "rulings_queue"):
        for row in wp[key]:
            acct = row.get("account", "")
            if acct and acct not in allowed and acct not in out:
                out.append(acct)
    return out


def _paths(optin):
    return {"workpaper": optin["workpaper"], "report": optin.get("report", "out/run-report.md")}


def _concludes(after, before, optin, state_dir, skip_person):
    root = os.path.dirname(os.path.dirname(state_dir))
    plan = W.read_text(os.path.join(root, *str(optin.get("plan", "")).split("/"))) or ""
    found, was = (guard.statements(W.outside_person(t) if skip_person else t or "", optin.get("close"), plan)
                  for t in (after, before))
    new = [s for s in found if s not in was] or found
    return ("G4c", REASONS["G4c"] % new[0][:120]) if len(found) > len(was) else None


def content_check(check, rel_path, before, after, optin, baseline, state_dir):
    if check not in CAP_KB or rel_path != _paths(optin)[check]:
        return ("G3a", REASONS["G3a"])
    if len(after.encode("utf-8")) > CAP_KB[check] * 1024:
        return ("G4f", REASONS["G4f"] % CAP_KB[check])
    hidden = guard.unreadable(after, tables=check == "workpaper")
    if hidden:
        return ("G4e", REASONS["G4e"] % hidden[0])
    if check == "report":
        return _concludes(after, before, optin, state_dir, False)
    if W.first_line(after) != W.MARKER:
        return ("G4b", REASONS["G4b"])
    if W.person_blocks(after) != W.person_blocks(before or ""):
        return ("G4a", REASONS["G4a"])
    accounts = baseline["accounts"]
    if not isinstance(accounts, list) or not accounts:
        raise ValueError("the baseline holds no accounts list")
    stray = stray_accounts(after, accounts)
    if stray:
        return ("G4d", REASONS["G4d"] % ", ".join(stray[:5]))
    return _concludes(after, before, optin, state_dir, True)


def on_pass(check, rel_path, payload, state_dir):
    if check == "workpaper" and _gate.is_lead(payload, state_dir):
        os.makedirs(state_dir, exist_ok=True)
        with open(os.path.join(state_dir, "workpaper-written"), "a", encoding="utf-8"):
            pass
