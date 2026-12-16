"""Safe Markdown-to-HTML renderer for Artifact Studio.

Purpose: render Markdown (headings with prefixed sec-* slug IDs, GFM pipe tables, task lists,
  GitHub-style alert callouts, code blocks with copy buttons, math, SVG diagrams, and validated
  base64 images) to offline HTML, running HTML sanitization strictly after placeholder restoration.
Reads: in-memory UTF-8 strings and optional asset dictionaries passed by lib/artpack.py.
Writes: nothing; returns (safe_html, toc_entries).
Network: none
Exit codes: none; library module.
"""
import html
import os
import re
import sys

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import artpack_sanitize as SAN  # noqa: E402
import md as M  # noqa: E402

ALERT_RE = re.compile(r"^\[!(NOTE|TIP|IMPORTANT|WARNING|CAUTION)\][ \t]*(.*)$", re.I)
B64_CLEAN_RE = re.compile(r"^[A-Za-z0-9+/=]+$")
HEADING_PREFIX = "sec-"
safe_url = SAN.safe_url
sanitize_html_fragment = SAN.sanitize_html_fragment


def _slug(text, seen):
    raw = re.sub(r"[^a-z0-9]+", "-", re.sub(r"[`*_~\[\]]+", "", text.lower())).strip("-") or "section"
    base = HEADING_PREFIX + raw
    n, cand = 1, base
    while cand in seen:
        n += 1
        cand = "%s-%d" % (base, n)
    seen.add(cand)
    return cand


def _emph(s):
    s = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", s)
    s = re.sub(r"(?<!\*)\*([^*\n]+)\*(?!\*)", r"<em>\1</em>", s)
    return re.sub(r"~~(.+?)~~", r"<del>\1</del>", s)


def _inline(text, assets):
    stash = []

    def hold(fragment):
        stash.append(fragment)
        return "\x00%d\x00" % (len(stash) - 1)

    s = re.sub(r"(`+)(.+?)\1", lambda m: hold("<code>%s</code>" % html.escape(m.group(2))), text or "")
    s = re.sub(r"\\\((.+?)\\\)|\$(?!\s)([^$\n]+?)(?<!\s)\$",
               lambda m: hold("<code>%s</code>" % html.escape(m.group(1) or m.group(2))), s)

    def img_rep(m):
        alt, target = html.escape(m.group(1), quote=True), m.group(2).strip()
        bname = os.path.basename(target.split("?")[0].split("#")[0])
        if assets and bname in assets:
            a = assets[bname]
            ext = os.path.splitext(bname)[1].lower()
            want_mime = SAN.IMAGE_MIMES.get(ext)
            b64 = re.sub(r"\s+", "", str(a.get("data_b64") or ""))
            if want_mime and a.get("mime") == want_mime and b64 and B64_CLEAN_RE.match(b64):
                return hold('<img src="data:%s;base64,%s" alt="%s" data-zoom="1" />' % (want_mime, b64, alt))
            return hold("[rejected image: %s]" % alt)
        u = safe_url(target, for_img=True)
        return hold('<img src="%s" alt="%s" data-zoom="1" />' % (html.escape(u, quote=True), alt)) if u else hold("[image: %s]" % alt)

    def lnk_rep(m):
        lbl, u = _emph(m.group(1)), safe_url(m.group(2).strip(), for_img=False)
        if not u and SAN.is_external(m.group(2)):
            return hold("%s (%s)" % (lbl, html.escape(m.group(2).strip())))
        if not u:
            return hold("<del>%s</del>" % lbl)
        return hold('<a href="%s" rel="noopener noreferrer">%s</a>' % (html.escape(u, quote=True), lbl))

    # Neither part may hold another "[" and both are bounded, so a long run of "[a](" is read once.
    s = re.sub(r"!\[([^\[\]]{0,1000})\]\(([^)\[]{1,2000})\)", img_rep, s)
    s = re.sub(r"\[([^\[\]]{1,1000})\]\(([^)\[]{1,2000})\)", lnk_rep, s)
    s = _emph(s)
    for idx in range(len(stash) - 1, -1, -1):
        s = s.replace("\x00%d\x00" % idx, stash[idx])
    return sanitize_html_fragment(s)


def render_markdown(md_text, assets=None):
    lines = M._lines(md_text or "")
    try:
        end_fm = M._fm_end(lines)
        i = end_fm + 1 if end_fm else 0
    except ValueError:
        i = 0
    out, toc, seen = [], [], set()
    while i < len(lines):
        ln = lines[i]
        if not ln.strip():
            i += 1
            continue
        fm = M.FENCE.match(ln)
        if fm:
            marker = fm.group(1)
            lang = ln[fm.end():].strip().split()[0].lower() if ln[fm.end():].strip() else ""
            buf, i = [], i + 1
            while i < len(lines) and not (M.FENCE.match(lines[i]) and lines[i].lstrip()[:1] == marker[0] and len(M.FENCE.match(lines[i]).group(1)) >= len(marker)):
                buf.append(lines[i])
                i += 1
            i += 1
            raw_block = "\n".join(buf)
            if lang == "svg" and "<svg" in raw_block.lower():
                out.append('<figure data-diagram="1">%s</figure>' % sanitize_html_fragment(raw_block))
            else:
                out.append('<div data-code="1"><div data-codebar="1"><span>%s</span><button type="button" data-copy="1">Copy</button></div><pre><code>%s</code></pre></div>' % (html.escape(lang or "text"), html.escape(raw_block)))
            continue
        if ln.strip().startswith("$$"):
            buf = [ln.strip()[2:]] if ln.strip() != "$$" else []
            if ln.strip() == "$$" or not ln.strip().endswith("$$"):
                i += 1
                while i < len(lines) and not lines[i].strip().endswith("$$"):
                    buf.append(lines[i])
                    i += 1
                if i < len(lines) and lines[i].strip()[:-2]:
                    buf.append(lines[i].strip()[:-2])
            i += 1
            out.append('<pre data-math="1">%s</pre>' % html.escape("\n".join(buf).strip()))
            continue
        hm = M.HEADING.match(ln)
        if hm:
            lv, txt = len(hm.group(1)), (hm.group(2) or "").strip()
            sl = _slug(txt, seen)
            toc.append((lv, txt, sl))
            out.append('<h%d id="%s">%s</h%d>' % (lv, sl, _inline(txt, assets), lv))
            i += 1
            continue
        if re.match(r"^ {0,3}(?:-\s*){3,}|^ {0,3}(?:\*\s*){3,}|^ {0,3}(?:_\s*){3,}$", ln.strip()):
            out.append("<hr />")
            i += 1
            continue
        if "|" in ln and i + 1 < len(lines) and M.DELIM.match(lines[i + 1]) and len(M.split_row(lines[i + 1])) == len(M.split_row(ln)):
            hdr, aligns = M.split_row(ln), M.split_row(lines[i + 1])
            al = [("center" if (c.startswith(":") and c.endswith(":")) else ("right" if c.endswith(":") else "left")) for c in aligns]
            i, rows = i + 2, []
            while i < len(lines) and "|" in lines[i] and lines[i].strip() and not M.HEADING.match(lines[i]):
                rows.append(M.split_row(lines[i]))
                i += 1
            ths = "".join('<th align="%s">%s</th>' % (al[k] if k < len(al) else "left", _inline(c, assets)) for k, c in enumerate(hdr))
            trs = "".join("<tr>" + "".join('<td align="%s">%s</td>' % (al[k] if k < len(al) else "left", _inline(c, assets)) for k, c in enumerate(r)) + "</tr>" for r in rows)
            out.append('<div data-table="1"><table><thead><tr>%s</tr></thead><tbody>%s</tbody></table></div>' % (ths, trs))
            continue
        if ln.lstrip().startswith(">"):
            qbuf = []
            while i < len(lines) and lines[i].lstrip().startswith(">"):
                qbuf.append(re.sub(r"^\s*>\s?", "", lines[i]))
                i += 1
            am = ALERT_RE.match(qbuf[0].strip()) if qbuf else None
            if am:
                kind = am.group(1).lower()
                rest = ([am.group(2)] if am.group(2) else []) + qbuf[1:]
                body_h = "<p>%s</p>" % _inline(" ".join(x.strip() for x in rest if x.strip()), assets) if rest else ""
                out.append('<aside data-callout="%s"><strong>%s</strong>%s</aside>' % (kind, kind.upper(), body_h))
            else:
                out.append("<blockquote><p>%s</p></blockquote>" % _inline(" ".join(x.strip() for x in qbuf if x.strip()), assets))
            continue
        lm = re.match(r"^(\s*)([-*+]|\d+[.)])\s+(.*)$", ln)
        if lm:
            ordered = lm.group(2)[0].isdigit()
            tag, items = ("ol" if ordered else "ul"), []
            while i < len(lines):
                m2 = re.match(r"^(\s*)([-*+]|\d+[.)])\s+(.*)$", lines[i])
                if not m2 or (m2.group(2)[0].isdigit() != ordered):
                    break
                tm = re.match(r"^\[([ xX])\]\s+(.*)$", m2.group(3))
                if tm:
                    chk = "&#9745;" if tm.group(1).lower() == "x" else "&#9744;"
                    items.append('<li data-task="1"><span>%s</span> %s</li>' % (chk, _inline(tm.group(2), assets)))
                else:
                    items.append("<li>%s</li>" % _inline(m2.group(3), assets))
                i += 1
            out.append("<%s>%s</%s>" % (tag, "".join(items), tag))
            continue
        pbuf = []
        while i < len(lines) and lines[i].strip() and not M.FENCE.match(lines[i]) and not M.HEADING.match(lines[i]) \
                and not lines[i].lstrip().startswith(">") and not re.match(r"^(\s*)([-*+]|\d+[.)])\s+", lines[i]):
            if "|" in lines[i] and i + 1 < len(lines) and M.DELIM.match(lines[i + 1]):
                break
            pbuf.append(lines[i].strip())
            i += 1
        if pbuf:
            cleaned_p = _inline(" ".join(pbuf), assets)
            if cleaned_p:
                out.append("<p>%s</p>" % cleaned_p)
    return "\n".join(out), toc
