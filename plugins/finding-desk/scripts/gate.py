"""Finding-desk PreToolUse gate.

Purpose: the PreToolUse hook: the shared engine in _gate.py (codes G0-G9) with this desk's content
  rules from workbook_rules.py (codes G4a-G4e, G5a, G5b) for workbook and board-summary writes.
Reads: the payload on stdin; policy.json beside this script; in the opted-in workspace, the .desk/
  files, the workbook, the finding text and the current text of a write's target.
Writes: .desk/state/workbook-written, after the lead's first workbook write that passes.
Network: none
Exit codes: 0 always. It prints nothing (no opinion) or one deny object with its code.
"""
import os
import sys

sys.dont_write_bytecode = True  # -I does not stop .pyc files; the workspace must stay unchanged
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import _gate  # noqa: E402

try:
    import workbook_rules
    CHECK, ON_PASS = workbook_rules.content_check, workbook_rules.on_pass
except Exception:  # the desk rules did not load: every checked write is refused (G9)
    def CHECK(*args):
        raise RuntimeError("the finding-desk rules did not load")
    ON_PASS = None

if __name__ == "__main__":
    sys.exit(_gate.main(content_check=CHECK, on_pass=ON_PASS))
