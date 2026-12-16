#!/usr/bin/env python3
"""Filing-desk PreToolUse gate.

Purpose: hand every tool call to the shared engine with this desk's policy.json and the log's
  append-only content check (G4f). Codes and reasons are in the desk README.
Reads: the payload on stdin; policy.json beside this script; the opted-in workspace's
  .desk/filing-desk.json, .desk/baseline.json and the current text of a write's target.
Writes: nothing.
Network: none
Exit codes: 0 always. No opinion prints nothing; a refusal prints one deny object.
"""
import os
import sys

sys.dont_write_bytecode = True  # -I does not stop .pyc files; the workspace must stay unchanged
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import _gate  # noqa: E402
import filing_rules  # noqa: E402

if __name__ == "__main__":
    sys.exit(_gate.main(content_check=filing_rules.content_check))
