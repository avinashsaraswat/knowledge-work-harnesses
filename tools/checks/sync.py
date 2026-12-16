"""tools/checks/sync.py

Purpose: check the byte-identical copies (lib/ into each plugin, the workbook template) and
  whether each desk's FROZEN.json and validator record still match the tree. A missing or
  stale freeze or validator record is PENDING in build and CI modes and FAIL under --release.
Reads: lib/*.py, plugins/*/scripts/_*.py, templates/finding-workbook.md, the finding skill's
  references/TEMPLATE.md, evals/*/FROZEN.json, evals/*/validate/*.json; hashes through
  tools/_common.py desk_hashes(). Runs tools/record_validate.py --dry-run on the synthetic
  validator output in tools/testdata/ to show the recorder makes a record this check accepts.
Writes: nothing.
Network: none
Exit codes: 0 no FAIL; 1 at least one FAIL; 2 the check crashed.

Validator record: evals/<desk>/validate/<agy-version>.json, written by tools/record_validate.py from
the --strict --json output, with "dir" made repo-relative and "plugin_tree" set to
desk_hashes()["plugin_tree"].
"""
import json
import os
import sys

sys.dont_write_bytecode = True  # leave no bytecode cache in the checkout
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _checklib as K  # noqa: E402

COPIES = {"_gate.py": "lib/gate.py", "_md.py": "lib/md.py", "_stop.py": "lib/stop.py", "_wire.py": "lib/wire.py"}
OPTIONAL = {"_linkcheck.py": "lib/linkcheck.py", "_ledger.py": "lib/ledger.py", "_office.py": "lib/office.py"}
RECIPE_COPIES = {"_gate.py": "lib/recipe_gate.py", "_wire.py": "lib/wire.py"}
RECIPE_OPTIONAL = {"_ledger.py": "lib/ledger.py", "_office.py": "lib/office.py"}
PAIRS = [("templates/finding-workbook.md", "plugins/finding-desk/skills/work-a-finding/references/TEMPLATE.md")]


def same(root, a, b):
    """None when both files exist with equal bytes, else the reason."""
    pa, pb = os.path.join(root, a), os.path.join(root, b)
    for p, r in ((pa, a), (pb, b)):
        if not os.path.isfile(p):
            return "%s is missing" % r
    with open(pa, "rb") as fa, open(pb, "rb") as fb:
        return None if fa.read() == fb.read() else "%s and %s differ" % (a, b)


def copies(rep, root):
    plugins = os.path.join(root, "plugins")
    for d in sorted(os.listdir(plugins)) if os.path.isdir(plugins) else []:
        if not os.path.isdir(os.path.join(plugins, d)):
            continue
        for name, src in sorted(COPIES.items()) + sorted(OPTIONAL.items()):
            dst = "plugins/%s/scripts/%s" % (d, name)
            if name in OPTIONAL and not os.path.exists(os.path.join(root, dst)):
                continue
            why = same(root, src, dst)
            if why:
                rep.fail(dst, "SYN-COPY", why, "cp %s %s" % (src, dst))
    recipes = os.path.join(root, "recipes")
    for d in sorted(os.listdir(recipes)) if os.path.isdir(recipes) else []:
        sdir = os.path.join(recipes, d, "agents-bundle", "scripts")
        if not os.path.isdir(sdir):
            continue
        for name, src in sorted(RECIPE_COPIES.items()) + sorted(RECIPE_OPTIONAL.items()):
            dst = "recipes/%s/agents-bundle/scripts/%s" % (d, name)
            if name in RECIPE_OPTIONAL and not os.path.exists(os.path.join(root, dst)):
                continue
            why = same(root, src, dst)
            if why:
                rep.fail(dst, "SYN-COPY", why, "cp %s %s" % (src, dst))
    for a, b in PAIRS:
        if os.path.isdir(os.path.join(root, b.split("/skills/")[0])):
            why = same(root, a, b)
            if why:
                rep.fail(b, "SYN-TEMPLATE", why, "make the two files byte-identical; edit one and copy it over the other")


def frozen(rep, root, desk, current):
    path = "evals/%s/FROZEN.json" % desk
    obj, err = K.load_json(os.path.join(root, path))
    if err and not os.path.exists(os.path.join(root, path)):
        rep.pending(path, "SYN-FROZEN", "%s is not frozen yet" % desk,
                    "after review, run python3 -I tools/freeze.py %s and commit FROZEN.json" % desk)
        return
    if err or not isinstance(obj, dict):
        rep.fail(path, "SYN-FROZEN", err or "not an object", "rerun tools/freeze.py %s" % desk)
        return
    if current is None:
        rep.fail(path, "SYN-HASH", "cannot compute the desk's content hashes", "see the SYN-HASH line above")
        return
    stored = obj.get("hashes", obj)
    diff = sorted(k for k in set(stored) | set(current) if stored.get(k) != current.get(k))
    if diff:
        rep.pending(path, "SYN-FROZEN-STALE", "FROZEN.json differs from the tree in: %s" % ", ".join(diff),
                    "review the change, re-freeze, and log any key, accept.py or bar change in CHANGELOG.md")


def validated(rep, root, desk, current):
    vdir = os.path.join(root, "evals", desk, "validate")
    names = sorted(n for n in os.listdir(vdir) if n.endswith(".json")) if os.path.isdir(vdir) else []
    if not names:
        rep.pending("evals/%s/validate/" % desk, "SYN-VALIDATE", "no validator record for %s" % desk,
                    "in your own terminal, run agy plugin validate plugins/%s --strict --json > .runs/validate-%s.json, then "
                    "python3 -I tools/record_validate.py %s --agy-version \"$(agy --version)\" .runs/validate-%s.json" % ((desk,) * 4))
        return
    fresh = False
    for n in names:
        path = "evals/%s/validate/%s" % (desk, n)
        obj, err = K.load_json(os.path.join(vdir, n))
        if err or not isinstance(obj, dict):
            rep.fail(path, "SYN-VALIDATE", err or "not an object", "re-record the validator output")
            continue
        if str(obj.get("dir", "")).startswith(("/", "~")):
            rep.fail(path, "SYN-VALIDATE-PATH", "dir holds an absolute path", "record it with tools/record_validate.py, which writes plugins/%s" % desk)
        if not isinstance(obj.get("plugin_tree"), str):
            rep.fail(path, "SYN-VALIDATE-HASH", "no plugin_tree hash, so freshness cannot be shown", "record it with tools/record_validate.py, which adds plugin_tree")
            continue
        if current is None or obj["plugin_tree"] != current.get("plugin_tree"):
            continue
        fresh = True
        if obj.get("findings") != []:
            rep.fail(path, "SYN-VALIDATE-FINDINGS", "the validator reported findings on the current tree: %s"
                     % str(obj.get("findings"))[:160], "fix each finding, then validate again")
    if not fresh:
        rep.pending("evals/%s/validate/" % desk, "SYN-VALIDATE-STALE", "no validator record matches the current plugin tree",
                    "validate plugins/%s again with --strict --json and record it with tools/record_validate.py" % desk)


def recorder(rep, root):
    """record_validate.py turns a validator output with an absolute dir into a clean record, and
    refuses one with findings."""
    script, raw = os.path.join(root, "tools", "record_validate.py"), os.path.join(root, "tools", "testdata", "validate-synthetic.json")
    if not (os.path.isfile(script) and os.path.isfile(raw)):
        return rep.fail("tools/record_validate.py", "SYN-RECORDER", "the recorder or its test input is missing", "restore both")
    rc, out, err = K.run_py(script, ["finding-desk", raw, "--agy-version", "0.0.0", "--dry-run"], root)
    rec = json.loads(out) if rc == 0 and out.strip().startswith("{") else None
    if not isinstance(rec, dict) or rec.get("dir") != "plugins/finding-desk" or not isinstance(rec.get("plugin_tree"), str):
        rep.fail("tools/record_validate.py", "SYN-RECORDER", "the recorder did not make a clean record: %s" % K.last_line(err or out), "fix record_validate.py")
    bad = json.dumps(dict(K.load_json(raw)[0] or {}, findings=[{"severity": "warning", "message": "x"}]))
    if K.run_py(script, ["finding-desk", "-", "--agy-version", "0.0.0", "--dry-run"], root, stdin=bad)[0] != 1:
        rep.fail("tools/record_validate.py", "SYN-RECORDER", "the recorder did not refuse an output with findings", "fix record_validate.py")


def body(a, rep):
    root = a.root
    copies(rep, root)
    recorder(rep, root)
    common = K.tools_common()
    for desk in K.desks(root):
        if not os.path.isdir(os.path.join(root, "plugins", desk)):
            continue
        need = os.path.exists(os.path.join(root, "evals", desk, "FROZEN.json")) or \
            os.path.isdir(os.path.join(root, "evals", desk, "validate"))
        current = None
        if need:
            try:
                current = common.desk_hashes(desk, repo=root)
            except Exception as exc:
                rep.fail("evals/%s/" % desk, "SYN-HASH", "desk_hashes failed: %s" % exc,
                         "make tools/_common.py importable and the desk complete (accept.py, desk.json)")
        frozen(rep, root, desk, current)
        validated(rep, root, desk, current)


if __name__ == "__main__":
    sys.exit(K.main("sync", __doc__.split("\n")[2], body))
