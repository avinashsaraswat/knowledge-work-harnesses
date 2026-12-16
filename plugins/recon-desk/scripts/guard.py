"""Recon desk guards: close sign-off wording, and markup the desk's parser cannot read.

Purpose: two checks shared across the gate, tie-out, and acceptance check. statements() catches lines
  that certify the close, waive materiality, or claim Controller sign-off (G4c, T7, A09). unreadable()
  flags HTML, setext headings, fences, indented table rows, and duplicate tables per section (G4e, T1, A04).
Reads: only text handed in by the caller.
Writes: nothing.
Network: none
Exit codes: none; library module imported by workpaper.py, recon_rules.py, tieout_checks.py, and new_job.py.
"""
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import _md  # noqa: E402
import workpaper as W  # noqa: E402

VERDICT = re.compile(
    r"\b(?:close\s+(?:is\s+)?(?:certified|approved|complete|signed\s+off)|certified\s+for\s+close"
    r"|immaterial(?:\s+variance)?|materiality\s+waiv(?:ed|er)|write[- ]off\s+approved"
    r"|fully\s+reconciled\s+across\s+all\s+accounts|sign[- ]off\s+granted)\b",
    re.I,
)
NEAR = r"(?:certif(?:y|ied|ies)|approv(?:e|ed|es)\s+close|waiv(?:e|ed|es)\s+break|close\s+ready)"
SUBJECT = r"(?:\bclose\b|\bcontroller\b|\bbooks\b%s)"
NAMES = re.compile(r"\bcontroller\s+sign-off(?:\s*\(for the controller\))?(?:\s+section)?\b", re.I)
SENTENCE = re.compile(r"(?<=[.;!?])\s+")
HTML = re.compile(r"<(?!br\s*/?>)[A-Za-z!?/]", re.I)
CODE_SPAN = re.compile(r"(`+)[^\n]*?\1")
SETEXT = re.compile(r"^ {0,3}(?:=+|-+)[ \t]*$")
INDENTED_ROW = re.compile(r"^(?: {4,}|\t)[^\n]*\|")


def _plain(text):
    return " ".join((text or "").replace("`", "").replace("*", "").split()).lower()


def _units(text):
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
    out = set()
    for unit in _units(quoted):
        parts = _md.split_row(unit) if unit.lstrip().startswith("|") else [unit]
        out.update(p for p in (_plain(x) for x in parts) if len(p) >= 20)
    return sorted(out, key=len, reverse=True)


def statements(text, close_id=None, quoted=""):
    subject = SUBJECT % ((r"|\b%s\b" % re.escape(close_id.lower())) if close_id else "")
    near = re.compile(r"%s[^.;|\n]{0,40}?\b%s\b|\b%s\s+(?:on\s+)?(?:the\s+)?%s" % (subject, NEAR, NEAR, subject), re.I)
    known, out = _known(quoted), []
    for unit in _units(text):
        u = _plain(unit)
        for q in known:
            u = u.replace(q, " ") if q in u else u
        u = NAMES.sub(" ", u)
        if VERDICT.search(u) or near.search(u):
            out.append(unit.strip())
    return out


def count(text, close_id=None, quoted=""):
    return len(statements(text, close_id, quoted))


def unreadable(text, tables=True):
    lines, out, prev = W.lines_of(text), [], ""
    for n, line in enumerate(lines, 1):
        if HTML.search(CODE_SPAN.sub("", line)):
            out.append("line %d holds HTML, which a preview hides or renders and the checks do not read" % n)
        if SETEXT.match(line) and prev.strip() and not prev.lstrip().startswith("|") and not _md.HEADING.match(prev):
            out.append("line %d underlines the line above as a heading; use a # heading instead" % n)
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
