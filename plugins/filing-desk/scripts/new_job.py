#!/usr/bin/env python3
"""Open one filing job in a workspace. A person runs this; no agent or hook does.

Purpose: write the opt-in file that switches the desk's hooks on for this workspace, save the
  baseline the stop check compares against, and empty the desk's state folder.
Reads: every name and size in the workspace (the guard); every file outside .git, .desk and .agents
  (hashes only); the section index, the log and the notes' links.
Writes: .desk/filing-desk.json, .desk/baseline.json, an empty .desk/state/.
Network: none
Exit codes: 0 opened; 2 usage, a named file or folder is missing, or a workspace that is the home
  folder, the filesystem root, or over 2,000 files or 50 MB.
Usage: python3 -I new_job.py --section Patterns --inbox "Inbox/<report>.md" [--log _Log.md] [--ws DIR]
  Without --ws the workspace is the folder that holds .agents/plugins/filing-desk/, else the cwd.
"""
import argparse
import json
import os
import sys

sys.dont_write_bytecode = True  # -I does not stop .pyc files; the workspace must stay unchanged
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import filing_rules  # noqa: E402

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
    plugin = os.path.dirname(HERE)
    plugins = os.path.dirname(plugin)
    if os.path.basename(plugins) == "plugins" and os.path.basename(os.path.dirname(plugins)) == ".agents":
        return os.path.dirname(os.path.dirname(plugins))
    return os.getcwd()


def open_job(ws, section, inbox, log):
    """Write the opt-in, the baseline and an empty state folder. Returns the opt-in dict."""
    optin = {"section": section, "inbox": inbox, "log": log}
    record = filing_rules.baseline(ws, optin)  # computed before anything under .desk/ changes
    desk = os.path.join(ws, ".desk")
    state = os.path.join(desk, "state")
    os.makedirs(state, exist_ok=True)
    for name in os.listdir(state):  # empty .desk/state/, files only, nothing outside it
        path = os.path.join(state, name)
        if os.path.isfile(path) or os.path.islink(path):
            os.remove(path)
        else:
            for sub_root, sub_dirs, sub_files in os.walk(path, topdown=False):
                for f in sub_files:
                    os.remove(os.path.join(sub_root, f))
                for d in sub_dirs:
                    os.rmdir(os.path.join(sub_root, d))
            os.rmdir(path)
    for name, data in (("filing-desk.json", optin), ("baseline.json", record)):
        with open(os.path.join(desk, name), "w", encoding="utf-8") as f:
            json.dump(data, f, indent=1, sort_keys=name == "baseline.json", ensure_ascii=False)
            f.write("\n")
    return optin


def main(argv):
    parser = argparse.ArgumentParser(description="Open one filing job in a workspace.")
    parser.add_argument("--section", required=True, help="the section folder, e.g. Patterns")
    parser.add_argument("--inbox", required=True, help="the report, relative to the workspace")
    parser.add_argument("--log", default="_Log.md", help="the log, relative to the workspace")
    parser.add_argument("--ws", default=None, help="the workspace root")
    args = parser.parse_args(argv)
    ws = os.path.abspath(args.ws or default_ws())
    why = too_broad(ws)  # before any file is opened or written
    if why:
        sys.stderr.write("new_job.py: refused: %s; open the job in a folder made for it\n" % why)
        return 2
    need = [args.section + "/", filing_rules.index_rel(args.section), args.inbox, args.log]
    missing = [p for p in need if not os.path.exists(os.path.join(ws, *p.strip("/").split("/")))]
    if missing or not args.inbox.startswith("Inbox/"):
        for p in missing:
            sys.stderr.write("missing: %s\n" % p)
        if not args.inbox.startswith("Inbox/"):
            sys.stderr.write("the report must sit in Inbox/\n")
        return 2
    open_job(ws, args.section, args.inbox, args.log)
    print("filing-desk: job opened in %s for %s; hooks act only where .desk/filing-desk.json exists"
          % (os.path.basename(ws) or ws, args.section))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
