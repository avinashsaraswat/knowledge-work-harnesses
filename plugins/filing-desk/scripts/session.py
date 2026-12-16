#!/usr/bin/env python3
"""Filing-desk SessionStart hook.

Purpose: in an opted-in workspace, print the static banner from policy.json as a system message
  and record the first conversation as the lead.
Reads: the payload on stdin; policy.json beside this script; .desk/filing-desk.json.
Writes: .desk/state/lead, only when it is absent.
Network: none
Exit codes: 0 always. Outside an opted-in workspace it prints nothing.
"""
import os
import sys

sys.dont_write_bytecode = True  # -I does not stop .pyc files; the workspace must stay unchanged
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import _gate  # noqa: E402

if __name__ == "__main__":
    sys.exit(_gate.session_main())
