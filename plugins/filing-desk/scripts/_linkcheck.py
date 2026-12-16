#!/usr/bin/env python3
"""Wikilink and relative-link checker; plugins carry a byte-identical copy as scripts/_linkcheck.py.
Purpose: list every link in a folder of notes that does not resolve, in process through scan()
  or from the command line. Derived from the link checker in a demo set of notes I wrote earlier.
Reads: every .md file under the root, except hidden folders, tools/ and (by default) Inbox/.
Writes: nothing; the command line prints one line per unresolved link and a summary.
Network: none
Exit codes: 0 every link resolves; 1 at least one does not; 2 usage error.

A wikilink resolves when its target matches, ignoring case, a note's filename without .md, or a
path relative to the root with or without .md. Aliases (|), headings (#) and block references (^)
are stripped first. A relative Markdown link [text](path) resolves when the file or folder exists,
relative to the linking note (or to the root, for a leading /). URLs, mail links and #anchors are
skipped. Links inside fenced code blocks and inline code are ignored.
"""
import argparse
import os
import re
import sys

LINK_RE = re.compile(r"!?\[\[([^\]]+?)\]\]")
MDLINK_RE = re.compile(r"!?\[[^\]]*\]\(\s*(<[^>]*>|[^)\s]+)(?:\s+\"[^\"]*\")?\s*\)")
INLINE_CODE_RE = re.compile(r"`[^`]*`")
SCHEME_RE = re.compile(r"^[A-Za-z][A-Za-z0-9+.-]*:")
SKIP_DIRS = ("tools", "node_modules")


def _walk(root, skip_dirs):
    """Root-relative POSIX paths of every .md file outside hidden and skipped folders, sorted."""
    out = []
    for folder, dirs, files in os.walk(root):
        dirs[:] = [d for d in dirs if not d.startswith(".") and d not in skip_dirs]
        rel = os.path.relpath(folder, root)
        for name in files:
            if name.endswith(".md"):
                out.append(name if rel == "." else os.path.join(rel, name).replace(os.sep, "/"))
    return sorted(out)


def _index(paths):
    """Every name a wikilink may use, lower-cased: basenames and root-relative paths."""
    names = set()
    for rel in paths:
        names.add(rel.rsplit("/", 1)[-1][:-3].lower())
        names.add(rel[:-3].lower())
        names.add(rel.lower())
    return names


def link_target(raw):
    target = raw.split("|", 1)[0].rstrip("\\")  # a table writes [[a\|b]]
    target = target.split("#", 1)[0]
    target = target.split("^", 1)[0]
    return target.strip()


def _unquote(s):
    if "%" not in s:
        return s
    raw = re.sub(rb"%([0-9A-Fa-f]{2})", lambda m: bytes([int(m.group(1), 16)]), s.encode("utf-8"))
    return raw.decode("utf-8", "replace")


def _relative_ok(root, note, target):
    """None when the link is skipped, else whether its file or folder exists inside the root."""
    target = target[1:-1] if target.startswith("<") else target
    if not target or target.startswith("#") or target.startswith("//") or SCHEME_RE.match(target):
        return None
    path = _unquote(re.split(r"[#?]", target, 1)[0])
    if not path:
        return None
    base = root if path.startswith("/") else os.path.join(root, os.path.dirname(note))
    full = os.path.normpath(os.path.join(base, path.lstrip("/")))
    inside = os.path.relpath(full, root).split(os.sep)[0] != ".."
    return inside and os.path.exists(full)


def scan(root, include_inbox=False, relative=True, skip_dirs=SKIP_DIRS):
    """{"links": count, "files": count, "unresolved": [(path, line, target)]}, path root-relative."""
    root = os.path.abspath(root)
    every = _walk(root, skip_dirs)
    names = _index(every)
    files = [p for p in every if include_inbox or p.split("/", 1)[0] != "Inbox" or "/" not in p]
    unresolved, total = [], 0
    for rel in files:
        in_fence = False
        with open(os.path.join(root, rel), encoding="utf-8", errors="replace") as f:
            text = f.read()
        for lineno, line in enumerate(text.splitlines(), 1):
            if line.strip().startswith("```"):
                in_fence = not in_fence
                continue
            if in_fence:
                continue
            bare = INLINE_CODE_RE.sub("", line)
            for match in LINK_RE.finditer(bare):
                total += 1
                target = link_target(match.group(1))
                if not target:
                    continue  # [[#heading]] inside the same note
                key = target.lower()
                key = key[:-3] if key.endswith(".md") else key
                if key in names or key + ".md" in names:
                    continue
                unresolved.append((rel, lineno, target))
            for match in MDLINK_RE.finditer(LINK_RE.sub("", bare)) if relative else ():
                ok = _relative_ok(root, rel, match.group(1))
                if ok is None:
                    continue
                total += 1
                if not ok:
                    unresolved.append((rel, lineno, match.group(1)))
    return {"links": total, "files": len(files), "unresolved": unresolved}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--all", action="store_true", help="include Inbox/ in the scan")
    parser.add_argument("--root", default=".", help="folder of notes to scan (default: the current folder)")
    parser.add_argument("--wikilinks-only", action="store_true", help="skip relative Markdown links")
    args = parser.parse_args(argv)
    if not os.path.isdir(args.root):
        parser.error("not a folder: %s" % args.root)
    result = scan(args.root, include_inbox=args.all, relative=not args.wikilinks_only)
    for rel, lineno, target in result["unresolved"]:
        print("%s:%d: %s" % (rel, lineno, target))
    scope = "including Inbox" if args.all else "Inbox skipped"
    print("linkcheck: %d links in %d files, %d unresolved (%s)"
          % (result["links"], result["files"], len(result["unresolved"]), scope))
    return 1 if result["unresolved"] else 0


if __name__ == "__main__":
    sys.exit(main())
