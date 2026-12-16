"""tools/checks/coverage.py

Purpose: every rule says what enforces it. Every skill is named by a scenario or listed unmeasured in desk.json (and then shown
  under "Unmeasured" in the README, never in the desks table). Every rule in a SKILL.md Rules
  section carries [gate Gn], [stop Tn], [accept An] or [prompt]; each gate tag has a hook case
  that expects its code, each accept tag a broken selftest case, each stop tag a hook case or a
  broken case (REVIEW if neither); each [prompt] rule is restated under the desk README's
  non-empty "What the check cannot see".
Reads: plugins/*/skills/*/SKILL.md, plugins/*/README.md, evals/*/{desk.json, scenarios/,
  hook-cases/, selftest/}, README.md.
Writes: nothing.
Network: none
Exit codes: 0 no FAIL; 1 at least one FAIL; 2 the check crashed.
"""
import glob
import os
import re
import sys

sys.dont_write_bytecode = True  # leave no bytecode cache in the checkout
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _checklib as K  # noqa: E402

TAG = re.compile(r"\[(gate|stop|accept)\s+([A-Z]+\d+[a-z]?(?:\s*,\s*[A-Z]+\d+[a-z]?)*)\]|\[prompt\]")
ITEM = re.compile(r"^\s{0,3}([-*+]|\d+[.)])\s+")
STOP = set("about after again being could every first never other shall should their there these those through "
           "under where which while would without whose this that with from into only your have when what".split())


def content_words(text):
    return {w for w in re.findall(r"[a-z]{5,}", text.lower()) if w not in STOP}


def rule_items(md, text):
    """Text of each list item and table row under every heading that names rules."""
    items = []
    for _, name, _ in md.headings(text):
        if not re.search(r"\brules?\b", name, re.I):
            continue
        sec = md.section(text, name)
        for t in md.tables(sec):
            items += [" | ".join(r) for r in t["rows"]]
        current = None
        for line in sec.splitlines():
            if line.lstrip().startswith("|"):
                current = None
            elif ITEM.match(line):
                current = len(items)
                items.append(line)
            elif current is not None and line.strip() and line[:1] in (" ", "\t"):
                items[current] += " " + line.strip()
            elif not line.strip():
                current = None
    return items


def cannot_see(md, text):
    for _, name, _ in md.headings(text):
        if name.lower().startswith("what the check cannot see"):
            return [l for l in md.section(text, name).splitlines() if l.strip()]
    return None


def desk(rep, md, root, d, readme):
    plug, ev = os.path.join(root, "plugins", d), os.path.join(root, "evals", d)
    dj, err = K.load_json(os.path.join(ev, "desk.json"))
    status = dj.get("skills") if isinstance(dj, dict) and isinstance(dj.get("skills"), dict) else None
    if status is None:
        rep.fail("evals/%s/desk.json" % d, "CV-DESKJSON", err or "needs a skills map", "add {\"skills\": {\"<skill>\": \"measured\"}}")
        status = {}
    named = set()
    for f in sorted(glob.glob(os.path.join(ev, "scenarios", "*.json"))):
        s, _ = K.load_json(f)
        if isinstance(s, dict) and s.get("skill"):
            named.add(s["skill"])
    folders = sorted(n for n in os.listdir(os.path.join(plug, "skills"))) if os.path.isdir(os.path.join(plug, "skills")) else []
    for skill in sorted(set(status) | named | set(folders)):
        where = "plugins/%s/skills/%s/" % (d, skill)
        if skill not in folders:
            rep.fail(where, "CV-SKILL-UNKNOWN", "desk.json or a scenario names a skill with no folder", "fix the name or add the skill")
        elif skill not in named and status.get(skill) != "unmeasured":
            rep.fail(where, "CV-SKILL", "no scenario names this skill and desk.json does not list it unmeasured",
                     "add a scenario, key and golden, or list it as unmeasured")
        if status.get(skill) == "unmeasured" and skill in folders:
            block = readme.split("<!-- desks:start -->")[-1].split("<!-- desks:end -->")[0] if "<!-- desks:start -->" in readme else ""
            section = "\n".join(l for _, n, _ in md.headings(readme) if "unmeasured" in n.lower() for l in [md.section(readme, n)])
            if skill not in section or skill in block:
                rep.fail("README.md", "CV-UNMEASURED", "unmeasured skill %s must appear under Unmeasured and not in the desks table" % skill,
                         "list it under an Unmeasured heading only")
    cases = [K.load_json(f)[0] or {} for f in sorted(glob.glob(os.path.join(ev, "hook-cases", "*.json")))]
    case_codes = {str((c.get("expect") or {}).get("code")) for c in cases if isinstance(c, dict)}
    broken = {c for p in glob.glob(os.path.join(ev, "selftest", "*", "broken", "*"))  # A08 or A08+A12, then -note
              for c in re.findall(r"[A-Z]+\d+[a-z]?", os.path.basename(p).split("-")[0])}
    readme_desk = K.read(os.path.join(plug, "README.md")) or ""
    seen_lines = cannot_see(md, readme_desk)
    if seen_lines is None or not seen_lines:
        rep.fail("plugins/%s/README.md" % d, "CV-CANNOT-SEE", "no non-empty \"What the check cannot see\" section",
                 "list what no check here sees, including every [prompt] rule")
    done = set()
    for skill in folders:
        path = os.path.join(plug, "skills", skill, "SKILL.md")
        text, r = K.read(path) or "", "plugins/%s/skills/%s/SKILL.md" % (d, skill)
        items = rule_items(md, text)
        if not items:
            rep.fail(r, "CV-NO-RULES", "no Rules section with list items or table rows", "put the rules under a heading that says Rules")
        for item in items:
            tags = list(TAG.finditer(item))
            short = re.sub(r"\s+", " ", ITEM.sub("", item))[:70]
            if not tags:
                rep.fail(r, "CV-UNTAGGED", "rule %r names no enforcement" % short, "end it with [gate Gn], [stop Tn], [accept An] or [prompt]")
            for t in tags:
                codes = [c for c in (re.split(r"\s*,\s*", t.group(2)) if t.group(2) else []) if (skill, c) not in done]
                done |= {(skill, c) for c in codes}
                for c in codes:
                    if t.group(1) == "gate" and c not in case_codes:
                        rep.fail(r, "CV-GATE", "gate tag %s has no hook case that expects it" % c, "add evals/%s/hook-cases/<id>.json with expect.code %s" % (d, c))
                    elif t.group(1) == "accept" and c not in broken:
                        rep.fail(r, "CV-ACCEPT", "accept tag %s has no broken selftest case" % c, "add evals/%s/selftest/<scenario>/broken/%s/" % (d, c))
                    elif t.group(1) == "stop" and c not in case_codes and c not in broken:
                        rep.review(r, "CV-STOP", "stop tag %s has no hook case or broken case" % c, "add a Stop hook case that expects %s" % c)
                if t.group(0) == "[prompt]" and seen_lines:
                    words = content_words(TAG.sub("", item))
                    if not any(len(words & content_words(l)) >= 2 for l in seen_lines):
                        rep.fail("plugins/%s/README.md" % d, "CV-PROMPT", "the [prompt] rule %r is not restated under What the check cannot see" % short,
                                 "add a line there that names this rule as prompt-only")


def body(a, rep):
    root, md = a.root, K.lib_md()
    readme = K.read(os.path.join(root, "README.md")) or ""
    for d in K.desks(root):
        if os.path.isdir(os.path.join(root, "plugins", d)):
            desk(rep, md, root, d, readme)


if __name__ == "__main__":
    sys.exit(K.main("coverage", __doc__.split("\n")[2], body))
