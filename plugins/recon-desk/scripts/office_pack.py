"""Deterministic OpenXML (.xlsx, .docx, .pptx) compiler from synthetic JSON sources.

Purpose: build byte-identical .xlsx, .docx, and .pptx (with speaker notes) files inside a staged
  workspace from UTF-8 JSON specs so fixtures stay plain text in git while desks exercise real
  Office archives through _office.py.
Reads: <ws>/inputs/office-sources.json when present.
Writes: the workspace-relative .xlsx, .docx, and .pptx paths declared in office-sources.json.
Network: none
Exit codes: none; library module imported by new_job.py.
"""
import io
import json
import os
from xml.sax.saxutils import escape
import zipfile

ZIP_DT = (2026, 10, 1, 0, 0, 0)
W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
A_NS = "http://schemas.openxmlformats.org/drawingml/2006/main"
P_NS = "http://schemas.openxmlformats.org/presentationml/2006/main"
S_NS = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
R_NS = "http://schemas.openxmlformats.org/package/2006/relationships"
NOTES_REL = "http://schemas.openxmlformats.org/officeDocument/2006/relationships/notesSlide"


def _col_letters(idx):
    out = ""
    n = idx + 1
    while n > 0:
        n, rem = divmod(n - 1, 26)
        out = chr(65 + rem) + out
    return out


def _write_zip(dest, entries):
    if isinstance(dest, (str, bytes, os.PathLike)):
        os.makedirs(os.path.dirname(dest), exist_ok=True)
    with zipfile.ZipFile(dest, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for arcname, xml_text in sorted(entries.items()):
            info = zipfile.ZipInfo(filename=arcname, date_time=ZIP_DT)
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o644 << 16
            zf.writestr(info, xml_text.encode("utf-8"))


def build_docx(dest, paragraphs):
    body = "".join("<w:p><w:r><w:t>%s</w:t></w:r></w:p>" % escape(str(p)) for p in paragraphs)
    doc = '<?xml version="1.0" encoding="UTF-8"?><w:document xmlns:w="%s"><w:body>%s</w:body></w:document>' % (W_NS, body)
    _write_zip(dest, {"word/document.xml": doc})


def build_pptx(dest, slides):
    entries = {}
    for idx, sl in enumerate(slides, 1):
        lines = sl.get("lines") or []
        ps = "".join("<a:p><a:r><a:t>%s</a:t></a:r></a:p>" % escape(str(x)) for x in lines)
        entries["ppt/slides/slide%d.xml" % idx] = (
            '<?xml version="1.0" encoding="UTF-8"?><p:sld xmlns:p="%s" xmlns:a="%s">'
            "<p:cSld><p:spTree><p:sp><p:txBody>%s</p:txBody></p:sp></p:spTree></p:cSld></p:sld>" % (P_NS, A_NS, ps)
        )
        notes = sl.get("notes") or []
        if notes:
            nps = "".join("<a:p><a:r><a:t>%s</a:t></a:r></a:p>" % escape(str(x)) for x in notes)
            nname = "notesSlide%d.xml" % idx
            entries["ppt/notesSlides/" + nname] = (
                '<?xml version="1.0" encoding="UTF-8"?><p:notes xmlns:p="%s" xmlns:a="%s">'
                "<p:cSld><p:spTree><p:sp><p:txBody>%s</p:txBody></p:sp></p:spTree></p:cSld></p:notes>" % (P_NS, A_NS, nps)
            )
            entries["ppt/slides/_rels/slide%d.xml.rels" % idx] = (
                '<?xml version="1.0" encoding="UTF-8"?><Relationships xmlns="%s">'
                '<Relationship Id="rId1" Type="%s" Target="../notesSlides/%s"/></Relationships>' % (R_NS, NOTES_REL, nname)
            )
        else:
            entries["ppt/slides/_rels/slide%d.xml.rels" % idx] = (
                '<?xml version="1.0" encoding="UTF-8"?><Relationships xmlns="%s"></Relationships>' % R_NS
            )
    _write_zip(dest, entries)


def build_xlsx(dest, sheets):
    shared, s_idx, entries = [], {}, {}
    for s_no, sh in enumerate(sheets, 1):
        row_xml = []
        for r_no, row in enumerate(sh.get("rows") or [], 1):
            cells = []
            for c_no, val in enumerate(row):
                sval = str(val)
                if sval not in s_idx:
                    s_idx[sval] = len(shared)
                    shared.append(sval)
                ref = "%s%d" % (_col_letters(c_no), r_no)
                cells.append('<c r="%s" t="s"><v>%d</v></c>' % (ref, s_idx[sval]))
            row_xml.append('<row r="%d">%s</row>' % (r_no, "".join(cells)))
        entries["xl/worksheets/sheet%d.xml" % s_no] = (
            '<?xml version="1.0" encoding="UTF-8"?><worksheet xmlns="%s"><sheetData>%s</sheetData></worksheet>'
            % (S_NS, "".join(row_xml))
        )
    sis = "".join("<si><t>%s</t></si>" % escape(s) for s in shared)
    entries["xl/sharedStrings.xml"] = '<?xml version="1.0" encoding="UTF-8"?><sst xmlns="%s">%s</sst>' % (S_NS, sis)
    _write_zip(dest, entries)


def _safe_dest(root, rel):
    parts = str(rel or "").replace("\\", "/").split("/")
    if not rel or str(rel).startswith("/") or ".." in parts:
        raise ValueError("unsafe office output path: %r" % (rel,))
    full = os.path.join(root, *parts)
    real_root = os.path.realpath(root)
    real_parent = os.path.realpath(os.path.dirname(full)) if os.path.exists(os.path.dirname(full)) else real_root
    if real_parent != real_root and not real_parent.startswith(real_root + os.sep):
        raise ValueError("office output path leaves workspace: %r" % (rel,))
    return full


def compile_in_memory(root, spec_rel="inputs/office-sources.json"):
    spec_path = os.path.join(root, *spec_rel.split("/"))
    if not os.path.isfile(spec_path):
        return {}
    with open(spec_path, encoding="utf-8") as fh:
        spec = json.load(fh)
    out = {}
    for item in spec.get("files") or []:
        buf = io.BytesIO()
        kind = item["kind"]
        if kind == "docx":
            build_docx(buf, item.get("paragraphs") or [])
        elif kind == "pptx":
            build_pptx(buf, item.get("slides") or [])
        elif kind == "xlsx":
            build_xlsx(buf, item.get("sheets") or [])
        buf.seek(0)
        out[item["path"]] = buf
    return out


def compile_sources(root, spec_rel="inputs/office-sources.json"):
    spec_path = os.path.join(root, *spec_rel.split("/"))
    if not os.path.isfile(spec_path):
        return []
    with open(spec_path, encoding="utf-8") as fh:
        spec = json.load(fh)
    built = []
    for item in spec.get("files") or []:
        rel, kind = item["path"], item["kind"]
        dest = _safe_dest(root, rel)
        if kind == "docx":
            build_docx(dest, item.get("paragraphs") or [])
        elif kind == "pptx":
            build_pptx(dest, item.get("slides") or [])
        elif kind == "xlsx":
            build_xlsx(dest, item.get("sheets") or [])
        else:
            raise ValueError("unknown office file kind: %r" % (kind,))
        built.append(rel)
    return built
