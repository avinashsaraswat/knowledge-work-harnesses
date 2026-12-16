"""tools/freeze.py

Purpose: hash a desk's plugin tree, fixture tree, keys, accept.py, prompts,
  scenarios and desk.json bars into evals/<desk>/FROZEN.json. The author runs
  it after review and commits the result; declarations and batches compare
  against it.
Reads: plugins/<desk>/, evals/<desk>/{fixture*/, key/, prompts/, scenarios/,
  accept.py, desk.json}, plugins/<desk>/plugin.json.
Writes: evals/<desk>/FROZEN.json (nothing with --dry-run).
Network: none.
Exit codes: 0 written, or --dry-run and FROZEN.json matches; 1 --dry-run and
  it differs or is absent, or the desk is incomplete; 2 usage error.
"""
import argparse
import importlib.util
import json
import os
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


def frozen_doc(desk, repo=None):
    return {"schema": 1, "desk": desk, "desk_version": C.desk_version(desk, repo),
            "hashes": C.desk_hashes(desk, repo)}


def changed(old, new):
    """Names of the hash groups (and files inside them) that differ."""
    a, b = (old or {}).get("hashes", {}), new["hashes"]
    out = []
    for k in C.hash_diff(a, b):
        if isinstance(a.get(k), dict) and isinstance(b.get(k), dict):
            out += ["%s %s" % (k, f) for f in C.hash_diff(a[k], b[k])]
        else:
            out.append(k)
    if (old or {}).get("desk_version") != new["desk_version"]:
        out.append("desk_version")
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description="Write evals/<desk>/FROZEN.json from the current files.")
    ap.add_argument("desk")
    ap.add_argument("--dry-run", action="store_true", help="print the hashes and compare; write nothing")
    a = ap.parse_args(argv)
    try:
        doc = frozen_doc(a.desk)
    except (C.Refused, OSError, ValueError) as e:
        print("freeze.py: refused: %s" % e, file=sys.stderr)
        return 1
    path = os.path.join(C.desk_paths(a.desk)[1], "FROZEN.json")
    old = C.read_json(path) if os.path.exists(path) else None
    diff = changed(old, doc) if old else ["no FROZEN.json yet"]
    if a.dry_run:
        print(json.dumps(doc, indent=2))
        print("FROZEN.json matches" if not diff else "FROZEN.json differs: " + "; ".join(diff))
        return 0 if not diff else 1
    C.write_json(path, doc)
    print("Wrote %s" % os.path.relpath(path, C.REPO))
    print("Changed: %s" % ("; ".join(diff) if diff else "nothing"))
    print("Review it, then commit it before declaring a batch.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
