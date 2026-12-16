"""Pure-stdlib Base64 codec and JSON Schema subset validator for Artifact Studio.

Purpose: encode/decode RFC 4648 Base64 without importing opaque binary modules and validate
  artifact-pack-v1 payloads against docs/artifact-pack-v1.schema.json.
Reads: docs/artifact-pack-v1.schema.json when load_schema() is called.
Writes: nothing.
Network: none
Exit codes: none; library module imported by lib/artpack.py.
"""
import json
import os
import re
import sys

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)

B64_ALPHABET = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/"
B64_INV = {ch: idx for idx, ch in enumerate(B64_ALPHABET)}
TYPES = {
    "null": lambda x: x is None,
    "boolean": lambda x: isinstance(x, bool),
    "integer": lambda x: isinstance(x, int) and not isinstance(x, bool),
    "number": lambda x: isinstance(x, (int, float)) and not isinstance(x, bool),
    "string": lambda x: isinstance(x, str),
    "array": lambda x: isinstance(x, list),
    "object": lambda x: isinstance(x, dict),
}


def b64_encode(data):
    out, n = [], len(data)
    for i in range(0, n - (n % 3), 3):
        v = (data[i] << 16) | (data[i + 1] << 8) | data[i + 2]
        out.append(B64_ALPHABET[(v >> 18) & 63] + B64_ALPHABET[(v >> 12) & 63] + B64_ALPHABET[(v >> 6) & 63] + B64_ALPHABET[v & 63])
    if n % 3 == 1:
        v = data[-1] << 16
        out.append(B64_ALPHABET[(v >> 18) & 63] + B64_ALPHABET[(v >> 12) & 63] + "==")
    elif n % 3 == 2:
        v = (data[-2] << 16) | (data[-1] << 8)
        out.append(B64_ALPHABET[(v >> 18) & 63] + B64_ALPHABET[(v >> 12) & 63] + B64_ALPHABET[(v >> 6) & 63] + "=")
    return "".join(out)


def b64_decode(text):
    s = re.sub(r"\s+", "", text or "")
    if len(s) % 4 != 0:
        raise ValueError("invalid base64 length")
    out = bytearray()
    for i in range(0, len(s), 4):
        chunk = s[i:i + 4]
        pad = chunk.count("=")
        if pad > 2 or (pad and (i + 4 != len(s) or chunk[4 - pad:] != "=" * pad)):
            raise ValueError("invalid base64 padding")
        vals = [0 if ch == "=" else B64_INV[ch] for ch in chunk]
        v = (vals[0] << 18) | (vals[1] << 12) | (vals[2] << 6) | vals[3]
        out.extend([((v >> 16) & 255)] + ([((v >> 8) & 255)] if pad < 2 else []) + ([(v & 255)] if pad < 1 else []))
    return bytes(out)


def check_schema(s, x, at="$"):
    if "type" in s:
        ts = s["type"] if isinstance(s["type"], list) else [s["type"]]
        if not any(TYPES[t](x) for t in ts):
            return ["%s: expected %s" % (at, " or ".join(ts))]
    errs = []
    if "const" in s and x != s["const"]:
        errs.append("%s: must be %r" % (at, s["const"]))
    if "enum" in s and x not in s["enum"]:
        errs.append("%s: %r not in %r" % (at, x, s["enum"]))
    if isinstance(x, str) and "pattern" in s and not re.search(s["pattern"], x):
        errs.append("%s: value does not match %s" % (at, s["pattern"]))
    if TYPES["number"](x) and "minimum" in s and x < s["minimum"]:
        errs.append("%s: below %s" % (at, s["minimum"]))
    if isinstance(x, dict):
        errs += ["%s: missing %s" % (at, k) for k in s.get("required", []) if k not in x]
        extra = s.get("additionalProperties", True)
        for k, v in x.items():
            if k in s.get("properties", {}):
                errs += check_schema(s["properties"][k], v, at + "." + k)
            elif extra is False:
                errs.append("%s: unexpected field %s" % (at, k))
            elif isinstance(extra, dict):
                errs += check_schema(extra, v, at + "." + k)
    if isinstance(x, list) and isinstance(s.get("items"), dict):
        for idx, v in enumerate(x):
            errs += check_schema(s["items"], v, "%s[%d]" % (at, idx))
    return errs


def load_schema():
    spath = os.path.join(REPO, "docs", "artifact-pack-v1.schema.json")
    return json.load(open(spath, encoding="utf-8")) if os.path.isfile(spath) else {"type": "object"}
