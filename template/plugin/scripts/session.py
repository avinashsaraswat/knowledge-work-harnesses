#!/usr/bin/env python3
"""example-desk session: the SessionStart entry point.

Purpose: print the desk's fixed banner as a system message and record the lead conversation.
Reads: the SessionStart payload on stdin; policy.json beside this file; the opt-in file.
Writes: .desk/state/lead, if absent (through _gate.session_main).
Network: none.
Exit codes: 0 always; prints nothing in a workspace without the opt-in file.
_gate.py is lib/gate.py, copied byte for byte by tools/new_desk.py.
"""
import os
import sys

sys.dont_write_bytecode = True  # no __pycache__ inside the workspace's plugin folder
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

if __name__ == "__main__":
    try:
        import _gate
    except ImportError:
        sys.exit(0)
    _gate.session_main()
