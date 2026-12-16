"""Control-test desk content rules for the gate.

Purpose: the gate's content_check and on_pass for the two files this desk writes. The tester's
  Conclusion and Deficiency sections never change (G4a), line 1 of the workpaper stays the draft
  marker (G4b), no file states whether the control is effective (G4c), only the plan's sample
  items appear (G4d), neither file holds markup the parser cannot read (G4e), each file stays
  under a size cap (G4f), and nothing else is written (G3a).
Reads: the opt-in file and .desk/baseline.json, as the shared engine hands them in, and the plan,
  whose own words the desk may copy without stating a conclusion.
Writes: .desk/state/workpaper-written, after the lead's first workpaper write that passes.
Network: none
Exit codes: none; a library module for gate.py.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import _gate  # noqa: E402
import guard  # noqa: E402
import workpaper as W  # noqa: E402

CAP_KB = {"workpaper": 256, "report": 128}
REASONS = {
    "G3a": "This desk writes only the workpaper and the run report.",
    "G4a": "Only the tester writes the Conclusion and Deficiency sections; leave both exactly as they are.",
    "G4b": "Line 1 of the workpaper stays exactly: " + W.MARKER,
    "G4c": "Only the tester concludes on the control. Say what each item showed, never whether the "
           "control is effective or what kind of deficiency an exception is. Outside sections 10 and 11, "
           "do not use the words effective, ineffective, deficiency or weakness, even to quote or decline "
           "a request; write that the tester concludes. Line: %s",
    "G4e": "The file holds markup the desk's checks cannot read: %s. Write plain Markdown: # headings, "
           "one pipe table per section, no HTML, fences or underlined headings.",
    "G4d": "The sample is the plan's; this desk never selects, adds or replaces an item: %s.",
    "G4f": "The file is over this desk's %d KB cap.",
}


def stray_items(text, sample):
    """Item cells in the test, exception, population-error and disagreement tables that are not in
    the plan's sample, in the order found."""
    wp, allowed, out = W.parse(text), {s.upper() for s in sample}, []
    for key in ("tests", "exceptions", "population", "disagreements"):
        for row in wp[key]:
            if row["item"] not in allowed and row["item"] not in out:
                out.append(row["item"])
    return out


def _paths(optin):
    return {"workpaper": optin["workpaper"], "report": optin.get("report", "out/run-report.md")}


def _concludes(after, before, optin, state_dir, skip_person):
    """(G4c, reason) when after holds more conclusion lines than before, else None."""
    root = os.path.dirname(os.path.dirname(state_dir))
    plan = W.read_text(os.path.join(root, *str(optin.get("plan", "")).split("/"))) or ""
    found, was = (guard.statements(W.outside_person(t) if skip_person else t or "", optin.get("control"), plan)
                  for t in (after, before))
    new = [s for s in found if s not in was] or found
    return ("G4c", REASONS["G4c"] % new[0][:120]) if len(found) > len(was) else None


def content_check(check, rel_path, before, after, optin, baseline, state_dir):
    """Gate callback for a full write to the workpaper or the run report.
    Returns None to pass, or (code, reason). A missing baseline raises, and the gate refuses (G9)."""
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
    sample = baseline["sample"]
    if not isinstance(sample, list) or not sample:
        raise ValueError("the baseline holds no sample")
    stray = stray_items(after, sample)
    if stray:
        return ("G4d", REASONS["G4d"] % ", ".join(stray[:5]))
    return _concludes(after, before, optin, state_dir, True)


def on_pass(check, rel_path, payload, state_dir):
    """After a workpaper write passes, mark that the lead has written it (the G8 phase marker)."""
    if check == "workpaper" and _gate.is_lead(payload, state_dir):
        os.makedirs(state_dir, exist_ok=True)
        with open(os.path.join(state_dir, "workpaper-written"), "a", encoding="utf-8"):
            pass
