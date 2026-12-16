"""Shared Stop-hook helpers; each plugin carries a byte-identical copy as scripts/_stop.py.

Purpose: tell a desk's Stop hook whether a stop is one the desk checks, adapt Stop refusal JSON
  across structured and flat CLI hook protocols, and keep an uncounted log of every Stop call.
Reads: the Stop payload a hook already parsed.
Writes: .desk/state/stop-events.jsonl (log_stop), one line per Stop call: executionNum,
  terminationReason, fullyIdle and whether the call was checked. No error text is kept.
Network: none
Exit codes: none; a library module for the desks' Stop hooks.
"""
import json
import os
import sys

sys.dont_write_bytecode = True
_HERE = os.path.dirname(os.path.abspath(__file__))
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)
try:
    import _wire as W
except ImportError:
    import wire as W

FINAL = ("", "NO_TOOL_CALL", "MODEL_STOP")


def normalize_stop(payload):
    return W.normalize(payload)


def final_stop(payload):
    """True for a stop the desk checks; False for every other termination reason."""
    reason = str(payload.get("terminationReason") or "").upper()
    return payload.get("fullyIdle") is not False and reason in FINAL


def stop_json(payload, reason):
    return W.stop_json(reason, bool(isinstance(payload, dict) and payload.get("_flat_cli")))


def log_stop(state_dir, payload, enforced):
    """Append one line to stop-events.jsonl; it is never counted and never read back by a hook."""
    keep = {k: payload.get(k) for k in ("executionNum", "terminationReason", "fullyIdle")
            if isinstance(payload.get(k), (int, str, bool))}
    os.makedirs(state_dir, exist_ok=True)
    with open(os.path.join(state_dir, "stop-events.jsonl"), "a", encoding="utf-8") as f:
        f.write(json.dumps(dict(keep, enforced=bool(enforced)), sort_keys=True) + "\n")
