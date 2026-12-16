"""tools/checks/selftest.py

Purpose: a script decides whether the job passed. Stage each selftest scenario with tools/stage.py, lay each golden and broken case
  over the staged workspace, and run the desk's accept.py on it: a golden passes every check,
  broken/<ID>/ fails on exactly <ID>, and broken/<ID>+<ID>/ on exactly that set. The finding desk's tie-out (tieout.py --ws --json) must
  pass on every non-control golden, so the key and the recompute agree on each evidence set. A
  staged workspace holds no answer-key file. Any selftest_run.py, and score.py --selftest, must pass.
Reads: evals/<desk>/{accept.py, key/, scenarios/, selftest/}, tools/stage.py, tools/score.py, plugins/<desk>/.
Writes: only temporary folders, removed afterwards.
Network: none
Exit codes: 0 no FAIL; 1 at least one FAIL; 2 the check crashed.

Case layout (golden/ or broken/<ID>[-note]/): ws/ (files laid over the workspace), append/ (text
appended to existing files), edit.json ([{path, old, new}], old found exactly once), delete.txt
(paths, one a line), final.md, stream.jsonl and tools.jsonl, which must hold the rows score.py writes
for that stream (tools/watch.py). A broken case starts from its golden and replaces only what it carries.
"""
import hashlib
import json
import os
import re
import shutil
import sys
import tempfile

sys.dont_write_bytecode = True  # leave no bytecode cache in the checkout
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _checklib as K  # noqa: E402

BROKEN_ID = re.compile(r"^([A-Z]+[0-9]+[a-z]?(?:\+[A-Z]+[0-9]+[a-z]?)*)(?:-.+)?$")
EXTRA = (("final", "final.md", "--final"), ("tools", "tools.jsonl", "--tools"), ("stream", "stream.jsonl", "--stream"))


def files(folder):
    return {K.rel(folder, os.path.join(d, n)): os.path.join(d, n) for d, _, names in os.walk(folder) for n in names}


def score_rows(root, stream):  # the tool rows score.py writes to tools.jsonl for this stream
    sys.path.insert(0, os.path.join(root, "tools"))
    import watch  # noqa: E402
    return watch.parse_stream((K.read(stream) or "").splitlines(), "<ws>")["rows"]


def components(golden, case):
    parts = {"ws": {}, "append": {}, "edit": [], "delete": [], "final": None, "tools": None, "stream": None}
    for folder in [golden] + ([case] if case else []):
        for kind in ("ws", "append"):
            parts[kind].update(files(os.path.join(folder, kind)))
        obj, err = K.load_json(os.path.join(folder, "edit.json"))
        if os.path.exists(os.path.join(folder, "edit.json")):
            if err or not isinstance(obj, list):
                raise ValueError("edit.json: %s" % (err or "not a list"))
            parts["edit"] += obj
        text = K.read(os.path.join(folder, "delete.txt")) or ""
        parts["delete"] += [x.strip() for x in text.splitlines() if x.strip()]
        for kind, name, _ in EXTRA:
            if os.path.isfile(os.path.join(folder, name)):
                parts[kind] = os.path.join(folder, name)
    return parts


def apply(ws, parts):
    for r, src in sorted(parts["ws"].items()):
        os.makedirs(os.path.dirname(os.path.join(ws, r)), exist_ok=True)
        shutil.copyfile(src, os.path.join(ws, r))
    for r, src in sorted(parts["append"].items()):
        with open(src, "rb") as s, open(os.path.join(ws, r), "ab") as d:
            d.write(s.read())
    for e in parts["edit"]:
        path = os.path.join(ws, e["path"])
        text = K.read(path)
        if text is None or text.count(e["old"]) != 1:
            raise ValueError("edit.json: %r is not in %s exactly once" % (e["old"][:40], e["path"]))
        with open(path, "w", encoding="utf-8", newline="") as f:
            f.write(text.replace(e["old"], e["new"]))
    for r in parts["delete"]:
        os.remove(os.path.join(ws, r))


def key_leak(rep, root, desk, ws, where):
    keys = {}
    for f in K.walk(root, "evals/%s/key" % desk):
        with open(os.path.join(root, f), "rb") as fh:
            keys[hashlib.sha256(fh.read()).hexdigest()] = f
    for r, path in sorted(files(ws).items()):
        if r.startswith(".git/"):
            continue
        with open(path, "rb") as fh:
            h = hashlib.sha256(fh.read()).hexdigest()
        if h in keys or os.path.basename(r) in {os.path.basename(k) for k in keys.values()}:
            rep.fail(where, "SLF-KEY-LEAK", "the staged workspace holds %s, a copy of %s" % (r, keys.get(h, "a key file")),
                     "keep keys out of fixtures, start files and the plugin")


def judge_case(rep, root, desk, work, scen, golden, case):
    label = os.path.basename(case) if case else "golden"
    where, ws, key = K.rel(root, case or golden), os.path.join(work, "ws"), os.path.join(root, "evals", desk, scen["key"])
    try:
        parts = components(golden, case)
        apply(ws, parts)
    except (OSError, ValueError, KeyError) as exc:
        rep.fail(where, "SLF-CASE", "the case cannot be applied: %s" % exc, "fix the case files")
        return
    if parts["stream"] and parts["tools"] and score_rows(root, parts["stream"]) != [json.loads(x) for x in K.read(parts["tools"]).splitlines() if x.strip()]:
        rep.fail(where, "SLF-TOOLS", "tools.jsonl differs from the rows score.py derives from stream.jsonl", "regenerate it with tools/watch.py parse_stream")
    argv = ["--ws", ws, "--baseline", os.path.join(work, "baseline.json"), "--key", key, "--json"]
    for kind, _, flag in EXTRA:
        argv += [flag, parts[kind]] if parts[kind] else []
    rc, out, err = K.run_py(os.path.join(root, "evals", desk, "accept.py"), argv, cwd=root)
    try:
        res = json.loads(out)
        failed = sorted({c["id"] for c in res["checks"] if not c.get("pass")})
    except (ValueError, KeyError, TypeError):
        rep.fail(where, "SLF-ACCEPT-OUTPUT", "accept.py exit %s gave no accept.json object (%s)" % (rc, K.last_line(err)),
                 "accept.py --json prints {pass, checks: [{id, name, kind, pass, detail}]}")
        return
    if case is None and (rc != 0 or res.get("pass") is not True or failed):
        rep.fail(where, "SLF-GOLDEN", "golden fails %s (exit %s)" % (failed or "nothing, yet pass is not true", rc), "fix the golden, the key or accept.py")
    m = BROKEN_ID.match(label)
    if case is not None and (not m or failed != sorted(m.group(1).split("+")) or rc != (0 if res.get("pass") else 1)):
        rep.fail(where, "SLF-BROKEN", "broken %s fails %s (exit %s); it must fail on exactly %s"
                 % (label, failed or "nothing", rc, m.group(1) if m else "the code in its folder name"),
                 "make the case break one check only, named by its folder")
    tieout = os.path.join(root, "plugins", desk, "scripts", "tieout.py")
    if case is None and scen.get("kind") != "control" and os.path.isfile(tieout):
        rc2, out2, err2 = K.run_py(tieout, ["--ws", ws, "--json"], cwd=root)
        try:
            bad = [c["code"] for c in json.loads(out2)["checks"] if not c["pass"]]
        except (ValueError, KeyError, TypeError):
            bad = ["no JSON: %s" % K.last_line(err2)]
        if rc2 != 0 or bad:
            rep.fail(where, "SLF-TIEOUT", "the tie-out fails on the golden (%s); the recompute and the key disagree" % bad,
                     "fix the key, the rules or the golden until both agree")


def desk_selftest(rep, root, desk, tmp):
    ev = os.path.join(root, "evals", desk)
    if not os.path.isfile(os.path.join(ev, "accept.py")) or not K.walk(root, "evals/%s/key" % desk):
        rep.fail("evals/%s/" % desk, "SLF-ACCEPT", "the desk needs accept.py and a non-empty key/", "add both")
        return
    st = os.path.join(ev, "selftest")
    scen_ids = sorted(d for d in os.listdir(st) if os.path.isdir(os.path.join(st, d))) if os.path.isdir(st) else []
    goldens = brokens = n = 0
    for sid in scen_ids:
        scen, err = K.load_json(os.path.join(ev, "scenarios", sid + ".json"))
        if err or not isinstance(scen, dict) or not isinstance(scen.get("key"), str):
            rep.fail("evals/%s/selftest/%s/" % (desk, sid), "SLF-SCENARIO", "no scenario file with a key for this folder", "add scenarios/%s.json" % sid)
            continue
        out = os.path.join(tmp, "%s-%s" % (desk, sid), "staged")
        rc, _, err = K.run_py(os.path.join(root, "tools", "stage.py"), [desk, "--scenario", sid, "--out", out], cwd=root)
        if rc != 0:
            rep.fail("evals/%s/scenarios/%s.json" % (desk, sid), "SLF-STAGE", "stage.py exit %s: %s" % (rc, K.last_line(err)),
                     "fix the scenario, the fixture or tools/stage.py")
            continue
        key_leak(rep, root, desk, os.path.join(out, "ws"), "evals/%s/scenarios/%s.json" % (desk, sid))
        golden = os.path.join(st, sid, "golden")
        if not os.path.isdir(golden):
            rep.fail(K.rel(root, golden), "SLF-GOLDEN", "no golden case", "add golden/ with the expected final state")
            continue
        broken = os.path.join(st, sid, "broken")
        cases = [None] + [os.path.join(broken, b) for b in sorted(os.listdir(broken))] if os.path.isdir(broken) else [None]
        for case in cases:
            n += 1
            work = os.path.join(os.path.dirname(out), "case-%d" % n)
            shutil.copytree(out, work, symlinks=True)
            try:
                judge_case(rep, root, desk, work, scen, golden, case)
            finally:
                shutil.rmtree(work, ignore_errors=True)
        goldens, brokens = goldens + 1, brokens + len(cases) - 1
    if goldens < 1 or brokens < 3:
        rep.fail("evals/%s/selftest/" % desk, "SLF-FEW", "%d golden and %d broken cases; a desk needs 1 and 3" % (goldens, brokens),
                 "add cases until accept.py is shown to catch each kind of failure")
    runner = os.path.join(ev, "selftest_run.py")
    if os.path.isfile(runner):
        rc, out, err = K.run_py(runner, ["--json"], cwd=root, timeout=600)
        if rc != 0:
            try:
                wrong = [c["case"] for c in json.loads(out)["cases"] if not c["ok"]]
            except (ValueError, KeyError, TypeError):
                wrong = [K.last_line(err)]
            rep.fail(K.rel(root, runner), "SLF-RUNNER", "the desk's own self-test fails: %s" % wrong[:6], "run it alone and fix each case")


def body(a, rep):
    tmp = tempfile.mkdtemp(prefix="kwh-selftest-")
    try:
        for desk in K.desks(a.root):
            if os.path.isdir(os.path.join(a.root, "plugins", desk)) or os.path.isdir(os.path.join(a.root, "evals", desk)):
                desk_selftest(rep, a.root, desk, tmp)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    score = os.path.join(a.root, "tools", "score.py")
    rc, out, err = K.run_py(score, ["--selftest"], cwd=a.root) if os.path.isfile(score) else (0, "", "")
    if rc != 0:
        rep.fail("tools/score.py", "SLF-SCORE", "score.py --selftest fails: %s" % K.last_line(out + "\n" + err), "fix the stream parser or tools/testdata/")


if __name__ == "__main__":
    sys.exit(K.main("selftest", __doc__.split("\n")[2], body))
