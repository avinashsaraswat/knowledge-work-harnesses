"""tools/record_validate.py

Purpose: turn the raw output of agy plugin validate --strict --json into the validator record
  tools/checks/sync.py reads: evals/<desk>/validate/<agy-version>.json, with "dir" made
  repo-relative ("plugins/<desk>") and "plugin_tree" set to the desk's current tree hash. It
  refuses raw output that is not clean, names another plugin, or still carries an absolute path.
  It never starts agy: the person runs the validator in their own terminal and passes the result.
Reads: the raw validator JSON (a file, or stdin with -); the desk's plugin tree, to hash it.
Writes: evals/<desk>/validate/<agy-version>.json (nothing with --dry-run).
Network: none
Exit codes: 0 written (or dry run printed); 1 refused; 2 usage error.
Usage: agy plugin validate plugins/<desk> --strict --json > .runs/validate-<desk>.json
       python3 -I tools/record_validate.py <desk> --agy-version "$(agy --version)" .runs/validate-<desk>.json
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
KEEP = ("findings", "components", "manifest", "name", "agentPluginsSpec")


def strings(value):
    """Every string inside a JSON value."""
    if isinstance(value, str):
        yield value
    elif isinstance(value, dict):
        for v in value.values():
            yield from strings(v)
    elif isinstance(value, list):
        for v in value:
            yield from strings(v)


def record(desk, raw, version, repo=None):
    """The validator record for one desk, or raise C.Refused."""
    repo = repo or C.REPO
    if not isinstance(raw, dict):
        raise C.Refused("the validator output is not a JSON object")
    if raw.get("findings") != []:
        raise C.Refused("the validator reported findings; fix each one and validate again: %s"
                        % json.dumps(raw.get("findings"))[:400])
    folder = os.path.basename(str(raw.get("dir", "")).rstrip("/\\"))
    if raw.get("name") != desk or folder != desk:
        raise C.Refused("the output is for plugin %r in folder %r, not %s" % (raw.get("name"), folder, desk))
    if not version:
        raise C.Refused("--agy-version needs the x.y.z that agy --version prints")
    out = {k: raw[k] for k in KEEP if k in raw}
    home = os.path.expanduser("~")
    leaks = [s for s in strings(out) if s.startswith(("/", "~")) or (home not in ("", "~") and home in s)]
    if leaks:
        raise C.Refused("the output still carries a path outside the repo: %s" % leaks[0][:120])
    out["dir"] = "plugins/%s" % desk
    out["plugin_tree"] = C.desk_hashes(desk, repo=repo)["plugin_tree"]
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description="Record agy plugin validate --strict --json output for one desk.")
    ap.add_argument("desk")
    ap.add_argument("raw", help="the raw validator JSON, or - for stdin")
    ap.add_argument("--agy-version", required=True, help="what agy --version prints")
    ap.add_argument("--dry-run", action="store_true", help="print the record instead of writing it")
    a = ap.parse_args(argv)
    try:
        if not os.path.isdir(os.path.join(C.REPO, "plugins", a.desk)):
            raise C.Refused("no desk plugins/%s" % a.desk)
        text = sys.stdin.read() if a.raw == "-" else C.read_text(a.raw)
        try:
            raw = json.loads(text)
        except ValueError as exc:
            raise C.Refused("the validator output is not JSON: %s" % exc)
        version = C.version_of(a.agy_version)
        rec = record(a.desk, raw, version)
    except (C.Refused, OSError) as exc:
        print("record_validate.py: refused: %s" % exc, file=sys.stderr)
        return 1
    body = json.dumps(rec, indent=1, sort_keys=True) + "\n"
    dest = os.path.join("evals", a.desk, "validate", version + ".json")
    if a.dry_run:
        print(body, end="")
        print("would write %s" % dest, file=sys.stderr)
        return 0
    C.write_text(os.path.join(C.REPO, dest), body)
    print("Wrote %s. Commit it with the plugin tree it validated." % dest)
    return 0


if __name__ == "__main__":
    sys.exit(main())
