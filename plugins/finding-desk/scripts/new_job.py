"""Open a finding job in a workspace. A person runs this; no hook or agent does.

Purpose: write the desk's opt-in file and baseline so the hooks act in this workspace, empty the
  desk's state folder, and copy the workbook template if the workspace has no workbook yet.
Reads: the workspace tree (names and sizes for the guard, then the sha256 manifest),
  finding/<id>.md, the workbook, and ../skills/work-a-finding/references/TEMPLATE.md.
Writes: <ws>/.desk/finding-desk.json, <ws>/.desk/baseline.json, an empty <ws>/.desk/state/, and
  <ws>/workbook/<id>.md only when it is absent. Nothing outside the workspace.
Network: none
Exit codes: 0 opened; 1 refused (no finding text, or a path outside the workspace); 2 bad usage, or
  a workspace that is the home folder, the filesystem root, or over 2,000 files or 50 MB.
Usage: python3 new_job.py --finding MRA-CMP-01 --as-of-day 80 [--summary] [--ws <workspace>]
  Without --ws the workspace is the folder that holds .agents/plugins/finding-desk/, else the cwd.
"""
import argparse
import hashlib
import json
import os
import re
import shutil
import sys

sys.dont_write_bytecode = True  # -I does not stop .pyc files; the workspace must stay unchanged
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import workbook as W  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
TEMPLATE = os.path.join(HERE, "..", "skills", "work-a-finding", "references", "TEMPLATE.md")

MAX_FILES, MAX_BYTES = 2000, 50000000  # past either, the folder was not made for one job


def same_folder(a, b):
    """True when a and b are one folder, compared by identity: a case variant of the name on a
    case-insensitive volume, or another path to the same folder, is that folder."""
    try:
        return os.path.samefile(a, b)
    except (OSError, ValueError):  # either path missing or unreadable: not the same folder
        return False


def too_broad(root):
    """Why the workspace is refused, in one line: the home folder, the filesystem root, or more than
    2,000 files or 50 MB in its tree, hidden folders included. None when it may be opened. It reads
    names and sizes only, and stops at the first limit it passes."""
    real = os.path.realpath(root)
    if same_folder(real, os.path.expanduser("~")):
        return "%s is the home folder" % real
    if os.path.dirname(real) == real or same_folder(real, os.sep):
        return "%s is the filesystem root" % real
    files = size = 0
    for top, _, names in os.walk(real):
        for name in names:
            files += 1
            try:
                size += os.lstat(os.path.join(top, name)).st_size
            except OSError:
                pass
            if files > MAX_FILES or size > MAX_BYTES:
                return "%s holds more than %s" % (real, "2,000 files" if files > MAX_FILES else "50 MB")
    return None


def default_ws():
    """The workspace this plugin is installed in, else the current folder."""
    plugins = os.path.dirname(os.path.dirname(HERE))
    if plugins.endswith(os.sep + os.path.join(".agents", "plugins")):
        return os.path.dirname(os.path.dirname(plugins))
    return os.getcwd()


def manifest(root):
    """sha256 of every workspace file outside .git/ and .desk/, keyed by POSIX relative path."""
    out = {}
    for top, dirs, names in os.walk(root):
        rel_top = os.path.relpath(top, root)
        if rel_top == ".":
            dirs[:] = sorted(d for d in dirs if d not in (".git", ".desk"))
        else:
            dirs.sort()
        for n in sorted(names):
            path = os.path.join(top, n)
            if os.path.isfile(path) and not os.path.islink(path):
                with open(path, "rb") as fh:
                    digest = hashlib.sha256(fh.read()).hexdigest()
                out[os.path.relpath(path, root).replace(os.sep, "/")] = digest
    return out


def snapshot_rows(text):
    """The workbook rows a person or the Supervisor owns, as the baseline records them."""
    wb = W.parse(text)
    return {"parts": {k: v["raw"] for k, v in wb["parts"].items()},
            "due": {m["id"]: m["due"] for m in wb["milestones"] if m["id"]},
            "committed": {c["key"]: c["committed"] for c in wb["commitments"]},
            "examiner": wb["examiner"], "records": wb["records"],
            "ia_validation_row": next((c["raw"] for c in wb["commitments"] if c["kind"] == "ia"), None),
            "person_set_rows": {m["id"]: m["raw"] for m in wb["milestones"]
                                if m["id"] and W.before_comma(m["state"]) in W.PERSON_STATES}}


def empty_state(state):
    if os.path.isdir(state):
        for name in os.listdir(state):
            path = os.path.join(state, name)
            if os.path.isdir(path) and not os.path.islink(path):
                shutil.rmtree(path)
            else:
                os.remove(path)
    os.makedirs(state, exist_ok=True)


def main(argv):
    ap = argparse.ArgumentParser(prog="new_job.py", description="Open a finding job in a workspace.")
    ap.add_argument("--finding", required=True, help="the finding's identifier, for example MRA-CMP-01")
    ap.add_argument("--as-of-day", required=True, type=int, help="the day the update is as of")
    ap.add_argument("--summary", action="store_true", help="the run must also draft the board summary")
    ap.add_argument("--ws", default=None, help="the workspace root (default: the one this plugin is installed in)")
    args = ap.parse_args(argv)
    if not re.match(r"^[A-Z0-9][A-Z0-9-]{0,63}$", args.finding) or args.as_of_day < 0:
        sys.stderr.write("new_job.py: --finding takes A-Z, 0-9 and hyphens; --as-of-day is 0 or more\n")
        return 2
    root = os.path.abspath(args.ws or default_ws())
    why = too_broad(root)  # before any file is opened or written
    if why:
        sys.stderr.write("new_job.py: refused: %s; open the job in a folder made for it\n" % why)
        return 2
    optin = {"desk": "finding-desk", "finding": args.finding, "finding_text": "finding/%s.md" % args.finding,
             "workbook": "workbook/%s.md" % args.finding, "evidence": "evidence/%s" % args.finding,
             "as_of_day": args.as_of_day, "summary_day": "%03d" % args.as_of_day, "summary_required": bool(args.summary)}
    if not os.path.isfile(os.path.join(root, optin["finding_text"])):
        sys.stderr.write("new_job.py: refused: %s is not in the workspace %s; run it from the workspace root "
                         "or pass --ws\n" % (optin["finding_text"], root))
        return 1
    if os.path.islink(os.path.join(root, ".desk")) or os.path.islink(os.path.join(root, "workbook")):
        sys.stderr.write("new_job.py: refused: .desk or workbook is a link that may lead outside the workspace\n")
        return 1
    desk, wb_path = os.path.join(root, ".desk"), os.path.join(root, "workbook", args.finding + ".md")
    os.makedirs(desk, exist_ok=True)
    empty_state(os.path.join(desk, "state"))
    copied = not os.path.exists(wb_path)
    if copied:
        os.makedirs(os.path.dirname(wb_path), exist_ok=True)
        shutil.copyfile(TEMPLATE, wb_path)
    with open(os.path.join(desk, "finding-desk.json"), "w", encoding="utf-8") as fh:
        fh.write(json.dumps(optin) + "\n")
    baseline = {"schema": 1, "finding": args.finding, "as_of_day": args.as_of_day, "manifest": manifest(root)}
    baseline.update(snapshot_rows(W.read_text(wb_path) or ""))
    with open(os.path.join(desk, "baseline.json"), "w", encoding="utf-8") as fh:
        fh.write(json.dumps(baseline, indent=1, sort_keys=True) + "\n")
    print("Opened %s as of day %d%s. Workbook: %s%s." % (
        args.finding, args.as_of_day, ", board summary required" if args.summary else "",
        optin["workbook"], " (copied from the template)" if copied else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
