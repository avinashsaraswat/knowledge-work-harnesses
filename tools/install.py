"""tools/install.py

Purpose: copy one desk into a reader's own workspace at
  <workspace>/.agents/plugins/<desk>/, with its hooks as shipped (off).
  Refuses if that folder exists. Changes nothing else.
Reads: plugins/<desk>/.
Writes: <workspace>/.agents/plugins/<desk>/ only.
Network: none.
Exit codes: 0 installed; 1 refused (no such desk, no such workspace, target
  exists, workspace inside this repo, a hook shipped switched on); 2 usage error.
"""
import argparse
import importlib.util
import os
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


def hook_events(hooks):
    """[(hook name, events, enabled)] from a plugin's hooks.json."""
    out = []
    for name, spec in sorted(hooks.items()):
        if isinstance(spec, dict):
            events = sorted(k for k in spec if k != "enabled")
            out.append((name, events, spec.get("enabled", True)))
    return out


def install(desk, workspace, repo=None):
    repo = repo or C.REPO
    plug = C.desk_paths(desk, repo)[0]
    if not os.path.isfile(os.path.join(plug, "plugin.json")):
        raise C.Refused("no desk named %s under plugins/" % desk)
    if not os.path.isdir(workspace):
        raise C.Refused("%s is not a folder; create your workspace first" % workspace)
    real_ws, real_repo = os.path.realpath(workspace), os.path.realpath(repo)
    if real_ws == real_repo or real_ws.startswith(real_repo + os.sep):
        raise C.Refused("the workspace is inside this repo; use a folder of your own")
    hooks = hook_events(C.read_json(os.path.join(plug, "hooks.json"), {}))
    on = [name for name, _, enabled in hooks if enabled is not False]
    if on:
        raise C.Refused("these hooks ship switched on, which this repo never does: %s" % ", ".join(on))
    target = os.path.join(workspace, ".agents", "plugins", desk)
    if os.path.lexists(target):
        raise C.Refused("%s exists; remove it yourself if you mean to replace it" % target)
    shutil.copytree(plug, target, ignore=shutil.ignore_patterns("__pycache__", "*.pyc", ".DS_Store"))
    return target, hooks


def main(argv=None):
    ap = argparse.ArgumentParser(description="Copy one desk into your workspace, hooks off as shipped.")
    ap.add_argument("desk")
    ap.add_argument("workspace")
    a = ap.parse_args(argv)
    try:
        target, hooks = install(a.desk, os.path.abspath(os.path.expanduser(a.workspace)))
    except (C.Refused, OSError, ValueError) as e:
        print("install.py: refused: %s" % e, file=sys.stderr)
        return 1
    print("Installed %s in %s" % (a.desk, target))
    print("Its hooks are off, as shipped:")
    for name, events, _ in hooks:
        print("  %s (%s): off" % (name, ", ".join(events)))
    print("To switch one on, set \"enabled\" to true for it in %s." % os.path.join(target, "hooks.json"))
    print("A hook that is on runs python3 on every matching tool call in this workspace.")
    print("Open a job with the desk's scripts/new_job.py, as its README describes.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
