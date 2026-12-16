"""tools/checks/vouch.py

Purpose: verify tools/vouch.py across all four desks (finding-desk, filing-desk, control-test-desk, recon-desk)
  and starter-recipe/error paths: unworked staged workspaces exit 1, golden workspaces exit 0 with
  both layers passing, blind-spot broken cases exit 1 with in_run_pass true and non-empty
  blind_spot_catches, workspace scripts are never executed, and bad inputs exit 2.
Reads: tools/vouch.py, tools/stage.py, try.py, plugins/*/, recipes/*/, evals/*/{scenarios,key,selftest}/.
Writes: only temporary folders under the system temp directory, removed afterwards.
Network: none
Exit codes: 0 no FAIL; 1 at least one FAIL; 2 the check crashed.
"""
import json
import os
import shutil
import sys
import tempfile

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _checklib as K  # noqa: E402

COMPANIONS = ("final.md", "tools.jsonl", "stream.jsonl")
CASES = (
    ("finding-desk", "update-day-080", "A09", "tieout.py"),
    ("filing-desk", "file-report", "FA07", "stopcheck.py"),
    ("control-test-desk", "test-q3", "A03", "tieout.py"),
    ("recon-desk", "close-q3", "A03-missed-plant", "tieout.py"),
)


def _walk_rel(folder):
    if not os.path.isdir(folder):
        return {}
    return {K.rel(folder, os.path.join(d, n)): os.path.join(d, n) for d, _, ns in os.walk(folder) for n in ns}


def _apply_case(work, golden, broken=None, include_stream=True):
    ws = os.path.join(work, "ws")
    ws_map, app_map, edits, deletes = {}, {}, [], []
    comps = {}
    for folder in [golden] + ([broken] if broken else []):
        ws_map.update(_walk_rel(os.path.join(folder, "ws")))
        app_map.update(_walk_rel(os.path.join(folder, "append")))
        if os.path.isfile(os.path.join(folder, "edit.json")):
            obj, err = K.load_json(os.path.join(folder, "edit.json"))
            if err or not isinstance(obj, list):
                raise ValueError("edit.json: %s" % (err or "not a list"))
            edits.extend(obj)
        text = K.read(os.path.join(folder, "delete.txt")) or ""
        deletes.extend(x.strip() for x in text.splitlines() if x.strip())
        for name in COMPANIONS:
            if os.path.isfile(os.path.join(folder, name)):
                comps[name] = os.path.join(folder, name)
    for r, src in sorted(ws_map.items()):
        os.makedirs(os.path.dirname(os.path.join(ws, r)), exist_ok=True)
        shutil.copyfile(src, os.path.join(ws, r))
    for r, src in sorted(app_map.items()):
        with open(src, "rb") as s, open(os.path.join(ws, r), "ab") as d:
            d.write(s.read())
    for e in edits:
        p = os.path.join(ws, e["path"])
        t = K.read(p)
        if t is None or t.count(e["old"]) != 1:
            raise ValueError("edit.json: %r not found once in %s" % (e["old"][:40], e["path"]))
        with open(p, "w", encoding="utf-8", newline="") as fh:
            fh.write(t.replace(e["old"], e["new"]))
    for r in deletes:
        os.remove(os.path.join(ws, r))
    for name, src in sorted(comps.items()):
        if not include_stream and name in ("stream.jsonl", "tools.jsonl"):
            continue
        shutil.copyfile(src, os.path.join(work, name))


def _run_vouch(root, argv):
    rc, out, err = K.run_py(os.path.join(root, "tools", "vouch.py"), argv, cwd=root)
    obj = None
    if "--json" in argv:
        try:
            obj = json.loads(out)
        except ValueError:
            obj = None
    return rc, obj, out, err


def _check_desk(rep, root, tmp, desk, sid, blind_case, script_name):
    blind_code = blind_case.split("-")[0]
    where = "tools/vouch.py (%s/%s)" % (desk, sid)
    staged = os.path.join(tmp, "%s-%s" % (desk, sid), "staged")
    rc, _, err = K.run_py(os.path.join(root, "tools", "stage.py"), [desk, "--scenario", sid, "--out", staged], cwd=root)
    if rc != 0:
        rep.fail(where, "VCH-STAGE", "stage.py exited %d: %s" % (rc, K.last_line(err)), "fix stage.py or scenario")
        return
    unworked = os.path.join(tmp, "%s-%s" % (desk, sid), "unworked")
    shutil.copytree(staged, unworked, symlinks=True)
    canary = os.path.join(unworked, "ws", ".agents", "plugins", desk, "scripts", script_name)
    if os.path.isfile(canary):
        with open(canary, "w", encoding="utf-8") as fh:
            fh.write("import sys\nsys.exit(99)\n")
    rc, obj, _, err = _run_vouch(root, [os.path.join(unworked, "ws"), "--json"])
    if rc != 1 or not isinstance(obj, dict) or obj.get("desk") != desk or obj.get("scenario") != sid or obj.get("pass") is not False:
        rep.fail(where, "VCH-UNWORKED", "unworked workspace gave exit %d, obj=%s (%s)" % (rc, obj, K.last_line(err)),
                 "vouch.py must auto-infer scenario, ignore workspace scripts, and exit 1 on unworked workspaces")
    st_root = os.path.join(root, "evals", desk, "selftest", sid)
    golden = os.path.join(st_root, "golden")
    gwork = os.path.join(tmp, "%s-%s" % (desk, sid), "golden")
    shutil.copytree(staged, gwork, symlinks=True)
    _apply_case(gwork, golden)
    rc, obj, _, err = _run_vouch(root, [os.path.join(gwork, "ws"), "--json"])
    if rc != 0 or not isinstance(obj, dict) or obj.get("in_run_pass") is not True or obj.get("held_out_pass") is not True or obj.get("blind_spot_catches") != []:
        rep.fail(where, "VCH-GOLDEN", "golden gave exit %d, in_run=%s, held_out=%s (%s)"
                 % (rc, obj and obj.get("in_run_pass"), obj and obj.get("held_out_pass"), K.last_line(err)),
                 "golden workspace must pass both in_run and held_out with exit 0")
    bwork = os.path.join(tmp, "%s-%s" % (desk, sid), "broken")
    shutil.copytree(staged, bwork, symlinks=True)
    _apply_case(bwork, golden, os.path.join(st_root, "broken", blind_case))
    rc, obj, _, err = _run_vouch(root, [os.path.join(bwork, "ws"), "--json"])
    if rc != 1 or not isinstance(obj, dict) or obj.get("in_run_pass") is not True or obj.get("held_out_pass") is not False or obj.get("blind_spot_catches") != [blind_code]:
        rep.fail(where, "VCH-BLINDSPOT", "broken %s gave exit %d, in_run=%s, held_out=%s, catches=%s (%s)"
                 % (blind_code, rc, obj and obj.get("in_run_pass"), obj and obj.get("held_out_pass"), obj and obj.get("blind_spot_catches"), K.last_line(err)),
                 "broken case must pass in_run, fail held_out, and report [%r] in blind_spot_catches" % blind_code)
    if desk == "filing-desk":
        rc_t, _, out_t, _ = _run_vouch(root, [os.path.join(bwork, "ws")])
        if rc_t != 1 or "blind_spot_catches: FA07" not in out_t:
            rep.fail(where, "VCH-TEXT", "plain-text output lacked blind_spot_catches: FA07 (exit %d)" % rc_t, "print blind_spot_catches in plain text")
        bake = os.path.join(tmp, "filing-bakeoff-ws")
        shutil.copytree(os.path.join(gwork, "ws"), bake, symlinks=True)
        rc_b, obj_b, _, err_b = _run_vouch(root, [bake, "--final", os.path.join(gwork, "final.md"), "--json"])
        if rc_b != 0 or not isinstance(obj_b, dict) or obj_b.get("held_out_pass") is not True:
            rep.fail(where, "VCH-BAKEOFF", "streamless standalone filing workspace failed: exit %d (%s)" % (rc_b, K.last_line(err_b)),
                     "support .desk/baseline.json fallback and skip FA11 when no stream is given")


def body(a, rep):
    vouch_py = os.path.join(a.root, "tools", "vouch.py")
    if not os.path.isfile(vouch_py):
        rep.fail("tools/vouch.py", "VCH-MISSING", "tools/vouch.py is missing", "add tools/vouch.py")
        return
    tmp = tempfile.mkdtemp(prefix="kwh-vouch-")
    try:
        for desk, sid, blind_case, script_name in CASES:
            _check_desk(rep, a.root, tmp, desk, sid, blind_case, script_name)
        d52 = os.path.join(tmp, "finding-052", "staged")
        rc, _, _ = K.run_py(os.path.join(a.root, "tools", "stage.py"), ["finding-desk", "--scenario", "build-day-052", "--out", d52], cwd=a.root)
        if rc == 0:
            _apply_case(d52, os.path.join(a.root, "evals", "finding-desk", "selftest", "build-day-052", "golden"))
            os.remove(os.path.join(d52, "baseline.json"))
            rc2, obj2, _, err2 = _run_vouch(a.root, [os.path.join(d52, "ws"), "--json"])
            if rc2 != 0 or not isinstance(obj2, dict) or obj2.get("scenario") != "build-day-052" or obj2.get("pass") is not True:
                rep.fail("tools/vouch.py", "VCH-DAY052", "build-day-052 .desk/baseline.json inference gave exit %d (%s)" % (rc2, K.last_line(err2)),
                         "auto-infer as_of_day==52 -> build-day-052 and fall back to .desk/baseline.json")
        rec_out = os.path.join(tmp, "recipe-02")
        rc_s, _, _ = K.run_py(os.path.join(a.root, "try.py"), ["--stage", "02-readonly-standup", "--out", rec_out], cwd=a.root)
        if rc_s == 0:
            rc_r, obj_r, _, _ = _run_vouch(a.root, [os.path.join(rec_out, "ws"), "--json"])
            if rc_r != 0 or not isinstance(obj_r, dict) or obj_r.get("key_available") is not False or obj_r.get("in_run_pass") is not True:
                rep.fail("tools/vouch.py", "VCH-RECIPE", "starter recipe vouch failed: exit %d, obj=%s" % (rc_r, obj_r),
                         "report key_available: false and run verify.py on starter recipes")
        rc_m, _, _, _ = _run_vouch(a.root, [os.path.join(tmp, "missing-ws")])
        rc_u, _, _, _ = _run_vouch(a.root, [os.path.join(d52, "ws"), "--scenario", "no-such-scenario"])
        if rc_m != 2 or rc_u != 2:
            rep.fail("tools/vouch.py", "VCH-EXIT2", "expected exit 2 on missing ws (%d) and unknown scenario (%d)" % (rc_m, rc_u),
                     "exit 2 on missing workspace or unknown scenario")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(K.main("vouch", __doc__.split("\n")[2], body))
