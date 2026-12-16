"""Strict HTML allowlist sanitizer, tag balancer, and image MIME table for Artifact Studio.

Purpose: strip active scripts, raw-text tags (title, textarea, noscript, style, iframe), class and
  id attributes, stray end tags, inline event handlers, and unsafe URL schemes from body fragments.
Reads: in-memory UTF-8 strings passed by lib/artpack_md.py.
Writes: nothing; returns balanced, sanitized HTML strings.
Network: none
Exit codes: none; library module.
"""
import html
from html.parser import HTMLParser
import os
import re
import sys

sys.dont_write_bytecode = True

IMAGE_MIMES = {
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".gif": "image/gif",
    ".webp": "image/webp",
}
ALLOWED_MIMES = frozenset(IMAGE_MIMES.values())

SAFE_TAGS = {
    "p", "br", "hr", "h1", "h2", "h3", "h4", "h5", "h6", "strong", "b", "em", "i", "code", "pre",
    "blockquote", "ul", "ol", "li", "table", "thead", "tbody", "tr", "th", "td", "a", "img", "span",
    "div", "details", "summary", "sup", "sub", "del", "kbd", "svg", "g", "path", "rect", "circle",
    "line", "polyline", "polygon", "text", "defs", "marker",
}
DROP_VOID = {"meta", "link", "base", "input", "embed", "param", "source", "track", "wbr", "area", "col"}
DROP_CONTENT = {
    "script", "style", "title", "textarea", "noscript", "iframe", "noembed", "noframes", "xmp",
    "plaintext", "object", "applet", "form", "foreignobject", "template", "head", "html", "body",
}
RAW_NEVER_SELFCLOSE = {"script", "style", "title", "textarea", "noscript", "iframe", "noembed", "noframes", "xmp", "plaintext"}
VOID_TAGS = {"br", "hr", "img"}
SAFE_ATTRS = {
    "*": {"title", "role", "aria-label"},
    "a": {"href", "rel"},
    "img": {"src", "alt", "width", "height", "data-zoom"},
    "th": {"align"},
    "td": {"align"},
    "svg": {"viewBox", "viewbox", "width", "height", "xmlns", "fill", "stroke"},
    "g": {"transform", "fill", "stroke"},
    "path": {"d", "fill", "stroke", "stroke-width", "marker-end"},
    "rect": {"x", "y", "width", "height", "rx", "ry", "fill", "stroke", "stroke-width"},
    "circle": {"cx", "cy", "r", "fill", "stroke"},
    "line": {"x1", "y1", "x2", "y2", "stroke", "stroke-width", "marker-end"},
    "polyline": {"points", "fill", "stroke"},
    "polygon": {"points", "fill", "stroke"},
    "text": {"x", "y", "font-size", "font-weight", "fill", "text-anchor"},
    "marker": {"viewBox", "viewbox", "refX", "refx", "refY", "refy", "markerWidth", "markerHeight", "orient"},
}
SAFE_DATA_IMG = re.compile(r"^data:image/(?:png|jpeg|gif|webp);base64,[A-Za-z0-9+/=]+$", re.I)


def mime_for_filename(name):
    ext = os.path.splitext(name or "")[1].lower()
    if ext not in IMAGE_MIMES:
        raise ValueError("unsupported image extension for %r; allowed: %s" % (name, ", ".join(sorted(IMAGE_MIMES))))
    return IMAGE_MIMES[ext]


def _compact(raw):
    """A URL as a browser reads it: no control characters or spaces, and a backslash is a slash."""
    return re.sub(r"[\x00-\x20]+", "", html.unescape(raw or "")).lower().replace("\\", "/")


def is_external(raw):
    """True for a web or network-share address, which the page shows as plain text and never links."""
    return _compact(raw).startswith(("https:", "http:", "//"))


def safe_url(raw, for_img=False):
    u, compact = html.unescape(raw or "").strip(), _compact(raw)
    if not compact or is_external(raw):
        return ""
    if for_img and SAFE_DATA_IMG.match(re.sub(r"\s+", "", u)):
        return re.sub(r"\s+", "", u)
    if compact.startswith(("#", "./", "../")) or (":" not in compact and not compact.startswith("//")):
        return u
    if compact.startswith("mailto:") and not for_img:
        return u
    return ""


class _Sanitizer(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=False)
        self.out, self.stack, self.drop_stack = [], [], []

    def handle_starttag(self, tag, attrs):
        self._open(tag, attrs, closed=False)

    def handle_startendtag(self, tag, attrs):
        self._open(tag, attrs, closed=True)

    def _open(self, tag, attrs, closed):
        low = tag.lower()
        if low in DROP_VOID:
            return
        if low in DROP_CONTENT:
            if not closed or low in RAW_NEVER_SELFCLOSE:
                self.drop_stack.append(low)
            return
        if self.drop_stack or low not in SAFE_TAGS:
            return
        allowed = SAFE_ATTRS.get("*", set()) | SAFE_ATTRS.get(low, set())
        kept = []
        for k, v in attrs:
            kl = (k or "").lower()
            if kl in ("id", "class", "style", "name") or kl.startswith("on") or (k not in allowed and kl not in allowed):
                continue
            val = v or ""
            if kl in ("href", "src"):
                val = safe_url(val, for_img=(low == "img"))
                if not val:
                    continue
            kept.append('%s="%s"' % (kl if kl != "viewbox" else "viewBox", html.escape(val, quote=True)))
        is_void = closed or (low in VOID_TAGS)
        self.out.append("<%s%s%s>" % (low, (" " + " ".join(kept)) if kept else "", " /" if is_void else ""))
        if not is_void:
            self.stack.append(low)

    def handle_endtag(self, tag):
        low = tag.lower()
        if low in DROP_CONTENT:
            if low in self.drop_stack:
                while self.drop_stack:
                    if self.drop_stack.pop() == low:
                        break
            return
        if self.drop_stack or low in VOID_TAGS or low not in SAFE_TAGS or low not in self.stack:
            return
        while self.stack:
            top = self.stack.pop()
            self.out.append("</%s>" % top)
            if top == low:
                break

    def handle_data(self, data):
        if not self.drop_stack:
            self.out.append(html.escape(data, quote=False))

    def handle_entityref(self, name):
        if not self.drop_stack:
            self.out.append("&%s;" % name)

    def handle_charref(self, name):
        if not self.drop_stack:
            self.out.append("&#%s;" % name)


def sanitize_html_fragment(raw):
    p = _Sanitizer()
    p.feed(raw or "")
    p.close()
    while p.stack:
        p.out.append("</%s>" % p.stack.pop())
    return "".join(p.out)
