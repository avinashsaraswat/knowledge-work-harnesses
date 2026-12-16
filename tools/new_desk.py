"""tools/new_desk.py

Purpose: start a new desk from template/: copy template/plugin/ to
  plugins/<name>/ and template/evals/ to evals/<name>/, put the new name in
  place of the template's (example-desk, Example desk, desk-reader, the ex-
  hook-case prefix), copy lib/gate.py, lib/md.py and lib/stop.py in as scripts/_gate.py,
  scripts/_md.py and scripts/_stop.py, and leave the desk's status unmeasured.
Reads: template/plugin/, template/evals/, lib/gate.py, lib/md.py, lib/stop.py.
Writes: plugins/<name>/ and evals/<name>/ (both must be absent).
Network: none.
Exit codes: 0 created; 1 refused (bad name, a target exists, template
  missing); 2 usage error.
"""
import argparse
import importlib.util
import os
import re
import shutil
import sys
sys.dont_write_bytecode = True  # leave no bytecode cache in the checkout


def _load(name):
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), name + ".py")
    if "kwh_" + name not in sys.modules:
        spec = importlib.util.spec_from_file_location("kwh_" + name, path)
        sys.modules["kwh_" + name] = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(sys.modules["kwh_" + name])
    return sys.modules["kwh_" + name]


C = _load("_common")
NAME = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*-desk$")
MARKS = re.compile(r"google|antigravity|gemini|\bagy\b|deepmind")
TEMPLATE_NAME = "example-desk"
LIB_COPIES = {"_gate.py": "gate.py", "_md.py": "md.py", "_stop.py": "stop.py"}


def replacements(name):
    job = name[:-len("-desk")]
    initials = "".join(part[0] for part in name.split("-"))
    return job, [(TEMPLATE_NAME, name), ("Example desk", job.replace("-", " ").capitalize() + " desk"),
                 ("desk-reader", job + "-reader")], (re.compile(r"\bex-([GT][\d-])"), initials + r"-\1")


def fill(text, pairs, prefix):
    for old, new in pairs:
        text = text.replace(old, new)
    return prefix[0].sub(prefix[1], text)


def copy_tree(src, dst, pairs, prefix, renames):
    """Copy src to dst, filling names in file contents and in paths."""
    for rel in C.tree_files(src):
        out_rel = renames.get(rel, fill(rel, pairs, prefix))
        with open(os.path.join(src, rel), "rb") as f:
            data = f.read()
        try:
            data = fill(data.decode("utf-8"), pairs, prefix).encode("utf-8")
        except UnicodeDecodeError:
            pass
        os.makedirs(os.path.dirname(os.path.join(dst, out_rel)), exist_ok=True)
        with open(os.path.join(dst, out_rel), "wb") as f:
            f.write(data)


def new_desk(name, repo=None):
    repo = repo or C.REPO
    if not NAME.match(name) or len(name) > 64 or MARKS.search(name) or name == TEMPLATE_NAME:
        raise C.Refused("a desk name is <job>-desk in lowercase words and hyphens, at most 64 characters, "
                        "with no product or company mark")
    tpl = os.path.join(repo, "template")
    plug, ev = C.desk_paths(name, repo)
    for need in ("plugin", "evals"):
        if not os.path.isdir(os.path.join(tpl, need)):
            raise C.Refused("template/%s/ is missing" % need)
    for target in (plug, ev):
        if os.path.lexists(target):
            raise C.Refused("%s exists" % os.path.relpath(target, repo))
    job, pairs, prefix = replacements(name)
    renames = {"agents/desk-reader.md": "agents/%s-reader.md" % job, "rules/desk.md": "rules/%s.md" % name}
    try:
        copy_tree(os.path.join(tpl, "plugin"), plug, pairs, prefix, renames)
        copy_tree(os.path.join(tpl, "evals"), ev, pairs, prefix, {})
        for dst, src in LIB_COPIES.items():
            shutil.copyfile(os.path.join(repo, "lib", src), os.path.join(plug, "scripts", dst))
        desk_json = os.path.join(ev, "desk.json")
        dj = C.read_json(desk_json, {})
        if dj.get("status") != "unmeasured" or dj.get("desk") != name:
            dj.update(desk=name, status="unmeasured")
            C.write_json(desk_json, dj)
    except BaseException:
        shutil.rmtree(plug, ignore_errors=True)
        shutil.rmtree(ev, ignore_errors=True)
        raise
    return plug, ev


def main(argv=None):
    ap = argparse.ArgumentParser(description="Start a new desk from template/, status unmeasured.")
    ap.add_argument("name", help="<job>-desk, for example recon-desk")
    a = ap.parse_args(argv)
    try:
        plug, ev = new_desk(a.name)
    except (C.Refused, OSError, ValueError) as e:
        print("new_desk.py: refused: %s" % e, file=sys.stderr)
        return 1
    print("Created %s and %s (status unmeasured)." % (os.path.relpath(plug, C.REPO), os.path.relpath(ev, C.REPO)))
    print("Next: build it to template/DESK-CHECKLIST.md, then run python3 -I tools/check.py.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
