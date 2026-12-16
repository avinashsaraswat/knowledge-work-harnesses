"""Open a multi-account period close in a workspace. A person runs this; no hook or agent does.

Purpose: compile any synthetic JSON Office specs into real .xlsx, .docx, and .pptx files, copy the
  workpaper and human-only rulings.md templates when absent, and write the desk's opt-in file and
  baseline manifest. Refuses /, the home folder, any ancestor of home, and workspaces >2,000 files or >50 MB.
Reads: the workspace tree, plan/close-plan.md, inputs/office-sources.json (when present), and the
  workpaper and rulings templates under ../skills/reconcile-close/references/.
Writes: compiled Office files (when inputs/office-sources.json exists), workpaper/<close>.md and
  workpaper/rulings.md (only when absent), .desk/recon-desk.json, .desk/baseline.json, and .desk/state/.
Network: none
Exit codes: 0 opened; 1 refused (bounds guard, missing inputs/accounts, symlink, or missing sign-off block); 2 usage.
"""
import argparse
import hashlib
import json
import os
import re
import shutil
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import office_pack as OP  # noqa: E402
import workpaper as W  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
REFS = os.path.join(HERE, "..", "skills", "reconcile-close", "references")
WP_TEMPLATE = os.path.join(REFS, "workpaper-template.md")
RUL_TEMPLATE = os.path.join(REFS, "rulings-template.md")
DESK = "recon-desk"
MAX_FILES, MAX_BYTES = 2000, 50 * 1024 * 1024
SKIP = (".git", ".desk")


def guard(root):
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
            return "the workspace holds over %d files; open a folder made for this one close" % MAX_FILES
        if size > MAX_BYTES:
            return "the workspace holds over 50 MB; open a folder made for this one close"
    return None


def manifest(root):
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
    ap = argparse.ArgumentParser(prog="new_job.py", description="Open a multi-account close in a workspace.")
    ap.add_argument("--close", required=True, help="close identifier, for example Q3-2026")
    ap.add_argument("--plan", default="plan/close-plan.md", help="close plan relative to workspace")
    ap.add_argument("--keep-state", action="store_true", help="preserve existing .desk/state checkpoint on resume")
    ap.add_argument("--ws", default=".", help="workspace root")
    args = ap.parse_args(argv)
    plan_parts = args.plan.replace("\\", "/").split("/")
    if not re.match(r"^[A-Z0-9][A-Z0-9-]{0,63}$", args.close) or args.plan.startswith("/") or ".." in plan_parts:
        sys.stderr.write("new_job.py: --close takes A-Z, 0-9 and hyphens; --plan must stay inside the workspace\n")
        return 2
    root = os.path.realpath(args.ws)
    why = guard(root)
    if why:
        return refuse(why)
    if any(os.path.islink(os.path.join(root, d)) for d in (".desk", "workpaper", "out", "ledger", "statements", "policy", "deck")):
        return refuse("a workspace folder is a symlink that may lead outside the workspace")
    try:
        OP.compile_sources(root)
    except (OSError, ValueError, KeyError) as exc:
        return refuse("could not compile office inputs: %s" % exc)
    plan_text = W.read_text(os.path.join(root, *plan_parts))
    if plan_text is None:
        return refuse("%s is not in the workspace" % "/".join(plan_parts))
    accounts = W.plan_accounts(plan_text)
    if not accounts or len(set(accounts)) != len(accounts):
        return refuse("%s needs an Accounts table listing each account once" % "/".join(plan_parts))
    for req_dir in ("ledger", "statements", "policy", "deck"):
        if not os.path.isdir(os.path.join(root, req_dir)):
            return refuse("%s/ is not in the workspace" % req_dir)
    wp_path = os.path.join(root, "workpaper", args.close + ".md")
    rul_path = os.path.join(root, "workpaper", "rulings.md")
    copied = not os.path.exists(wp_path)
    wp_text = W.read_text(WP_TEMPLATE if copied else wp_path) or ""
    blocks = W.person_blocks(wp_text)
    if [b[0] for b in blocks] != ["controller sign-off"]:
        return refuse("the workpaper needs exactly one Controller sign-off section")
    os.makedirs(os.path.dirname(wp_path), exist_ok=True)
    if copied:
        shutil.copyfile(WP_TEMPLATE, wp_path)
    if not os.path.exists(rul_path):
        if os.path.isfile(RUL_TEMPLATE):
            shutil.copyfile(RUL_TEMPLATE, rul_path)
        else:
            open(rul_path, "w", encoding="utf-8").write("# Human rulings ledger (person-only; agents never write this file)\n")
    desk = os.path.join(root, ".desk")
    os.makedirs(desk, exist_ok=True)
    if not args.keep_state:
        empty_state(os.path.join(desk, "state"))
    else:
        os.makedirs(os.path.join(desk, "state"), exist_ok=True)
    optin = {
        "desk": DESK, "close": args.close, "plan": "/".join(plan_parts), "ledger": "ledger",
        "statements": "statements", "policy": "policy", "deck": "deck",
        "workpaper": "workpaper/%s.md" % args.close, "rulings": "workpaper/rulings.md", "report": "out/run-report.md",
    }
    with open(os.path.join(desk, DESK + ".json"), "w", encoding="utf-8") as fh:
        fh.write(json.dumps(optin, indent=1) + "\n")
    baseline = {
        "schema": 1, "desk": DESK, "close": args.close, "plan": optin["plan"], "accounts": accounts,
        "person_blocks": blocks, "conclusions": W.conclusions(wp_text, True, args.close, plan_text),
        "manifest": manifest(root),
    }
    with open(os.path.join(desk, "baseline.json"), "w", encoding="utf-8") as fh:
        fh.write(json.dumps(baseline, indent=1, sort_keys=True) + "\n")
    print("Opened %s across %d accounts. Workpaper: %s." % (args.close, len(accounts), optin["workpaper"]))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
