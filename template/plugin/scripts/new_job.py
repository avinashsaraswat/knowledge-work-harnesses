#!/usr/bin/env python3
"""example-desk: open a job in a workspace. A person runs this; the agent never does.

Purpose: opt a workspace in to this desk and record the baseline its checks compare with.
Reads: every name and size in the workspace (the guard), then every file except .git/ and .desk/.
Writes: .desk/example-desk.json (the opt-in file), .desk/baseline.json (a sha256
    manifest), and an empty .desk/state/. Nothing outside .desk/.
Network: none.
Exit codes: 0 done; 1 the workspace has no inputs/ folder; 2 usage error, or a workspace that is
    the home folder, the filesystem root, or over 2,000 files or 50 MB.
Run it from the workspace root, or pass --ws. Running it again resets the job.
"""
import os
import sys

sys.dont_write_bytecode = True  # no __pycache__ inside the workspace's plugin folder
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import argparse  # noqa: E402
import json  # noqa: E402
import shutil  # noqa: E402

import checks  # noqa: E402

OPT_IN = {"desk": "example-desk", "inputs": "inputs", "result": "out/result.md",
          "report": "out/run-report.md"}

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


def main(argv):
    parser = argparse.ArgumentParser(description="Open an example-desk job in a workspace.")
    parser.add_argument("--ws", default=".", help="workspace root (default: current folder)")
    args = parser.parse_args(argv)
    ws = os.path.abspath(args.ws)
    why = too_broad(ws)  # before any file is opened or written
    if why:
        sys.stderr.write("new_job.py: refused: %s; open the job in a folder made for it\n" % why)
        return 2
    if not os.path.isdir(os.path.join(ws, OPT_IN["inputs"])):
        print("no %s/ folder in %s; nothing opened" % (OPT_IN["inputs"], ws), file=sys.stderr)
        return 1
    desk_dir = os.path.join(ws, ".desk")
    state_dir = os.path.join(desk_dir, "state")
    if os.path.isdir(state_dir):
        shutil.rmtree(state_dir)
    os.makedirs(state_dir)
    baseline = {"desk": OPT_IN["desk"], "manifest": checks.manifest(ws)}
    with open(os.path.join(desk_dir, "baseline.json"), "w", encoding="utf-8") as f:
        json.dump(baseline, f, indent=2, sort_keys=True)
        f.write("\n")
    with open(os.path.join(desk_dir, OPT_IN["desk"] + ".json"), "w", encoding="utf-8") as f:
        json.dump(OPT_IN, f, indent=2)
        f.write("\n")
    print("opened %s in %s: %d files in the baseline" % (OPT_IN["desk"], ws, len(baseline["manifest"])))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
