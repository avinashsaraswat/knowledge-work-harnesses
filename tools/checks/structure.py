"""tools/checks/structure.py

Purpose: mirror the plugin validator rules this build was seen to apply, plus the repo's own
  rules: agents read only, hooks ship off and nothing loads on clone, no answer key
  reaches a plugin or a fixture, and no file follows another ecosystem's evaluation or
  receipt format (by file name, or a JSON object holding both skill_name and evals).
Reads: plugins/*/, tools/probe/*/ and template/plugin/ (plugin folders), evals/*/key/ and the
  fixtures, and every folder and file name in the repo.
Writes: nothing.
Network: none
Exit codes: 0 no FAIL; 1 at least one FAIL; 2 the check crashed.
"""
import hashlib
import os
import re
import sys

sys.dont_write_bytecode = True  # leave no bytecode cache in the checkout
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _checklib as K  # noqa: E402
import _structure_parts as P  # noqa: E402

NAME = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
MARK = P.MARK
FIELDS = {"name", "displayName", "version", "description", "logo", "suggestedPrompts", "disabled", "skills"}
NEVER = {"commands": "plugins load no commands folder; make each command a skill",
         "workflows": "plugins load no Markdown workflows; make each one a skill",
         "hooks/hooks.json": "plugin hooks load only from hooks.json at the plugin root",
         "mcp_config.json": "this repo ships no MCP servers"}
NO_LOAD_DIRS = {".agents", ".agent", "_agents", "_agent"}
NO_LOAD_FILES = P.NO_LOAD_FILES
FOREIGN_FORMAT = {"evals.json", "grading.json", "benchmark.json", "timing.json"}


def plugin_dirs(root):
    out = []
    for top, kind in (("plugins", "desk"), (os.path.join("tools", "probe"), "probe")):
        d = os.path.join(root, top)
        for n in sorted(os.listdir(d)) if os.path.isdir(d) else []:
            if os.path.isdir(os.path.join(d, n)) and (kind == "desk" or os.path.exists(os.path.join(d, n, "plugin.json"))):
                out.append((os.path.join(d, n), kind))
    if os.path.isdir(os.path.join(root, "template", "plugin")):
        out.append((os.path.join(root, "template", "plugin"), "template"))
    rdir = os.path.join(root, "recipes")
    for n in sorted(os.listdir(rdir)) if os.path.isdir(rdir) else []:
        ab = os.path.join(rdir, n, "agents-bundle")
        if os.path.isdir(ab):
            out.append((ab, "recipe"))
    return out


def manifest(rep, root, pdir, kind):
    path, r = os.path.join(pdir, "plugin.json"), K.rel(root, os.path.join(pdir, "plugin.json"))
    m, err = K.load_json(path)
    if err or not isinstance(m, dict):
        rep.fail(r, "STR-MANIFEST", "plugin.json at the plugin root: %s" % (err or "not an object"),
                 "put a JSON object with name and description at the plugin root")
        return
    for k in sorted(set(m) - FIELDS):
        rep.fail(r, "STR-FIELD", "field %s is unknown or discarded" % k, "remove it; allowed: %s" % ", ".join(sorted(FIELDS)))
    name, folder = m.get("name"), os.path.basename(pdir)
    if kind != "template" and (not isinstance(name, str) or not NAME.match(name) or len(name) > 64):
        rep.fail(r, "STR-NAME", "name %r is not lowercase words joined by single hyphens, 64 characters at most" % (name,),
                 "use a name such as <job>-desk")
    elif kind != "template" and name != folder:
        rep.fail(r, "STR-NAME-FOLDER", "name %r differs from its folder %r" % (name, folder), "rename one to match the other")
    if not isinstance(m.get("description"), str) or not m["description"].strip():
        rep.fail(r, "STR-DESC", "no description", "add one sentence on the job")
    prompts = m.get("suggestedPrompts", [])
    if not isinstance(prompts, list) or len(prompts) > 3 or not all(isinstance(p, str) for p in prompts):
        rep.fail(r, "STR-PROMPTS", "suggestedPrompts must be a list of at most 3 strings", "trim the list")
    if "disabled" in m and not isinstance(m["disabled"], bool):
        rep.fail(r, "STR-FIELD", "disabled must be true or false", "use a JSON boolean")
    logo = m.get("logo")
    if logo is not None and not (isinstance(logo, str) and logo.lower().endswith((".png", ".svg", ".jpg", ".jpeg", ".webp"))
                                 and os.path.isfile(os.path.join(pdir, logo))):
        rep.fail(r, "STR-LOGO", "logo %r is not an existing png, svg, jpg or webp file" % (logo,), "fix the path or drop logo")


def skills(rep, md, root, pdir, kind):
    sk = os.path.join(pdir, "skills")
    for d in sorted(os.listdir(sk)) if os.path.isdir(sk) else []:
        path = os.path.join(sk, d, "SKILL.md")
        if not os.path.isfile(path):
            rep.fail(K.rel(root, os.path.join(sk, d)), "STR-SKILL-MISSING", "no SKILL.md here", "add skills/%s/SKILL.md or remove the folder" % d)
            continue
        fm, body = P.frontmatter(rep, md, root, path, "STR-SKILL-FM")
        r = K.rel(root, path)
        if fm is None:
            continue
        if kind != "template" and fm.get("name") != d:
            rep.fail(r, "STR-SKILL-NAME", "name %r differs from its folder %r" % (fm.get("name"), d), "make name equal the folder name")
        if not isinstance(fm.get("description"), str) or not fm["description"].strip():
            rep.fail(r, "STR-SKILL-DESC", "no description; the model uses it to decide when to load the skill", "add a description")
        if len(body.encode("utf-8")) > 20000:
            rep.fail(r, "STR-SKILL-SIZE", "body is %d bytes; the limit here is 20000" % len(body.encode("utf-8")),
                     "move detail into references/")


def body(a, rep):
    root, md = a.root, K.lib_md()
    if MARK.search(os.path.basename(root)):
        rep.fail(".", "STR-MARK", "the repo folder name carries a product mark", "rename the repo")
    for pdir, kind in plugin_dirs(root):
        if kind != "recipe":
            manifest(rep, root, pdir, kind)
        skills(rep, md, root, pdir, kind)
        P.agents(rep, md, root, pdir, kind)
        P.rules(rep, md, root, pdir)
        P.hooks(rep, root, pdir)
        for sub, why in sorted(NEVER.items()):
            if os.path.exists(os.path.join(pdir, sub)):
                rep.fail(K.rel(root, os.path.join(pdir, sub)), "STR-NEVER", why, "remove it")
        for f in K.walk(root, K.rel(root, pdir)):
            if MARK.search(f[len(K.rel(root, pdir)):]):
                rep.fail(f, "STR-MARK", "a file or folder name carries a product mark", "name it after the job")
            text = K.read(os.path.join(root, f)) if kind != "probe" else None
            for n, line in enumerate((text or "").splitlines(), 1):
                if "evals/" in line or "evals\\" in line:
                    rep.fail("%s:%d" % (f, n), "STR-EVALS-REF", "a plugin file refers to evals/", "keep keys, fixtures and checks out of the plugin")
    for d, dirs, files in os.walk(root):
        dirs[:] = [x for x in dirs if x not in K.SKIP_DIRS]
        for n in sorted(set(dirs) & NO_LOAD_DIRS) + sorted(set(files) & NO_LOAD_FILES):
            rep.fail(K.rel(root, os.path.join(d, n)), "STR-LOADS", "%s loads customizations when this folder is opened" % n,
                     "remove it; desks are staged into their own workspaces")
    for f in K.walk(root):
        obj = K.load_json(os.path.join(root, f))[0] if f.endswith(".json") else None
        if os.path.basename(f) in FOREIGN_FORMAT or (isinstance(obj, dict) and "skill_name" in obj and "evals" in obj):
            rep.fail(f, "STR-FOREIGN-FORMAT", "a file in another ecosystem's evaluation or receipt format",
                     "remove it; the scenarios, keys and accept.py here are the desk's evaluation")
    keys = {}
    for f in K.walk(root, "evals"):
        if "/key/" in f:
            with open(os.path.join(root, f), "rb") as fh:
                keys[hashlib.sha256(fh.read()).hexdigest()] = f
    for f in K.walk(root, "plugins") + [x for x in K.walk(root, "evals") if re.match(r"evals/[^/]+/fixture", x)]:
        with open(os.path.join(root, f), "rb") as fh:
            h = hashlib.sha256(fh.read()).hexdigest()
        if h in keys:
            rep.fail(f, "STR-KEY-LEAK", "same bytes as the answer key %s" % keys[h], "remove the copy; the key never reaches a workspace")


if __name__ == "__main__":
    sys.exit(K.main("structure", __doc__.split("\n")[2], body))
