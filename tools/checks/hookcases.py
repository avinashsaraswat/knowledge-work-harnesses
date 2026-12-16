"""tools/checks/hookcases.py

Purpose: replay every evals/<desk>/hook-cases/*.json through the desk's real hook script under
  this interpreter with -I, in a throwaway workspace; then, for every hook, a foreign workspace
  (no opt-in file: no output, no file changed) and, for every PreToolUse hook, two forced errors
  that must be refused. Also compiles every plugin and lib script.
Reads: plugins/<desk>/ (hooks.json, scripts/), evals/<desk>/hook-cases/, lib/*.py.
Writes: only temporary workspaces, removed afterwards.
Network: none
Exit codes: 0 no FAIL; 1 at least one FAIL; 2 the check crashed.

Case file: {"id" = file stem, "desc", "hook" (optional; default the desk's PreToolUse hook),
"event" (optional), "files_before" {path: text or "@data/x"}, "opt_in" (object or "@data/x"),
"baseline" (optional, to .desk/baseline.json), "state" {name: text or true} (to .desk/state/),
"links" (optional) {path: target} symbolic links, both relative to the workspace (".." may leave it),
"payload" (object, or a string sent as-is), "expect" {"decision": none|deny|continue|inject,
"code"}, "files_after" (optional) {path: text, "@data/x", true (exists) or null (absent)}.
In files_before, opt_in and payload, "@fill/<n>" stands for n bytes of plain ASCII text lines.
"""
import glob
import json
import os
import py_compile
import shutil
import sys
import tempfile

sys.dont_write_bytecode = True  # leave no bytecode cache in the checkout
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _checklib as K  # noqa: E402
import _hookrun as H  # noqa: E402

OBSERVED = {"read_file", "write_file", "edit_file", "run_command", "list_dir", "invoke_subagent", "send_message"}
DOCUMENTED = {"view_file", "write_to_file", "replace_file_content", "multi_replace_file_content", "grep_search", "find_by_name"}
DECISIONS = {"none", "deny", "continue", "inject"}


def run_one(rep, where, plugin, desk, cmd, event, timeout, setup, stdin, expect, files_after=None, foreign=False):
    tmp, ws, plug = H.make_ws(plugin, desk)
    try:
        setup(ws)
        text = stdin if isinstance(stdin, str) else json.dumps(H.resolve(stdin, None, ws))
        before = H.snapshot(ws)
        rc, out, err, timed_out = H.run(cmd, plug, text.replace("<ws>", ws), timeout)
        for code, msg in H.judge(event, expect, rc, out, timed_out, timeout):
            rep.fail(where, code, "%s (stderr: %s)" % (msg, K.last_line(err)) if err.strip() else msg,
                     "fix the hook script or the case's expectation")
        moved = H.changed(before, H.snapshot(ws))
        caches = [p for p in moved if "/__pycache__/" in p]
        if foreign and [p for p in moved if p not in caches]:
            rep.fail(where, "HKC-FOREIGN-WRITE", "a hook changed a workspace with no opt-in file: %s" % moved[:3],
                     "return before touching anything when the opt-in file is absent")
        if caches:
            rep.review(where, "HKC-PYCACHE", "the hook wrote bytecode into the installed plugin folder",
                       "set sys.dont_write_bytecode = True before the script's local imports")
        for p, want in sorted((files_after or {}).items()):
            path = os.path.join(ws, *p.split("/"))
            have = K.read(path) if os.path.isfile(path) else None
            ok = (want is None and not os.path.exists(path)) or (want is True and os.path.exists(path)) or \
                (isinstance(want, str) and have == want)
            if not ok:
                rep.fail(where, "HKC-FILES-AFTER", "%s is not as the case expects after the hook" % p, "fix the hook or files_after")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def case_setup(case, data_dir, opt_in_path):
    def setup(ws):
        for p, v in sorted((case.get("files_before") or {}).items()):
            H.put(ws, p, H.resolve(v, data_dir, ws))
        for key, dest in (("opt_in", opt_in_path), ("baseline", ".desk/baseline.json")):
            if key in case:
                v = H.resolve(case[key], data_dir, ws)
                H.put(ws, dest, v if isinstance(v, str) else json.dumps(v))
        for name, v in sorted((case.get("state") or {}).items()):
            if v is not None and v is not False:
                H.put(ws, ".desk/state/" + name, "" if v is True else str(v))
        for link, target in sorted((case.get("links") or {}).items()):
            path = os.path.normpath(os.path.join(ws, *link.split("/")))
            os.makedirs(os.path.dirname(path), exist_ok=True)
            os.symlink(os.path.normpath(os.path.join(ws, *target.split("/"))), path)
    return setup


def desk_cases(rep, root, desk):
    plugin = os.path.join(root, "plugins", desk)
    spec, err = K.load_json(os.path.join(plugin, "hooks.json"))
    if err or not isinstance(spec, dict):
        return
    policy, _ = K.load_json(os.path.join(plugin, "scripts", "policy.json"))
    opt_in = (policy or {}).get("opt_in") or ".desk/%s.json" % desk
    gate = next((n for n in spec if any(ev == "PreToolUse" for ev, _, _ in H.handlers(spec, n))), None)
    cdir = os.path.join(root, "evals", desk, "hook-cases")
    files = sorted(glob.glob(os.path.join(cdir, "*.json")))
    if gate and not files:
        rep.fail("evals/%s/hook-cases/" % desk, "HKC-NONE", "the desk has a gate and no hook cases", "add cases, one per gate code")
    seen, sample_optin = set(), None
    for f in files:
        where = K.rel(root, f)
        case, err = K.load_json(f)
        hook = case.get("hook", gate) if isinstance(case, dict) else None
        expect = case.get("expect") if isinstance(case, dict) else None
        runs = [h for h in H.handlers(spec, hook) if not case.get("event") or h[0] == case.get("event")] if hook else []
        if err or not isinstance(expect, dict) or expect.get("decision") not in DECISIONS or "payload" not in case:
            rep.fail(where, "HKC-CASE", err or "needs payload and expect.decision in %s" % sorted(DECISIONS), "see the case format in this file's header")
            continue
        if case.get("id") != os.path.basename(f)[:-5] or not runs:
            rep.fail(where, "HKC-CASE", "id must equal the file name and hook must name a hook in hooks.json", "fix id or hook")
            continue
        call = case["payload"].get("toolCall") if isinstance(case["payload"], dict) else None
        tool = call.get("name") if isinstance(call, dict) else None
        seen |= {"observed"} if tool in OBSERVED else {"documented"} if tool in DOCUMENTED else set()
        sample_optin = sample_optin or case.get("opt_in")
        event, cmd, timeout = runs[0]
        try:
            setup = case_setup(case, os.path.join(cdir, "data"), opt_in)
            payload = H.resolve(case["payload"], os.path.join(cdir, "data"), "<ws>")
        except KeyError as exc:
            rep.fail(where, "HKC-DATA", str(exc), "add the data file or fix the @data/ path")
            continue
        run_one(rep, where, plugin, desk, cmd, event, timeout, setup, payload, expect, case.get("files_after"))
    if gate and files and seen != {"observed", "documented"}:
        rep.fail("evals/%s/hook-cases/" % desk, "HKC-FAMILY", "cases cover only the %s tool names" % (sorted(seen) or ["no known"]),
                 "add cases for both write_file-family and write_to_file-family names")
    synthesized(rep, root, desk, plugin, spec, opt_in, sample_optin, os.path.join(cdir, "data"))


def synthesized(rep, root, desk, plugin, spec, opt_in, sample_optin, data_dir):
    write = {"toolCall": {"name": "write_file", "args": {"Path": "<ws>/notes.md", "Content": "x\n"}},
             "workspacePaths": ["<ws>"], "conversationId": "conv-foreign", "stepIdx": 1}
    plain = {"workspacePaths": ["<ws>"], "conversationId": "conv-foreign"}
    for name in sorted(spec):
        for event, cmd, timeout in H.handlers(spec, name):
            where = "plugins/%s/hooks.json#%s" % (desk, name)
            payloads = [write, dict(write, toolCall={"name": "write_to_file", "args": {"TargetFile": "<ws>/notes.md"}})] \
                if event in ("PreToolUse", "PostToolUse") else [plain]
            for p in payloads:
                run_one(rep, where + " foreign", plugin, desk, cmd, event, timeout, lambda ws: None, p,
                        {"decision": "none"}, foreign=True)
            if event != "PreToolUse":
                continue
            try:
                optin = H.resolve(sample_optin, data_dir, "") if sample_optin is not None else {}
            except KeyError:
                optin = {}
            text = optin if isinstance(optin, str) else json.dumps(optin)
            setup = (lambda t: lambda ws: H.put(ws, opt_in, t))(text)
            run_one(rep, where + " unreadable-payload", plugin, desk, cmd, event, timeout, setup, "{not json",
                    {"decision": "deny", "code": "G9"})
            odd = dict(write, toolCall="write_file")
            run_one(rep, where + " malformed-toolCall", plugin, desk, cmd, event, timeout, setup, odd, {"decision": "deny"})


def compile_all(rep, root):
    tmp = tempfile.mkdtemp(prefix="kwh-pyc-")
    try:
        for f in K.walk(root, "plugins") + K.walk(root, "lib") + K.walk(root, "recipes"):
            if f.endswith(".py"):
                try:
                    py_compile.compile(os.path.join(root, f), cfile=os.path.join(tmp, "x.pyc"), doraise=True)
                except py_compile.PyCompileError as exc:
                    rep.fail(f, "HKC-COMPILE", "does not compile on Python %d.%d: %s" % (sys.version_info[:2] + (exc.msg.strip()[-120:],)),
                             "keep to Python 3.9 syntax")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def body(a, rep):
    compile_all(rep, a.root)
    for desk in K.desks(a.root):
        if os.path.isfile(os.path.join(a.root, "plugins", desk, "hooks.json")):
            desk_cases(rep, a.root, desk)


if __name__ == "__main__":
    sys.exit(K.main("hookcases", __doc__.split("\n")[2], body))
