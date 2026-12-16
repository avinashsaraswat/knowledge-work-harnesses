"""tools/checks/hygiene.py

Purpose: installing a desk changes nothing outside its job. Every Python file imports only the 3.9 standard library or repo modules,
  no network module, no encoder or serialiser, no dynamic code; uses no 3.10+ syntax; opens with
  the Purpose / Reads / Writes / Network: none / Exit codes header in its first 15 lines; and has
  200 lines or fewer. Plugin, lib and piece scripts never start a process and never hold a hook output
  this repo forbids; tools start only git, agy, ssh-keygen or this interpreter, never through a shell.
Reads: every *.py and *.sh file in the repo.
Writes: nothing.
Network: none
Exit codes: 0 no FAIL; 1 at least one FAIL; 2 the check crashed.

This file holds the forbidden hook outputs as data; it is the one place they appear. The artifact
folder's payload key may appear only in the shared gate, in a function that never opens, lists or
walks a path.
"""
import ast
import os
import sys

sys.dont_write_bytecode = True  # leave no bytecode cache in the checkout
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _checklib as K  # noqa: E402
import _stdlib39  # noqa: E402

HEADER = ("Purpose:", "Reads:", "Writes:", "Network: none", "Exit codes:")
NETWORK = {"socket", "ssl", "socketserver", "asyncio", "asynchat", "asyncore", "selectors", "urllib", "http",
           "ftplib", "smtplib", "smtpd", "poplib", "imaplib", "nntplib", "telnetlib", "xmlrpc", "webbrowser", "wsgiref"}
OPAQUE = {"base64", "binascii", "marshal", "pickle", "shelve", "ctypes"}
DYNAMIC_CALLS = {"eval", "exec", "compile", "__import__"}
SHELL_CALLS = {("os", n) for n in ("system", "popen", "execv", "execve", "execvp", "execl", "execlp", "spawnv", "spawnl")} | \
    {("pty", "spawn"), ("subprocess", "getoutput"), ("subprocess", "getstatusoutput")}
PROC_CALLS = {"run", "Popen", "call", "check_call", "check_output"}
OK_PROGRAMS = {"git", "agy", "ssh-keygen"}
NEW_TYPING = {"TypeAlias", "ParamSpec", "Concatenate", "TypeGuard", "Self", "Never", "LiteralString",
              "Required", "NotRequired", "Unpack", "TypeVarTuple", "override", "assert_never", "reveal_type"}
NO_OUTPUT_EXACT = {"allow", "ask", "force_ask", "auto_approve", "deny_unless_prior_grant", "overwrite",
                   "force_continue", "terminate"}
NO_OUTPUT_PART = ("permissionOverrides", "userMessage", "terminationBehavior", "transcriptPath",
                  "transcript.jsonl", "artifactDirectoryPath")
ARTIFACT_KEY, GATE_FILES = "artifactDirectoryPath", ("lib/gate.py", "_gate.py")  # the gate compares paths only
OPENERS = {"open", "os.listdir", "os.scandir", "os.walk", "os.stat", "os.lstat", "glob.glob", "glob.iglob", "io.open"}
SHIPPED = ("plugins/", "lib/", "template/plugin/", "tools/probe/kwh-probe/", "pieces/", "recipes/")


def allowed_stdlib():
    names = set(_stdlib39.NAMES)
    if hasattr(sys, "stdlib_module_names"):
        names &= set(sys.stdlib_module_names) | {"__future__"}
    return names


def local_modules(root, files):
    names = {os.path.basename(f)[:-3] for f in files if f.endswith(".py")}
    names |= {f.split("/")[-2] for f in files if f.endswith("/__init__.py")}
    names |= {"_" + os.path.basename(f)[:-3] for f in files if f.startswith("lib/") and f.endswith(".py")}
    return names  # lib/<x>.py ships inside each plugin as scripts/_<x>.py


def dotted(node):
    parts = []
    while isinstance(node, ast.Attribute):
        parts.append(node.attr)
        node = node.value
    if isinstance(node, ast.Name):
        parts.append(node.id)
    return ".".join(reversed(parts))


def has_union(node):
    return node is not None and any(isinstance(n, ast.BinOp) and isinstance(n.op, ast.BitOr) for n in ast.walk(node))


def imports(rep, f, tree, stdlib, local, shipped):
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            mods = [a.name for a in node.names]
        elif isinstance(node, ast.ImportFrom) and not node.level:
            mods = [node.module or ""]
            if node.module == "typing" and {a.name for a in node.names} & NEW_TYPING:
                rep.fail("%s:%d" % (f, node.lineno), "HYG-PY39", "imports typing names added after 3.9", "drop them")
        else:
            continue
        for m in mods:
            top, where = m.split(".")[0], "%s:%d" % (f, node.lineno)
            if top in NETWORK:
                rep.fail(where, "HYG-NETWORK", "imports %s, a network module" % m, "remove it; nothing here talks to a network")
            elif top in OPAQUE:
                rep.fail(where, "HYG-OPAQUE", "imports %s (encoding, serialised or foreign code)" % m, "use plain JSON and text")
            elif top == "subprocess" and shipped:
                rep.fail(where, "HYG-PROCESS", "a shipped script imports subprocess", "plugin, lib and piece scripts start no process")
            elif top not in stdlib and top not in local:
                rep.fail(where, "HYG-IMPORT", "imports %s, outside the Python 3.9 standard library" % m, "use the standard library only")


def calls(rep, f, tree, shipped):
    for node in ast.walk(tree):
        where = "%s:%d" % (f, getattr(node, "lineno", 0))
        if type(node).__name__ in ("Match", "TryStar"):
            rep.fail(where, "HYG-PY39", "uses %s syntax, added after 3.9" % type(node).__name__, "rewrite for Python 3.9")
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            if has_union(node.returns) or any(has_union(a.annotation) for a in node.args.args + node.args.kwonlyargs):
                rep.fail(where, "HYG-PY39", "an X | Y annotation", "use typing.Optional or Union, or drop the annotation")
        if isinstance(node, ast.AnnAssign) and has_union(node.annotation):
            rep.fail(where, "HYG-PY39", "an X | Y annotation", "use typing.Optional or Union")
        if isinstance(node, ast.FunctionDef) and any(isinstance(n, ast.Constant) and n.value == ARTIFACT_KEY for n in ast.walk(node)) \
                and any(isinstance(n, ast.Call) and dotted(n.func) in OPENERS for n in ast.walk(node)):
            rep.fail(where, "HYG-ARTIFACT-READ", "a function that reads the artifact folder path also opens, lists or walks a path",
                     "compare paths only; a hook never reads the artifact folder")
        gate_key = node.value == ARTIFACT_KEY and f.endswith(GATE_FILES) if isinstance(node, ast.Constant) else False
        if isinstance(node, ast.Constant) and isinstance(node.value, str) and shipped and not gate_key and (
                node.value in NO_OUTPUT_EXACT or any(p in node.value for p in NO_OUTPUT_PART)):
            rep.fail(where, "HYG-HOOK-OUTPUT", "holds %r, an output or input a hook here must never use" % node.value[:40],
                     "hooks deny or say nothing; they never grant, rewrite, speak as the user or read the transcript")
        if not isinstance(node, ast.Call):
            continue
        name, kw = dotted(node.func), {k.arg for k in node.keywords}
        if name in DYNAMIC_CALLS or name.endswith(".fromhex"):
            rep.fail(where, "HYG-DYNAMIC", "calls %s" % name, "no dynamic code or encoded data")
        if tuple(name.rsplit(".", 1)) in SHELL_CALLS:
            rep.fail(where, "HYG-SHELL", "calls %s, which goes through a shell or replaces the process" % name, "use subprocess.run with a list")
        if name == "zip" and "strict" in kw or name.startswith("glob.") and kw & {"root_dir", "dir_fd", "include_hidden"} or \
                name == "isinstance" and len(node.args) > 1 and has_union(node.args[1]):
            rep.fail(where, "HYG-PY39", "uses a form of %s added after 3.9" % name, "rewrite for Python 3.9")
        if name.startswith("subprocess.") and name.split(".")[1] in PROC_CALLS:
            shell = [k for k in node.keywords if k.arg == "shell" and not (isinstance(k.value, ast.Constant) and k.value.value is False)]
            first = node.args[0] if node.args else None
            head = first.elts[0] if isinstance(first, (ast.List, ast.Tuple)) and first.elts else None
            prog = head.value if isinstance(head, ast.Constant) else dotted(head) if head is not None else None
            if shell or isinstance(first, (ast.Constant, ast.JoinedStr)):
                rep.fail(where, "HYG-SHELL", "starts a process through a shell or a command string", "pass a list and no shell")
            elif isinstance(head, ast.Constant) and prog not in OK_PROGRAMS:
                rep.fail(where, "HYG-PROCESS", "starts %r; tools start only git, agy or sys.executable" % prog, "drop the call")
            elif head is not None and not isinstance(head, ast.Constant) and prog not in OK_PROGRAMS | {"sys.executable"}:
                rep.review(where, "HYG-PROCESS", "starts the program held in %s" % (prog or "an expression"),
                           "confirm it is git, agy or a Python interpreter, and say so in the header")


def body(a, rep):
    root = a.root
    files = K.walk(root)
    stdlib, local = allowed_stdlib(), local_modules(root, files)
    for f in files:
        if not f.endswith((".py", ".sh")):
            continue
        text = K.read(os.path.join(root, f))
        if text is None:
            rep.fail(f, "HYG-TEXT", "not UTF-8 text", "save it as UTF-8")
            continue
        lines = text.splitlines()
        missing = [h for h in HEADER if h not in "\n".join(lines[:15])]
        if missing:
            rep.fail(f, "HYG-HEADER", "the first 15 lines lack %s" % ", ".join(missing), "open the file with the five-line header")
        if len(lines) > 200:
            rep.fail(f, "HYG-LINES", "%d lines; the cap is 200" % len(lines), "split a helper module out")
        if not f.endswith(".py"):
            continue
        try:
            tree = ast.parse(text, filename=f)
        except SyntaxError as exc:
            (rep.review if f.startswith("tools/probe/") else rep.fail)(
                "%s:%s" % (f, exc.lineno), "HYG-PARSE", "does not parse on Python %d.%d: %s" % (sys.version_info[0], sys.version_info[1], exc.msg),
                "keep to Python 3.9 syntax (a probe script may be broken on purpose; say so in its header)")
            continue
        shipped = f.startswith(SHIPPED)
        imports(rep, f, tree, stdlib, local, shipped)
        calls(rep, f, tree, shipped)


if __name__ == "__main__":
    sys.exit(K.main("hygiene", __doc__.split("\n")[2], body))
