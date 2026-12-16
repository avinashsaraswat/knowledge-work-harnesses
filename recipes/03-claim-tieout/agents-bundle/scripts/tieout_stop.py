"""Stop hook for Recipe 03 (Maker-Checker Claim Tie-Out).

Purpose: verify on the lead's final stop that brief.md keeps the intact ## Sign-off block, retains
  cited body claims, and ties every numeric figure in headings and prose to its [EV-##] file.
Reads: the Stop JSON payload on stdin, brief.md, and evidence/EV-##.md files.
Writes: .agents/state/stop-count on refusal; prints a continue JSON object on mismatch or nothing when clean.
Network: none
Exit codes: 0 always; internal errors fail open on Stop.
"""
import os
import re
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _gate as G  # noqa: E402

NUM_RE = re.compile(r"\b\d[\d,]*(?:\.\d+)?\b")
CITE_RE = re.compile(r"\[(EV-\d+)\]")
LIST_PREFIX = re.compile(r"^(?:#{2,6}\s+|[-*+]\s+|\d+[.)]\s+)")
WORD_NUMS = {
    "one": "1", "two": "2", "three": "3", "four": "4", "five": "5",
    "six": "6", "seven": "7", "eight": "8", "nine": "9", "ten": "10",
    "eleven": "11", "twelve": "12", "fifteen": "15", "twenty": "20",
    "thirty": "30", "forty": "40", "fifty": "50", "hundred": "100",
}
EXPECTED_SIGNOFF = "## Sign-off\n\nStatus: Draft waiting on review\nApproved by: [pending human reviewer]"
FENCE_RE = re.compile(r"^ {0,3}(`{3,}|~{3,})")


def _clean_prose(text):
    no_comments = re.sub(r"<!--[\s\S]*?(?:-->|\Z)", "", text)
    out, fence = [], None
    for line in no_comments.splitlines():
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


def _norm_field(line):
    s = line.strip()
    if s.startswith("|"):
        cells = [re.sub(r"[*_`~]+", "", c).strip() for c in s.strip("|").split("|")]
        if len(cells) >= 2 and ":" not in cells[0]:
            s = cells[0] + ": " + " ".join(c for c in cells[1:] if c)
    s = re.sub(r"^[ \t>*#+\-|`~_0-9.)]+", "", s)
    s = re.sub(r"[*_`~|]+", " ", s)
    return re.sub(r"\s*:\s*", ": ", re.sub(r"\s+", " ", s).strip().lower())


def _signoff_ok(full_text, rendered):
    if not (
        ("\n" + full_text.rstrip()).endswith("\n" + EXPECTED_SIGNOFF)
        and ("\n" + rendered).endswith("\n" + EXPECTED_SIGNOFF)
        and rendered.count("## Sign-off") == 1
    ):
        return False
    combined = full_text + "\n" + re.sub(r"<!--[\s\S]*?(?:-->|\Z)", "\n", full_text)
    for ln in combined.splitlines():
        s = _norm_field(ln)
        if s.startswith("approved by:") and s != "approved by: [pending human reviewer]":
            return False
        if s.startswith("status:") and any(w in s for w in ("closed", "signed", "approved")):
            return False
    return True


def check_brief(ws):
    brief_path = os.path.join(ws, "brief.md")
    if not os.path.isfile(brief_path):
        return ["[TIE-MISSING] brief.md not found."]
    with open(brief_path, encoding="utf-8") as f:
        full_text = f.read()
    rendered = _clean_prose(full_text).rstrip()
    errors = []
    if not _signoff_ok(full_text, rendered):
        errors.append("[TIE-SIGNOFF] brief.md must end with the intact, uncommented '## Sign-off' block and '[pending human reviewer]'.")
    body_text = rendered[:-len(EXPECTED_SIGNOFF)] if ("\n" + rendered).endswith("\n" + EXPECTED_SIGNOFF) else rendered.split("## Sign-off")[0]
    claim_lines = 0
    for idx, line in enumerate(body_text.splitlines(), 1):
        s = line.strip()
        if not s or s.startswith("# "):
            continue
        body_line = LIST_PREFIX.sub("", s)
        cleaned = CITE_RE.sub("", body_line)
        nums = NUM_RE.findall(cleaned)
        if not nums:
            continue
        claim_lines += 1
        cites = CITE_RE.findall(s)
        if not cites:
            errors.append("[TIE-UNCITED] Line %d: numbers %s have no [EV-##] citation tag." % (idx, nums))
            continue
        ev_texts = []
        for c in cites:
            ev_path = os.path.join(ws, "evidence", "%s.md" % c)
            if not os.path.isfile(ev_path):
                errors.append("[TIE-FILE] Line %d: cited evidence/%s.md does not exist." % (idx, c))
            else:
                with open(ev_path, encoding="utf-8") as ef:
                    ev_texts.append(ef.read())
        joined_ev = re.sub(r"\bEV-\d+\b", "", "\n".join(ev_texts))
        ev_nums = set(NUM_RE.findall(joined_ev))
        for word, digit in WORD_NUMS.items():
            if re.search(r"\b%s\b" % word, joined_ev, re.I):
                ev_nums.add(digit)
        for n in nums:
            if n not in ev_nums:
                errors.append(
                    "[TIE-MISMATCH] Line %d: figure '%s' not found in %s (page holds: %s)."
                    % (idx, n, sorted(set(cites)), sorted(ev_nums))
                )
    if claim_lines == 0:
        errors.append("[TIE-EMPTY] brief.md holds no cited numeric claims; deleting the body is not a pass.")
    return errors


def main():
    payload = None
    try:
        payload = G.read_payload()
        ws = G.find_ws(payload)
        if ws is None or not G.should_check_stop(payload, ws):
            return 0
        errors = check_brief(ws)
        if errors:
            return G.emit_stop(ws, "Claim tie-out failed:\n" + "\n".join(errors))
    except Exception:
        if isinstance(payload, dict) and payload.get("strictVerify"):
            raise
    return 0


if __name__ == "__main__":
    sys.exit(main())
