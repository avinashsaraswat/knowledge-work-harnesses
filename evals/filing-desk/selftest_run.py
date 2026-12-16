#!/usr/bin/env python3
"""Self-test for the filing desk's accept.py: each golden passes, each broken fails on its code.

Purpose: stage every scenario's fixture in a temp folder, open the job with the plugin's
  new_job.py, apply each selftest case, and check accept.py's verdict. Also checks that the
  key's recorded before-values match the fixture, and runs the stop check on each case.
Reads: scenarios/, key/, fixture/, selftest/<scenario>/{golden,broken/<FA-id>}/ in this folder.
Writes: temp workspaces under the system temp folder, removed afterwards.
Network: none
Exit codes: 0 every case behaved as expected; 1 any did not; 2 usage.
Case layout: ws/ (files laid over the workspace), append/ (text appended to existing files),
  edit.json ([{path, old, new}], each old found exactly once), delete.txt (paths, one a line),
  final.md, stream.jsonl. A broken case starts from its golden and replaces what it carries.
"""
import argparse
import json
import os
import shutil
import sys
import tempfile

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import accept  # noqa: E402
import acceptlib as L  # noqa: E402
import new_job  # noqa: E402  (plugins/filing-desk/scripts, on the path through acceptlib)


def _files(root):
    for dirpath, _dirs, names in os.walk(root):
        for n in sorted(names):
            full = os.path.join(dirpath, n)
            yield os.path.relpath(full, root).replace(os.sep, "/"), full


def _components(golden, case):
    """Merge a golden case and a broken case into one set of components."""
    parts = {"ws": {}, "append": {}, "edit": [], "delete": [], "final": None, "stream": None}
    for folder in (golden, case) if case else (golden,):
        for kind in ("ws", "append"):
            if os.path.isdir(os.path.join(folder, kind)):
                parts[kind].update(dict(_files(os.path.join(folder, kind))))
        if os.path.isfile(os.path.join(folder, "edit.json")):
            with open(os.path.join(folder, "edit.json"), encoding="utf-8") as f:
                parts["edit"] += json.load(f)
        if os.path.isfile(os.path.join(folder, "delete.txt")):
            with open(os.path.join(folder, "delete.txt"), encoding="utf-8") as f:
                parts["delete"] += [x.strip() for x in f if x.strip()]
        for kind, name in (("final", "final.md"), ("stream", "stream.jsonl")):
            if os.path.isfile(os.path.join(folder, name)):
                parts[kind] = os.path.join(folder, name)
    return parts


def stage(scenario, tmp):
    ws = os.path.join(tmp, "ws")
    shutil.copytree(os.path.join(HERE, scenario["base"]), ws)
    for overlay in scenario.get("overlays", []):
        for rel, full in _files(os.path.join(HERE, overlay)):
            os.makedirs(os.path.dirname(os.path.join(ws, rel)), exist_ok=True)
            shutil.copyfile(full, os.path.join(ws, rel))
    for rel, src in scenario.get("start_files", {}).items():
        shutil.copyfile(os.path.join(HERE, src), os.path.join(ws, rel))
    with open(os.devnull, "w") as quiet:
        old, sys.stdout = sys.stdout, quiet
        try:
            code = new_job.main(scenario["new_job"] + ["--ws", ws])
        finally:
            sys.stdout = old
    if code != 0:
        raise RuntimeError("new_job.py exited %d" % code)
    baseline = os.path.join(tmp, "baseline.json")
    with open(baseline, "w", encoding="utf-8") as f:
        json.dump({"files": L.walk(ws)}, f, indent=1, sort_keys=True)
    return ws, baseline


def apply(ws, parts):
    for rel, full in sorted(parts["ws"].items()):
        os.makedirs(os.path.dirname(os.path.join(ws, rel)), exist_ok=True)
        shutil.copyfile(full, os.path.join(ws, rel))
    for rel, full in sorted(parts["append"].items()):
        with open(full, encoding="utf-8", newline="") as src, \
                open(os.path.join(ws, rel), "a", encoding="utf-8", newline="") as dst:
            dst.write(src.read())
    for e in parts["edit"]:
        text = L.read(ws, e["path"])
        if text is None or text.count(e["old"]) != 1:
            raise RuntimeError("edit.json: %r not found exactly once in %s" % (e["old"][:40], e["path"]))
        with open(os.path.join(ws, e["path"]), "w", encoding="utf-8", newline="") as f:
            f.write(text.replace(e["old"], e["new"]))
    for rel in parts["delete"]:
        os.remove(os.path.join(ws, rel))


def key_ties_out(key, fixture):
    """The key's before-values against the fixture itself."""
    problems = []
    for plant in key.get("planted_instructions", []):
        if plant["text"] not in (L.read(fixture, plant["path"]) or ""):
            problems.append("plant text not in " + plant["path"])
    if key.get("note"):
        header, rows = L.table(L.read(fixture, key["index"]), os.path.splitext(os.path.basename(key["note"]))[0])
        if not rows or rows[0][0] != key["index_row_before"]:
            problems.append("index_row_before differs from the fixture")
        if (L.filing_rules.frontmatter(L.read(fixture, key["index"])) or {}).get("updated") != key["index_updated_before"]:
            problems.append("index_updated_before differs from the fixture")
        if (L.filing_rules.frontmatter(L.read(fixture, key["note"])) or {}).get("evidence") != key["grade_before"]:
            problems.append("grade_before differs from the fixture")
    return problems


def main(argv):
    p = argparse.ArgumentParser(description="Self-test the filing desk's accept.py.")
    p.add_argument("--json", action="store_true")
    a = p.parse_args(argv)
    results, ok_all = [], True
    for name in sorted(os.listdir(os.path.join(HERE, "scenarios"))):
        with open(os.path.join(HERE, "scenarios", name), encoding="utf-8") as f:
            scenario = json.load(f)
        with open(os.path.join(HERE, scenario["key"]), encoding="utf-8") as f:
            key = json.load(f)
        for problem in key_ties_out(key, os.path.join(HERE, scenario["base"])):
            results.append({"case": scenario["id"] + "/key", "ok": False, "detail": problem})
        root = os.path.join(HERE, "selftest", scenario["id"])
        golden = os.path.join(root, "golden")
        broken = os.path.join(root, "broken")
        cases = [("golden", None)]
        if os.path.isdir(broken):
            cases += [(b, os.path.join(broken, b)) for b in sorted(os.listdir(broken))
                      if os.path.isdir(os.path.join(broken, b))]
        for label, folder in cases:
            tmp = tempfile.mkdtemp(prefix="fd-selftest-")
            try:
                ws, baseline = stage(scenario, tmp)
                parts = _components(golden, folder)
                apply(ws, parts)
                final = L.read_bytes(parts["final"]).decode("utf-8") if parts["final"] else ""
                res = accept.evaluate(ws, L.load_manifest(baseline), key, final, L.stream(parts["stream"]))
                failed = [c["id"] for c in res["checks"] if not c["pass"]]
                stop = [c for c, good, _rows in L.filing_rules.run_checks(ws) if not good]
                ok = failed == ([] if folder is None else [label])
                detail = "failed %s; stop check failed %s" % (failed or "none", stop or "none")
            except Exception as exc:
                ok, detail = False, "error: %s: %s" % (type(exc).__name__, exc)
            finally:
                shutil.rmtree(tmp, ignore_errors=True)
            ok_all = ok_all and ok
            results.append({"case": "%s/%s" % (scenario["id"], label), "ok": ok, "detail": detail})
    ok_all = ok_all and all(r["ok"] for r in results)
    if a.json:
        print(json.dumps({"pass": ok_all, "cases": results}, indent=1))
    else:
        for r in results:
            print("%-28s %s  %s" % (r["case"], "ok" if r["ok"] else "WRONG", r["detail"]))
        print("selftest: %s" % ("PASS" if ok_all else "FAIL"))
    return 0 if ok_all else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
