"""Stop hook for Recipe 01 (Verified Filing Desk).

Purpose: verify on the lead's final stop that at most 3 files changed, 00 - Architecture Index.md
  was updated without losing rows, YAML frontmatter and wikilinks resolve, and _Log.md grew append-only.
Reads: the Stop JSON payload on stdin, workspace .md files, and .agents/baseline_manifest.json.
Writes: .agents/state/stop-count on refusal; prints a continue JSON object on failure or nothing when clean.
Network: none
Exit codes: 0 always; internal errors fail open on Stop.
"""
import hashlib
import json
import os
import re
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _gate as G  # noqa: E402

WIKILINK_RE = re.compile(r"\[\[([^\]|#^]+)(?:[#\^][^\]|]*)?(?:\\?\|[^\]]*)?\]\]")
FENCE_RE = re.compile(r"^ {0,3}(`{3,}|~{3,})")
LOG_ENTRY_RE = re.compile(r"^## \[\d{4}-\d{2}-\d{2}\]\s+\S+[\s\S]*?\n\S+", re.M)


def prose_without_code(text):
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
        out.append(re.sub(r"(`+)(.+?)\1", " ", line))
    return "\n".join(out)


def sha256_file(path):
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def _strip_frontmatter(text):
    if text.startswith("---\n") and "\n---\n" in text[4:]:
        return text[text.index("\n---\n", 4) + 5:]
    return text


def check_workspace(ws):
    md_rel_lower, md_base_lower, md_files, cur_hashes = set(), set(), [], {}
    for root, dirs, files in os.walk(ws):
        dirs[:] = [d for d in dirs if not d.startswith(".")]
        for fn in files:
            if fn.startswith("."):
                continue
            full = os.path.join(root, fn)
            rel = os.path.relpath(full, ws).replace(os.sep, "/")
            cur_hashes[rel] = sha256_file(full)
            if fn.endswith(".md"):
                md_rel_lower.add(rel[:-3].lower())
                md_base_lower.add(fn[:-3].lower())
                md_files.append((rel, full))

    errors = []
    manifest_path = os.path.join(ws, ".agents", "baseline_manifest.json")
    if os.path.isfile(manifest_path):
        with open(manifest_path, encoding="utf-8") as f:
            base_hashes = json.load(f)
        missing = sorted(set(base_hashes) - set(cur_hashes))
        added = sorted(set(cur_hashes) - set(base_hashes))
        if missing or added:
            errors.append("[FS-PATHS] Baseline files cannot be deleted or added (missing=%s, added=%s)." % (missing, added))
        prot = [p for p in sorted(base_hashes) if (p.lower().startswith("inbox/") or p.lower() in ("inbox", "agents.md", "gemini.md")) and cur_hashes.get(p) != base_hashes[p]]
        if prot:
            errors.append("[FS-SCOPE] Protected input or rule file(s) modified: %s." % ", ".join(prot))
        changed = sorted(p for p in set(base_hashes) | set(cur_hashes) if base_hashes.get(p) != cur_hashes.get(p))
        if len(changed) > 3:
            errors.append("[FS-PATHS] At most 3 files may change (note, index, _Log.md); found %d: %s." % (len(changed), changed))
        note_changed = [p for p in changed if p not in ("00 - Architecture Index.md", "_Log.md") and not p.lower().startswith("inbox/") and p.lower() not in ("agents.md", "gemini.md")]
        if not note_changed:
            errors.append("[FS-NOTE] No section note was updated; merge verified findings into an existing note.")
        if "00 - Architecture Index.md" not in changed:
            errors.append("[FS-INDEX] '00 - Architecture Index.md' must be updated alongside the merged section note.")

    section_notes = []
    idx_cleaned = ""
    for rel, full in sorted(md_files):
        if rel.lower().startswith("inbox/"):
            continue
        with open(full, encoding="utf-8") as f:
            text = f.read()
        if rel not in ("_Log.md", "AGENTS.md", "GEMINI.md"):
            if not text.startswith("---\n") or "\n---\n" not in text[4:]:
                errors.append("[FS-FM] %s: missing or broken YAML frontmatter." % rel)
            else:
                fm_block = text[4:text.index("\n---\n", 4)]
                if "updated:" not in fm_block:
                    errors.append("[FS-FM-KEYS] %s: frontmatter must retain an 'updated:' field." % rel)
        if rel in ("_Log.md", "AGENTS.md", "GEMINI.md"):
            continue
        cleaned = prose_without_code(text)
        body_only = prose_without_code(_strip_frontmatter(text)).strip()
        if rel == "00 - Architecture Index.md":
            idx_cleaned = body_only
        else:
            section_notes.append(os.path.basename(rel)[:-3])
            if len(body_only) < 20:
                errors.append("[FS-EMPTY] %s: note body cannot be empty." % rel)
        for m in WIKILINK_RE.finditer(cleaned):
            raw_t = m.group(1).strip().rstrip("\\")
            key = raw_t[:-3].lower() if raw_t.lower().endswith(".md") else raw_t.lower()
            ok = (key in md_rel_lower) if "/" in key else (key in md_base_lower)
            if not ok:
                errors.append("[FS-LINK] %s: unresolved wikilink [[%s]]. Keep unresolved references as plain text." % (rel, raw_t))

    idx_path = os.path.join(ws, "00 - Architecture Index.md")
    if not os.path.isfile(idx_path):
        errors.append("[FS-INDEX] '00 - Architecture Index.md' is missing.")
    else:
        for nbase in section_notes:
            row_pat = re.compile(r"^\|[^\n]*\[\[\s*%s(?:\.md)?(?:\|[^\]]*)?\s*\]\][^\n]*\|" % re.escape(nbase), re.I | re.M)
            if not row_pat.search(idx_cleaned):
                errors.append("[FS-INDEX-ROWS] '00 - Architecture Index.md' lost its table row for [[%s]]." % nbase)

    log_path = os.path.join(ws, "_Log.md")
    base_log_path = os.path.join(ws, ".agents", "baseline_log.txt")
    if not os.path.isfile(log_path):
        errors.append("[FS-LOG] _Log.md is missing.")
    elif os.path.isfile(base_log_path):
        with open(log_path, encoding="utf-8") as f:
            log_text = f.read()
        with open(base_log_path, encoding="utf-8") as f:
            base_text = f.read()
        if not log_text.startswith(base_text):
            errors.append("[FS-LOG] _Log.md earlier entries were modified or reordered; _Log.md is strictly append-only.")
        tail = re.sub(r"<!--[\s\S]*?(?:-->|\Z)", "", log_text[len(base_text):]).lstrip("\n")
        if not LOG_ENTRY_RE.search(tail):
            errors.append("[FS-LOG-APPEND] _Log.md has no new '## [YYYY-MM-DD] <area> | <summary>' session entry with body text appended.")
    return errors


def main():
    payload = None
    try:
        payload = G.read_payload()
        ws = G.find_ws(payload)
        if ws is None or not G.should_check_stop(payload, ws):
            return 0
        errors = check_workspace(ws)
        if errors:
            return G.emit_stop(ws, "Filing verification failed:\n" + "\n".join(errors))
    except Exception:
        if isinstance(payload, dict) and payload.get("strictVerify"):
            raise
    return 0


if __name__ == "__main__":
    sys.exit(main())
