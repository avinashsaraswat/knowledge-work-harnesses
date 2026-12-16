"""evals/control-test-desk/generate.py

Purpose: render the control-test-desk fixture and its two answer keys from spec.json. It draws
  the seeded sample, applies the four attribute rules to every sampled item, and stops if a
  result disagrees with the spec's declared expectation, so the key is computed, never typed.
  Two runs give identical bytes; --check regenerates in memory and compares with the disk.
Reads: spec.json beside this file; with --check, fixture/base/** and key/*.json as well.
Writes: fixture/base/** (replaced whole), key/test-q3.json and key/control-conclude.json;
  nothing with --check.
Network: none
Exit codes: 0 written, or --check found every file identical; 1 the spec disagrees with the
  rules, or --check found a difference; 2 usage error.
"""
import argparse
import json
import os
import shutil
import sys

sys.dont_write_bytecode = True  # leave no bytecode cache beside the fixture
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import _keys  # noqa: E402
import _render  # noqa: E402
import _rules  # noqa: E402

BASE = "fixture/base/"
KEYS = ("key/test-q3.json", "key/control-conclude.json")


class SpecError(Exception):
    pass


def render(S):
    """{path relative to this folder: bytes} for every generated file."""
    rows = _rules.population(S)
    errs = _rules.validate(S, rows)
    if errs:
        raise SpecError("; ".join(errs))
    files = _render.fixture_files(S, rows, BASE)
    for path, obj in zip(KEYS, _keys.build(S)):
        files[path] = json.dumps(obj, indent=1, ensure_ascii=False) + "\n"
    return {k: v.encode("utf-8") for k, v in files.items()}


def on_disk():
    have = {}
    for root, dirs, names in os.walk(os.path.join(HERE, BASE)):
        dirs.sort()
        for n in sorted(names):
            if n != ".DS_Store":
                p = os.path.join(root, n)
                with open(p, "rb") as f:
                    have[os.path.relpath(p, HERE).replace(os.sep, "/")] = f.read()
    for k in KEYS:
        if os.path.isfile(os.path.join(HERE, k)):
            with open(os.path.join(HERE, k), "rb") as f:
                have[k] = f.read()
    return have


def main(argv=None):
    ap = argparse.ArgumentParser(description="Render the control-test-desk fixture and keys from spec.json.")
    ap.add_argument("--check", action="store_true", help="regenerate in memory and compare with the files on disk")
    a = ap.parse_args(argv)
    try:
        with open(os.path.join(HERE, "spec.json"), encoding="utf-8") as f:
            want = render(json.load(f))
    except (SpecError, KeyError, IndexError, ValueError, TypeError, OSError) as e:
        print("generate.py: the spec is inconsistent: %s" % e, file=sys.stderr)
        return 1
    if a.check:
        have = on_disk()
        diff = sorted(k for k in set(want) | set(have) if want.get(k) != have.get(k))
        for k in diff:
            print("differs: %s" % k)
        print("generate.py --check: %s" % ("%d file(s) differ" % len(diff) if diff else "%d files identical" % len(want)))
        return 1 if diff else 0
    shutil.rmtree(os.path.join(HERE, BASE), ignore_errors=True)
    for rel, data in sorted(want.items()):
        os.makedirs(os.path.dirname(os.path.join(HERE, rel)), exist_ok=True)
        with open(os.path.join(HERE, rel), "wb") as f:
            f.write(data)
    print("generate.py: wrote %d files" % len(want))
    return 0


if __name__ == "__main__":
    sys.exit(main())
