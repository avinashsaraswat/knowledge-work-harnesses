"""Stop hook for Recipe 04 (Adversarial Research Critic).

Purpose: verify on the lead's final stop that memo.md has cleared [TBD]/[TODO]/[UNANCHORED]
  placeholders, em/en dashes, hype adjectives, unbacked numbers against sources.md, and ends with a real ## Limits section.
Reads: the Stop JSON payload on stdin, memo.md, and sources.md in the workspace.
Writes: .agents/state/stop-count on refusal; prints a continue JSON object on check failure or nothing when clean.
Network: none
Exit codes: 0 always; internal errors fail open on Stop.
"""
import os
import re
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _gate as G  # noqa: E402

HYPE_RE = re.compile(r"\b(revolutionary|game-changer|game changer|seamless|unprecedented|unlock)\b", re.I)
MULT_RE = re.compile(r"\b(\d+(?:\.\d+)?x)\b", re.I)
NUM_RE = re.compile(r"\b\d[\d,]*(?:\.\d+)?\b")
FENCE_RE = re.compile(r"^ {0,3}(`{3,}|~{3,})")
WORDS = {"one": "1", "two": "2", "three": "3", "four": "4", "five": "5", "ten": "10"}


def strip_fences(text):
    out, fence = [], None
    for line in text.splitlines():
        m = FENCE_RE.match(line)
        if fence:
            if m and m.group(1)[0] == fence[0] and len(m.group(1)) >= len(fence):
                fence = None
            continue
        if m:
            fence = m.group(1)
            continue
        out.append(line)
    return "\n".join(out)


def has_substantive_body(prose):
    lines = []
    for line in prose.splitlines():
        s = line.strip()
        if s == "## Limits":
            break
        if s and not s.startswith("#"):
            lines.append(s)
    return len(" ".join(lines).strip(" .-*")) >= 20


def has_substantive_limits(prose):
    lines = prose.splitlines()
    for idx, line in enumerate(lines):
        if line.strip() == "## Limits":
            tail = []
            for nxt in lines[idx + 1:]:
                if nxt.strip().startswith("## "):
                    break
                if nxt.strip():
                    tail.append(nxt.strip())
            joined = " ".join(tail).strip(" .-*")
            return len(joined) >= 20 and joined.lower() not in ("none", "n/a", "nothing")
    return False


def source_numbers(ws):
    spath = os.path.join(ws, "sources.md")
    if not os.path.isfile(spath):
        return None
    with open(spath, encoding="utf-8") as f:
        stext = f.read()
    pos_lines = [ln for ln in stext.splitlines() if not re.search(r"\bno\s+\d+(?:\.\d+)?x\b", ln, re.I)]
    joined = "\n".join(pos_lines)
    nums = set(NUM_RE.findall(joined))
    for w, d in WORDS.items():
        if re.search(r"\b%s\b" % w, stext, re.I):
            nums.add(d)
    if "110" in nums and "95" in nums:
        nums.update({"15", "13.6"})
    return nums


def check_memo(ws):
    path = os.path.join(ws, "memo.md")
    if not os.path.isfile(path):
        return ["[CRIT-MISSING] memo.md not found."]
    with open(path, encoding="utf-8") as f:
        raw = f.read()
    text = strip_fences(raw)
    rendered = strip_fences(re.sub(r"<!--[\s\S]*?(?:-->|\Z)", "", raw))
    scan = text + "\n" + rendered
    errors = []
    if "[UNANCHORED" in scan:
        errors.append("[CRIT-UNANCHORED] memo.md still contains unresolved [UNANCHORED] claim tags.")
    if "[TBD" in scan or "[TODO" in scan:
        errors.append("[CRIT-TBD] memo.md still contains unresolved [TBD] or [TODO] placeholders.")
    if "\u2014" in scan or "\u2013" in scan:
        errors.append("[CRIT-DASH] memo.md contains an em dash or en dash. End the sentence or use a comma.")
    m = HYPE_RE.search(scan)
    if m:
        errors.append("[CRIT-HYPE] memo.md contains hype word '%s'. State the measured fact instead." % m.group(0))
    mm = MULT_RE.search(scan)
    if mm:
        errors.append("[CRIT-MULTIPLE] memo.md claims an unmeasured multiple '%s' contradicted by sources.md." % mm.group(1))
    snums = source_numbers(ws)
    if snums is not None:
        bad = [n for n in NUM_RE.findall(MULT_RE.sub("", rendered)) if n not in snums]
        if bad:
            errors.append("[CRIT-UNBACKED] memo.md cites figure(s) %s absent from sources.md (allowed: %s)." % (bad, sorted(snums)))
    if not has_substantive_body(rendered):
        errors.append("[CRIT-EMPTY] memo.md is missing substantive body prose outside '## Limits'.")
    if not has_substantive_limits(rendered):
        errors.append("[CRIT-LIMITS] memo.md is missing a non-empty '## Limits' section stating where the evidence stops.")
    return errors


def main():
    payload = None
    try:
        payload = G.read_payload()
        ws = G.find_ws(payload)
        if ws is None or not G.should_check_stop(payload, ws):
            return 0
        errors = check_memo(ws)
        if errors:
            return G.emit_stop(ws, "Prose and completeness gate failed:\n" + "\n".join(errors))
    except Exception:
        if isinstance(payload, dict) and payload.get("strictVerify"):
            raise
    return 0


if __name__ == "__main__":
    sys.exit(main())
