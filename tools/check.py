"""tools/check.py

Purpose: run every check in tools/checks/ (each file not starting with _) under this interpreter
  with -I, print their findings, one line each, and a summary. Modes: build (default; PENDING
  and OPEN allowed), --ci --base <sha|none> (as build, plus the append-only check against the
  base), --release (PENDING and OPEN become FAIL).
Reads: the repo, through the checks; nothing else.
Writes: nothing; the checks write only temporary folders they remove.
Network: none
Exit codes: 0 no FAIL; 1 at least one FAIL (a crashed check counts as one); 2 usage error.

Finding line: SEVERITY | check | path | CODE | message | fix: what to do
Run: python3 -I tools/check.py [--ci --base <sha|none> | --release] [--only a,b] [--root <repo>]
"""
import argparse
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
CHECKS = os.path.join(HERE, "checks")
PREFERRED = ["structure", "sync", "hygiene", "prose", "links", "fixtures", "coverage", "hookcases", "selftest", "artpack", "vouch", "showcase", "pieces", "receipts"]
SEVERITIES = ("FAIL", "PENDING", "OPEN", "REVIEW", "INFO")


def discover():
    names = sorted(n[:-3] for n in os.listdir(CHECKS) if n.endswith(".py") and not n.startswith("_"))
    return [n for n in PREFERRED if n in names] + [n for n in names if n not in PREFERRED]


def parse(argv):
    p = argparse.ArgumentParser(prog="check.py", description="Run the repo's offline checks.")
    p.add_argument("--ci", action="store_true", help="CI mode; needs --base")
    p.add_argument("--release", action="store_true", help="PENDING and OPEN fail")
    p.add_argument("--base", default=None, help="git commit the append-only check compares with, or none")
    p.add_argument("--only", default="", help="comma-separated check names")
    p.add_argument("--root", default=os.path.dirname(HERE), help="repo root (default: this checkout)")
    a = p.parse_args(argv)
    if a.ci and a.release:
        p.error("choose --ci or --release, not both")
    if a.ci and a.base is None:
        p.error("--ci needs --base <sha|none>")
    a.mode = "ci" if a.ci else "release" if a.release else "build"
    a.base = a.base or "none"
    return a


def main(argv):
    a = parse(argv)
    names = discover()
    if a.only:
        unknown = sorted(set(a.only.split(",")) - set(names))
        if unknown:
            print("check.py: unknown check(s): %s; known: %s" % (", ".join(unknown), ", ".join(names)), file=sys.stderr)
            return 2
        names = [n for n in names if n in a.only.split(",")]
    counts = dict((s, 0) for s in SEVERITIES)
    failed = []
    for name in names:
        cmd = [sys.executable, "-I", os.path.join(CHECKS, name + ".py"), "--root", os.path.realpath(a.root),
               "--mode", a.mode, "--base", a.base]
        try:
            p = subprocess.run(cmd, capture_output=True, text=True, timeout=1800)
            rc, out, err = p.returncode, p.stdout, p.stderr
        except subprocess.TimeoutExpired:
            rc, out, err = 124, "", "timed out after 1800 s"
        sys.stdout.write(out)
        for line in out.splitlines():
            sev = line.split(" | ", 1)[0]
            if sev in counts:
                counts[sev] += 1
        if rc not in (0, 1):
            tail = [x for x in err.splitlines() if x.strip()][-1:] or ["no stderr"]
            print("FAIL | check.py | tools/checks/%s.py | CHK-CRASH | exit %s: %s | fix: run the check alone and read its traceback"
                  % (name, rc, tail[0][:200]))
            counts["FAIL"] += 1
        if rc != 0:
            failed.append(name)
    summary = ", ".join("%d %s" % (counts[s], s) for s in SEVERITIES if counts[s]) or "no findings"
    print("check.py: mode %s, %d checks, %s" % (a.mode, len(names), summary))
    print("RESULT: %s%s" % ("FAIL" if failed or counts["FAIL"] else "PASS", " (%s)" % ", ".join(failed) if failed else ""))
    return 1 if failed or counts["FAIL"] else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
