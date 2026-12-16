"""Markdown helpers for the desks; each plugin carries a byte-identical copy as scripts/_md.py.
Purpose: parse the frontmatter subset this repo uses, every pipe table with the heading above it,
  the heading list, and the body of one section. Callers pass text; nothing is read from disk.
Reads: nothing; it is a library and works on the text it is given.
Writes: nothing.
Network: none
Exit codes: none; it has no entry point. parse_frontmatter raises ValueError on frontmatter
  outside the subset below, which a caller reports as "does not parse".

Frontmatter subset: "key: value" lines between a first line "---" and the next "---". Values are
plain or quoted strings, true/false, null or ~, integers, inline lists [a, b], block lists of
"  - item" lines, and "|" or ">" blocks. Dates stay strings. Anything else raises ValueError.
"""
import json
import re

KEY = re.compile(r"^([A-Za-z_][\w.-]*)[ \t]*:(?:[ \t]+(.*?))?[ \t]*$")
HEADING = re.compile(r"^ {0,3}(#{1,6})(?:[ \t]+(.*?))?(?:[ \t]+#+)?[ \t]*$")
FENCE = re.compile(r"^ {0,3}(`{3,}|~{3,})")
DELIM = re.compile(r"^[ \t]*\|?[ \t]*:?-+:?[ \t]*(?:\|[ \t]*:?-+:?[ \t]*)*\|?[ \t]*$")

def _lines(text):
    return text.lstrip("\ufeff").replace("\r\n", "\n").replace("\r", "\n").split("\n")

def _fm_end(lines):
    """Index of the closing '---', 0 when there is no frontmatter; ValueError if unclosed."""
    if not lines or lines[0].rstrip() != "---":
        return 0
    for i in range(1, len(lines)):
        if lines[i].rstrip() == "---":
            return i
    raise ValueError("frontmatter opened on line 1 is never closed")

def _scalar(raw):
    s = raw.strip()
    if s[:1] in ("'", '"'):
        if len(s) < 2 or s[-1] != s[0]:
            raise ValueError("unclosed quote: %s" % s)
        return json.loads(s) if s[0] == '"' else s[1:-1].replace("''", "'")
    s = re.sub(r"[ \t]+#.*$", "", s)
    if s[:1] in ("{", "&", "*", "!", "%", "@", "`"):
        raise ValueError("unsupported value: %s" % s)
    low = s.lower()
    if low in ("", "~", "null"):
        return None
    if low in ("true", "false"):
        return low == "true"
    return int(s) if re.fullmatch(r"[-+]?\d+", s) else s

def _inline_list(s):
    inner = s.strip()[1:-1].strip()
    if not inner:
        return []
    items, buf, quote = [], "", None
    for ch in inner:
        if quote:
            quote = None if ch == quote else quote
        elif ch in "\"'":
            quote = ch
        elif ch in "[]{}":
            raise ValueError("nested collections are not in the subset: %s" % s)
        elif ch == ",":
            items.append(_scalar(buf))
            buf = ""
            continue
        buf += ch
    if quote:
        raise ValueError("unclosed quote in list: %s" % s)
    return items + [_scalar(buf)]

def parse_frontmatter(text):
    """The frontmatter as a dict; {} when there is none. Raises ValueError when it does not parse."""
    lines = _lines(text)
    end = _fm_end(lines)
    out, i = {}, 1
    while i < end:
        line = lines[i]
        i += 1
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        m = KEY.match(line)
        if not m:
            raise ValueError("frontmatter line %d does not parse: %s" % (i, line.strip()))
        key, raw = m.group(1), (m.group(2) or "")
        if key in out:
            raise ValueError("duplicate frontmatter key: %s" % key)
        block = []
        while i < end and (lines[i][:1] in (" ", "\t") or not lines[i].strip()):
            block.append(lines[i])
            i += 1
        while block and not block[-1].strip():
            block.pop()
        if raw.startswith("[") and not block:
            if not raw.endswith("]"):
                raise ValueError("unclosed list for %s" % key)
            out[key] = _inline_list(raw)
        elif re.fullmatch(r"[|>][-+]?", raw):
            body = [b.strip() for b in block]
            out[key] = ("\n" if raw[0] == "|" else " ").join(body)
        elif not raw and block:
            if not all(b.strip().startswith("- ") or b.strip() == "-" for b in block if b.strip()):
                raise ValueError("only block lists of '- item' lines are in the subset (%s)" % key)
            out[key] = [_scalar(b.strip()[1:]) for b in block if b.strip()]
        elif block:
            raise ValueError("indented line after %s is not in the subset" % key)
        else:
            out[key] = _scalar(raw)
    return out

def _body(text):
    """(line number, line, inside a fence or the frontmatter) for every line."""
    lines = _lines(text)
    try:
        end = _fm_end(lines)
    except ValueError:
        end = 0
    out, fence = [], None
    for n, line in enumerate(lines, 1):
        m = FENCE.match(line)
        if n <= end + (1 if end else 0):
            out.append((n, line, True))
        elif fence:
            out.append((n, line, True))
            if m and m.group(1)[0] == fence[0] and len(m.group(1)) >= len(fence) and not line.strip(" `~"):
                fence = None
        elif m:
            fence = m.group(1)
            out.append((n, line, True))
        else:
            out.append((n, line, False))
    return out

def headings(text):
    """Every heading outside fences and frontmatter, as (level, text, line number)."""
    out = []
    for n, line, hidden in _body(text):
        m = None if hidden else HEADING.match(line)
        if m:
            out.append((len(m.group(1)), (m.group(2) or "").strip(), n))
    return out

def split_row(line):
    """Cells of one table line; '\\|' is a literal pipe and a pipe inside [[...]] does not split."""
    s = line.strip()
    s = s[1:] if s.startswith("|") else s
    s = s[:-1] if s.endswith("|") and not s.endswith("\\|") else s
    cells, buf, depth, i = [], "", 0, 0
    while i < len(s):
        two = s[i:i + 2]
        if two == "\\|":
            buf, i = buf + "|", i + 2
            continue
        if two in ("[[", "]]"):
            depth = depth + 1 if two == "[[" else max(depth - 1, 0)
            buf, i = buf + two, i + 2
            continue
        if s[i] == "|" and not depth:
            cells.append(buf.strip())
            buf = ""
        else:
            buf += s[i]
        i += 1
    return cells + [buf.strip()]

def tables(text):
    """Every pipe table: {heading, header, rows, line}. A table is a line with a pipe, then a
    delimiter row with as many cells, then the following lines that hold a pipe. Rows keep their
    own cell counts, so a caller can tell a ragged row; heading is the last heading above it."""
    body, out, heading, i = _body(text), [], "", 0
    while i < len(body):
        n, line, hidden = body[i]
        m = None if hidden else HEADING.match(line)
        if m:
            heading = (m.group(2) or "").strip()
        elif not hidden and "|" in line and i + 1 < len(body) and not body[i + 1][2] \
                and DELIM.match(body[i + 1][1]) and len(split_row(body[i + 1][1])) == len(split_row(line)):
            table = {"heading": heading, "header": split_row(line), "rows": [], "line": n}
            i += 2
            while i < len(body) and not body[i][2] and "|" in body[i][1] and body[i][1].strip() \
                    and not HEADING.match(body[i][1]):
                table["rows"].append(split_row(body[i][1]))
                i += 1
            out.append(table)
            continue
        i += 1
    return out

def section(text, heading):
    """The body under the first heading whose text equals heading, up to the next heading of the
    same or a higher level; "" when there is no such heading. Leading #s in heading are ignored."""
    want = heading.lstrip("#").strip()
    lines, found = _lines(text), headings(text)
    for k, (level, name, n) in enumerate(found):
        if name == want:
            stop = next((m for lv, _, m in found[k + 1:] if lv <= level), len(lines) + 1)
            return "\n".join(lines[n:stop - 1]).strip("\n")
    return ""

