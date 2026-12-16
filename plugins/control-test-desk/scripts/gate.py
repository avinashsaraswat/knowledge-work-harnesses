"""Control-test desk PreToolUse gate.

Purpose: the PreToolUse hook: the shared engine in _gate.py (codes G0-G9) with this desk's content
  rules from control_rules.py (G3a, G4a-G4f) for workpaper and run-report writes.
Reads: the payload on stdin; policy.json beside this script; in the opted-in workspace, the .desk/
  files, the test plan and the current text of a write's target.
Writes: .desk/state/workpaper-written, after the lead's first workpaper write that passes.
Network: none
Exit codes: 0 always. It prints nothing (no opinion) or one deny object with its code.
"""
import os
import sys

sys.dont_write_bytecode = True  # -I does not stop .pyc files; the workspace must stay unchanged
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import _gate  # noqa: E402

try:
    import control_rules
    CHECK, ON_PASS = control_rules.content_check, control_rules.on_pass
except Exception:  # the desk rules did not load: every checked write is refused (G9)
    def CHECK(*args):
        raise RuntimeError("the control-test-desk rules did not load")
    ON_PASS = None

if __name__ == "__main__":
    sys.exit(_gate.main(content_check=CHECK, on_pass=ON_PASS))
