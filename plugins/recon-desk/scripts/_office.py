"""Standard-library readers for CSV, DOCX, PPTX (with speaker notes), and XLSX files.

Purpose: let knowledge-work desks and recipes verify figures across real enterprise file shapes
  (.csv, .docx, .pptx, .xlsx, .md, .txt) using Python 3.9 standard library modules only.
Reads: only the single file path passed by the caller.
Writes: nothing.
Network: none
Exit codes: none; library module imported by desk and recipe scripts.
"""
import csv
import os
import re
import xml.etree.ElementTree as ET
import zipfile

SLIDE_RE = re.compile(r"^ppt/slides/slide(\d+)\.xml$")
SHEET_RE = re.compile(r"^xl/worksheets/sheet(\d+)\.xml$")
COL_RE = re.compile(r"^\$?([A-Za-z]+)")
MAX_MEMBER = 20000000  # bytes one archive member may unpack to
MAX_COLS = 16384  # columns in an .xlsx sheet
DTD_RE = re.compile(rb"<!(?:DOCTYPE|ENTITY)", re.I)
ENC_RE = re.compile(rb"<\?xml[^>]*?encoding\s*=\s*[\"']([^\"']*)", re.I)


def _member(zf, name):
    """One archive member's bytes; refuses one over the size cap, one with a DTD or entity, or an odd encoding."""
    info = zf.getinfo(name)
    if info.file_size > MAX_MEMBER:
        raise ValueError("refused %s: unpacks to %d bytes, over the %d cap" % (name, info.file_size, MAX_MEMBER))
    data = zf.read(info)
    flat = data.replace(b"\x00", b"")  # so a UTF-16 member is searched too
    enc = ENC_RE.search(flat[:400])
    if DTD_RE.search(flat) or (enc and enc.group(1).lower() not in (b"utf-8", b"utf-16", b"us-ascii")):
        raise ValueError("refused %s: holds <!DOCTYPE or <!ENTITY, or is neither UTF-8 nor UTF-16" % name)
    return data


def _run_text(elem):
    parts = []
    for n in elem.iter():
        loc = n.tag.rsplit("}", 1)[-1]
        if loc == "t" and n.text:
            parts.append(n.text)
        elif loc == "tab":
            parts.append("\t")
        elif loc in ("br", "cr"):
            parts.append("\n")
    return "".join(parts)


def _xml_texts(xml_bytes, local_tag):
    """Extract concatenated text runs under paragraphs matching local_tag ('p' or 'si')."""
    root = ET.fromstring(xml_bytes)
    suffix = "}" + local_tag
    lines = []
    for elem in root.iter():
        if elem.tag == local_tag or elem.tag.endswith(suffix):
            joined = _run_text(elem).strip()
            if joined:
                lines.append(joined)
    return lines


def _norm_zip(base_dir, target):
    raw = target.lstrip("/") if target.startswith("/") else (base_dir + "/" + target)
    out = []
    for seg in raw.split("/"):
        if seg == "..":
            if out:
                out.pop()
        elif seg and seg != ".":
            out.append(seg)
    return "/".join(out)


def _slide_notes_name(zf, names, num, has_rels):
    rname = "ppt/slides/_rels/slide%d.xml.rels" % num
    if rname in names:
        for rel in ET.fromstring(_member(zf, rname)).iter():
            if rel.tag.rsplit("}", 1)[-1] != "Relationship":
                continue
            rtype, target = rel.attrib.get("Type", ""), rel.attrib.get("Target", "")
            if target and (rtype.endswith("/notesSlide") or "notesSlides/" in target):
                cand = _norm_zip("ppt/slides", target)
                return cand if cand in names else ""
        return ""
    fallback = "ppt/notesSlides/notesSlide%d.xml" % num
    return fallback if not has_rels and fallback in names else ""


def _col_idx(ref):
    m = COL_RE.match(ref or "")
    if not m:
        return None
    idx = 0
    for ch in m.group(1).upper():
        idx = idx * 26 + (ord(ch) - ord("A") + 1)
        if idx > MAX_COLS:
            raise ValueError("refused cell %s: past column %d" % (ref[:12], MAX_COLS))
    return idx - 1


def read_csv_rows(path):
    """Return {'headers': [...], 'rows': [dict, ...]} from a UTF-8 CSV file."""
    with open(path, encoding="utf-8-sig", newline="") as fh:
        reader = csv.DictReader(fh)
        headers = [h.strip() for h in (reader.fieldnames or [])]
        rows = []
        for raw in reader:
            rows.append(dict((k.strip(), (v or "").strip()) for k, v in raw.items() if k is not None))
    return {"headers": headers, "rows": rows}


def read_docx(path):
    """Return paragraph lines from word/document.xml inside a .docx archive."""
    with zipfile.ZipFile(path, "r") as zf:
        if "word/document.xml" not in zf.namelist():
            return []
        return _xml_texts(_member(zf, "word/document.xml"), "p")


def read_pptx(path):
    """Return [{'slide': int, 'text': str, 'notes': str}] ordered by slide number."""
    slides = []
    with zipfile.ZipFile(path, "r") as zf:
        names = set(zf.namelist())
        has_rels = any(n.startswith("ppt/slides/_rels/") for n in names)
        matched = []
        for name in names:
            m = SLIDE_RE.match(name)
            if m:
                matched.append((int(m.group(1)), name))
        for num, sname in sorted(matched):
            body = "\n".join(_xml_texts(_member(zf, sname), "p"))
            nname = _slide_notes_name(zf, names, num, has_rels)
            notes = "\n".join(_xml_texts(_member(zf, nname), "p")) if nname else ""
            slides.append({"slide": num, "text": body, "notes": notes})
    return slides


def read_xlsx(path):
    """Return [{'sheet': str, 'rows': [[str, ...], ...]}] using sharedStrings and inline values."""
    with zipfile.ZipFile(path, "r") as zf:
        names = set(zf.namelist())
        shared = []
        if "xl/sharedStrings.xml" in names:
            root = ET.fromstring(_member(zf, "xl/sharedStrings.xml"))
            for si in root.iter():
                if si.tag == "si" or si.tag.endswith("}si"):
                    shared.append(_run_text(si))
        sheets = []
        matched = [(int(SHEET_RE.match(n).group(1)), n) for n in names if SHEET_RE.match(n)]
        for num, sname in sorted(matched):
            sroot = ET.fromstring(_member(zf, sname))
            rows = []
            for rnode in sroot.iter():
                if not (rnode.tag == "row" or rnode.tag.endswith("}row")):
                    continue
                vals = []
                for cnode in rnode:
                    if not (cnode.tag == "c" or cnode.tag.endswith("}c")):
                        continue
                    ctype = cnode.attrib.get("t", "")
                    val = ""
                    for child in cnode:
                        if child.tag == "v" or child.tag.endswith("}v"):
                            raw = (child.text or "").strip()
                            val = shared[int(raw)] if ctype == "s" and raw.isdigit() and int(raw) < len(shared) else raw
                        elif child.tag == "is" or child.tag.endswith("}is"):
                            val = _run_text(child)
                    col = _col_idx(cnode.attrib.get("r", ""))
                    if col is not None:
                        while len(vals) <= col:
                            vals.append("")
                        vals[col] = val
                    else:
                        vals.append(val)
                if any(vals):
                    rows.append(vals)
            sheets.append({"sheet": "sheet%d" % num, "rows": rows})
    return sheets


def read_text_any(path):
    """Extract plain UTF-8 text from .md, .txt, .csv, .docx, .pptx, or .xlsx."""
    ext = os.path.splitext(path)[1].lower()
    if ext == ".docx":
        return "\n".join(read_docx(path))
    if ext == ".pptx":
        return "\n\n".join(
            "[Slide %d]\n%s%s" % (s["slide"], s["text"], ("\n[Notes]\n" + s["notes"]) if s["notes"] else "")
            for s in read_pptx(path)
        )
    if ext == ".xlsx":
        return "\n\n".join(
            "[%s]\n%s" % (sh["sheet"], "\n".join(" | ".join(r) for r in sh["rows"]))
            for sh in read_xlsx(path)
        )
    with open(path, encoding="utf-8-sig", newline="") as fh:
        return fh.read()
