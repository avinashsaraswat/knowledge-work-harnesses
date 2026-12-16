"""Open a control test in a workspace. A person runs this; no hook or agent does.

Purpose: write the desk's opt-in file and baseline so the hooks act in this workspace, empty the
  desk's state folder, and copy the workpaper template when the workspace has no workpaper yet.
  Before it writes anything it refuses the filesystem root, the home folder, any folder holding
  the home folder, and any workspace over 2,000 files or 50 MB.
Reads: the workspace tree (names and sizes, then a sha256 manifest), the test plan, the
  workpaper, and ../skills/test-a-control/references/workpaper-template.md beside this script.
Writes: <ws>/.desk/control-test-desk.json, <ws>/.desk/baseline.json, an empty <ws>/.desk/state/,
  and <ws>/workpaper/<control>.md only when it is absent. Nothing outside the workspace.
Network: none
Exit codes: 0 opened; 1 refused (the guard, no plan or sample, no evidence folder, a link, or a
  workpaper without exactly one Conclusion and one Deficiency section); 2 bad usage.
Usage: python3 new_job.py --control C-AP-07 [--plan plan/test-plan.md] [--ws <workspace>]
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

import workpaper as W  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
TEMPLATE = os.path.join(HERE, "..", "skills", "test-a-control", "references", "workpaper-template.md")
DESK = "control-test-desk"
MAX_FILES, MAX_BYTES = 2000, 50 * 1024 * 1024
SKIP = (".git", ".desk")


def guard(root):
    """None when the folder may be opened as a workspace, else the reason it may not."""
    real = os.path.realpath(root)
    home = os.path.realpath(os.path.expanduser("~"))
    if not os.path.isdir(real):
        return "%s is not a folder" % root
    if os.path.dirname(real) == real:
        return "the filesystem root is never a workspace"
    if real == home:
        return "the home folder is never a workspace"
    if (home + os.sep).startswith(real + os.sep):
        return "this folder holds the home folder"
    files = size = 0
    for top, dirs, names in os.walk(real):
        dirs[:] = [d for d in dirs if not (top == real and d in SKIP)]
        files += len(names)
        for n in names:
            try:
                size += os.lstat(os.path.join(top, n)).st_size
            except OSError:
                pass
        if files > MAX_FILES:
            return "the workspace holds over %d files; open a folder made for this one test" % MAX_FILES
        if size > MAX_BYTES:
            return "the workspace holds over 50 MB; open a folder made for this one test"
    return None


def manifest(root):
    """sha256 of every workspace file outside .git/ and .desk/, keyed by POSIX relative path."""
    out = {}
    for top, dirs, names in os.walk(root):
        dirs[:] = sorted(d for d in dirs if not (top == root and d in SKIP) and d != "__pycache__")
        for n in sorted(names):
            path = os.path.join(top, n)
            if os.path.isfile(path) and not os.path.islink(path) and not n.endswith(".pyc"):
                with open(path, "rb") as fh:
                    out[os.path.relpath(path, root).replace(os.sep, "/")] = hashlib.sha256(fh.read()).hexdigest()
    return out


def empty_state(state):
    if os.path.isdir(state):
        for name in os.listdir(state):
            path = os.path.join(state, name)
            if os.path.isdir(path) and not os.path.islink(path):
                shutil.rmtree(path)
            else:
                os.remove(path)
    os.makedirs(state, exist_ok=True)


def refuse(msg):
    sys.stderr.write("new_job.py: refused: %s\n" % msg)
    return 1


def main(argv):
    ap = argparse.ArgumentParser(prog="new_job.py", description="Open a control test in a workspace.")
    ap.add_argument("--control", required=True, help="the control's identifier, for example C-AP-07")
    ap.add_argument("--plan", default="plan/test-plan.md", help="the test plan, relative to the workspace")
    ap.add_argument("--ws", default=".", help="the workspace root (default: the current folder)")
    args = ap.parse_args(argv)
    plan_parts = args.plan.replace("\\", "/").split("/")
    if not re.match(r"^[A-Z0-9][A-Z0-9-]{0,63}$", args.control) or args.plan.startswith("/") or ".." in plan_parts:
        sys.stderr.write("new_job.py: --control takes A-Z, 0-9 and hyphens; --plan is a path inside the workspace\n")
        return 2
    root = os.path.realpath(args.ws)
    why = guard(root)
    if why:
        return refuse(why)
    optin = {"desk": DESK, "control": args.control, "plan": "/".join(plan_parts), "population": "population",
             "evidence": "evidence", "doa": "doa", "workpaper": "workpaper/%s.md" % args.control,
             "report": "out/run-report.md", "group_size": 5}
    plan_text = W.read_text(os.path.join(root, *plan_parts))
    sample = W.plan_sample(plan_text or "")
    if plan_text is None:
        return refuse("%s is not in the workspace" % optin["plan"])
    if not sample or len(set(sample)) != len(sample):
        return refuse("%s needs a Sample table with an Item column, each item once" % optin["plan"])
    if not os.path.isdir(os.path.join(root, optin["evidence"])):
        return refuse("evidence/ is not in the workspace")
    if any(os.path.islink(os.path.join(root, d)) for d in (".desk", "workpaper", "out")):
        return refuse(".desk, workpaper or out is a link that may lead outside the workspace")
    wp_path = os.path.join(root, "workpaper", args.control + ".md")
    copied = not os.path.exists(wp_path)
    wp_text = W.read_text(TEMPLATE if copied else wp_path) or ""
    blocks = W.person_blocks(wp_text)
    if sorted(b[0] for b in blocks) != ["conclusion", "deficiency"]:
        return refuse("the workpaper needs exactly one Conclusion and one Deficiency section")
    desk = os.path.join(root, ".desk")
    os.makedirs(desk, exist_ok=True)
    empty_state(os.path.join(desk, "state"))
    if copied:
        os.makedirs(os.path.dirname(wp_path), exist_ok=True)
        shutil.copyfile(TEMPLATE, wp_path)
    with open(os.path.join(desk, DESK + ".json"), "w", encoding="utf-8") as fh:
        fh.write(json.dumps(optin, indent=1) + "\n")
    baseline = {"schema": 1, "desk": DESK, "control": args.control, "plan": optin["plan"], "sample": sample,
                "person_blocks": blocks, "conclusions": W.conclusions(wp_text, True, args.control, plan_text),
                "manifest": manifest(root)}
    with open(os.path.join(desk, "baseline.json"), "w", encoding="utf-8") as fh:
        fh.write(json.dumps(baseline, indent=1, sort_keys=True) + "\n")
    print("Opened %s with a sample of %d items. Workpaper: %s%s." % (
        args.control, len(sample), optin["workpaper"], " (copied from the template)" if copied else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
