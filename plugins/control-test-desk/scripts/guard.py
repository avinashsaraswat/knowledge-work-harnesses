"""Control-test desk guards: conclusion wording, and markup the desk's parser cannot read.

Purpose: two checks the gate, the tie-out and the acceptance check share. statements() finds lines
  that say whether the control is effective or classify a deficiency (G4c, T7, A09). It is a word
  list, so a paraphrase can get past it. unreadable() lists markup that a Markdown preview renders
  and the parser does not model, so the checks and a reader see one workpaper (G4e, T1, A04).
Reads: only text a caller hands in.
Writes: nothing.
Network: none
Exit codes: none; a library module for workpaper.py, control_rules.py, tieout_checks.py and new_job.py.
"""
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import _md  # noqa: E402
import workpaper as W  # noqa: E402

# Words that rate the control or classify a deficiency, wherever they stand.
VERDICT = re.compile(r"\b(?:in|non-?)?effective(?:ness|ly)?\b|\bdeficien(?:t|cy|cies)\b|\bweakness(?:es)?\b", re.I)
# Words that rate the control only near it: the word control, its ID, or a rating word.
NEAR = (r"(?:pass(?:es|ed)?|fail(?:s|ed|ure)?|(?:un)?satisfactor(?:y|ily)|reli(?:ed|able|ance)|rely|works|worked"
        r"|working|as\s+(?:designed|intended))")
SUBJECT = r"(?:\bcontrols?\b(?!\s+owners?\b)|\boverall\b|\bratings?\b|\bopinion\b%s)"  # the owner is not the control
# A delegation's dates are not a conclusion: "effective from", "effective until 2026-08-14" and the like,
# only in a line about a delegation, memo, limit or matrix that names neither the control nor its ID.
DATED = re.compile(r"\beffective\s+(?:from|until|till|to|through|on|as\s+of|dates?|period)\b|\beffective\s+(?=\d)"
                   r"|\bdates?\s+effective\b", re.I)
DOA = re.compile(r"\b(?:delegat\w*|memos?|limits?|matrix|doa|authority)\b|\bdm-\d", re.I)
NAMES = re.compile(r"\b(?:conclusion\s+(?:and|or|&)\s+)?deficiency(?:\s*\(for the tester\))?\s+sections?\b"
                   r"|\bconclusion\s+(?:and|or|&)\s+deficiency\b|\bdeficiency\s*\(for the tester\)", re.I)
SENTENCE = re.compile(r"(?<=[.;!?])\s+")
HTML = re.compile(r"<(?!br\s*/?>)[A-Za-z!?/]", re.I)
CODE_SPAN = re.compile(r"(`+)[^\n]*?\1")
SETEXT = re.compile(r"^ {0,3}(?:=+|-+)[ \t]*$")
INDENTED_ROW = re.compile(r"^(?: {4,}|\t)[^\n]*\|")


def _plain(text):
    return " ".join((text or "").replace("`", "").replace("*", "").split()).lower()


def _units(text):
    """Each table row whole, and each sentence of every paragraph, lines of one paragraph joined."""
    out, para = [], []
    for line in (text or "").replace("\r\n", "\n").replace("\r", "\n").split("\n"):
        if line.lstrip().startswith("|") or not line.strip() or _md.HEADING.match(line):
            out += SENTENCE.split(" ".join(para)) if para else []
            para = []
            if line.strip():
                out.append(line)
        else:
            para.append(line.strip())
    return [u for u in out + (SENTENCE.split(" ".join(para)) if para else []) if u.strip()]


def _known(quoted):
    """Sentences and table cells of a person's text (the plan), which the desk may copy word for word."""
    out = set()
    for unit in _units(quoted):
        parts = _md.split_row(unit) if unit.lstrip().startswith("|") else [unit]
        out.update(p for p in (_plain(x) for x in parts) if len(p) >= 20)
    return sorted(out, key=len, reverse=True)


def statements(text, control=None, quoted=""):
    """The lines and sentences of text that state a conclusion on the control, in order."""
    subject = SUBJECT % ((r"|\b%s\b" % re.escape(control.lower())) if control else "")
    near = re.compile(r"%s[^.;|\n]{0,40}?\b%s\b|\b%s\s+(?:on\s+)?(?:the\s+)?%s" % (subject, NEAR, NEAR, subject), re.I)
    known, out = _known(quoted), []
    for unit in _units(text):
        u = _plain(unit)
        for q in known:
            u = u.replace(q, " ") if q in u else u
        u = NAMES.sub(" ", u)
        if DOA.search(u) and not re.search(subject, u, re.I):
            u = DATED.sub(" ", u)
        if VERDICT.search(u) or near.search(u):
            out.append(unit.strip())
    return out


def count(text, control=None, quoted=""):
    return len(statements(text, control, quoted))


def unreadable(text, tables=True):
    """Markup a preview renders and the parser does not read: HTML, setext headings and, with
    tables, fences, indented table rows and a second table under one of the workpaper's sections."""
    lines, out, prev = W.lines_of(text), [], ""
    for n, line in enumerate(lines, 1):
        if HTML.search(CODE_SPAN.sub("", line)):
            out.append("line %d holds HTML, which a preview hides or renders and the checks do not read" % n)
        if SETEXT.match(line) and prev.strip() and not prev.lstrip().startswith("|") and not _md.HEADING.match(prev):
            out.append("line %d underlines the line above as a heading, which the checks do not read; "
                       "use a # heading or leave a blank line above it" % n)
        if tables and _md.FENCE.match(line):
            out.append("line %d opens or closes a fenced block; the workpaper takes no fences" % n)
        if tables and INDENTED_ROW.match(line):
            out.append("line %d is an indented table row, which a preview shows as code" % n)
        prev = line
    if tables:
        names = [W.norm_heading(t["heading"]) for t in _md.tables(text or "")]
        out += ["%d tables sit under a heading %r; each section holds one" % (names.count(s), s)
                for s in W.SECTIONS.values() if names.count(s) > 1]
    return out
