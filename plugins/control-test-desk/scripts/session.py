"""Control-test desk SessionStart hook.

Purpose: the SessionStart hook: prints the desk's static banner from policy.json as a system
  message and records the first conversation in the workspace as the lead (_gate.session_main).
Reads: the payload on stdin; policy.json beside this script; the workspace's opt-in file.
Writes: .desk/state/lead, only when it is absent.
Network: none
Exit codes: 0 always. It prints nothing outside an opted-in workspace.
"""
import os
import sys

sys.dont_write_bytecode = True  # -I does not stop .pyc files; the workspace must stay unchanged
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import _gate  # noqa: E402

if __name__ == "__main__":
    sys.exit(_gate.session_main())
