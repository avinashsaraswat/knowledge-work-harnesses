"""Recon desk SessionStart hook.

Purpose: the SessionStart hook: prints the desk's static banner from policy.json as a system
  message, records the first conversation in the workspace as the lead, and rotates lead ownership
  when resuming from a paused human-ruling checkpoint (_gate.session_main).
Reads: the payload on stdin; policy.json beside this script; the workspace's opt-in file.
Writes: .desk/state/lead (when absent, or rotated when .desk/state/paused is cleared on resume).
Network: none
Exit codes: 0 always. It prints nothing outside an opted-in workspace.
"""
import os
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import _gate  # noqa: E402

if __name__ == "__main__":
    sys.exit(_gate.session_main())
