"""tools/checks/receipts.py

Purpose: every run counts, and a receipt names what produced it. Every declared run has a receipt or is OPEN
  (FAIL under --release); no receipt lacks a declaration; declarations carry hashes and bars; each run.json
  validates against docs/run.schema.json, names one gemini- model per batch, a date with no clock time, and the
  declared hashes, and its report_matches_record agrees with its denials, split by code; no scrub residue
  remains; receipts and declarations are append-only against --base; a declaration's first commit comes before
  its receipts'; a held-out re-run after its key was revealed reads "seen, not counted"; RUNS.md regenerates.
Reads: evals/*/batches/*.json, evals/*/receipts/**, evals/*/scenarios/, evals/*/RUNS.md, docs/*.schema.json;
  runs tools/score.py --verify; runs read-only git commands in --ci and --release.
Writes: nothing.
Network: none
Exit codes: 0 no FAIL; 1 at least one FAIL; 2 the check crashed.
"""
import collections
import getpass
import os
import re
import sys

sys.dont_write_bytecode = True  # leave no bytecode cache in the checkout
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _checklib as K  # noqa: E402

MODEL = re.compile(r"^gemini-(?:4-neon|4-argon|3\.8-flash|3\.6-flash|3-(?:pro|flash)|2\.5-(?:pro|flash)|2\.0-flash|synthetic)(?:-[a-z0-9.]+)*$")
DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
OK_MAIL = re.compile(r"@(example\.(com|org|net)|[\w.-]+\.(test|invalid|example))$", re.I)
RESIDUE = [(re.compile(r"/(Users|home)/[^/\s\"']+"), "a home path"), (re.compile(r"/private/(var|tmp)/|/var/folders/"), "a temp path"),
           (re.compile(r"file://"), "a file URI"), (re.compile(r"\b[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\b", re.I), "a UUID-shaped id"),
           (re.compile(r"(?<![\d:])\d{1,2}:\d{2}(:\d{2})?(?![\d:])"), "a time of day"), (re.compile(r"\"(log_uri|workspace_uris)\""), "a stream field scrub.py drops")]
EMAIL = re.compile(r"[\w.%+-]+@(?:[\w-]+\.)+[A-Za-z]{2,}")
REQUIRED = ("agy_version", "model", "command", "hashes", "date", "left_the_machine", "run_by")


def residue(rep, root, files, user):
    for f in files:
        text = K.read(os.path.join(root, f))
        if text is None:
            rep.fail(f, "RCP-BINARY", "receipts hold text only", "remove the binary file")
            continue
        for n, line in enumerate(text.splitlines(), 1):
            hits = [why for rx, why in RESIDUE if rx.search(line)]
            hits += ["an email address"] if any(not OK_MAIL.search(m) for m in EMAIL.findall(line)) else []
            hits += ["the local user name"] if user and re.search(r"\b%s\b" % re.escape(user), line, re.I) else []
            if hits:
                rep.fail("%s:%d" % (f, n), "RCP-RESIDUE", "scrub residue: %s" % ", ".join(hits),
                         "rescore the run so scrub.py replaces it, or move the receipt to .runs/held/")


def declaration(rep, root, desk, path, schema, common):
    r, (d, err) = K.rel(root, path), K.load_json(path)
    if err or not isinstance(d, dict):
        rep.fail(r, "RCP-DECL", err or "not an object", "rewrite it with tools/declare.py")
        return None
    for e in (common.check_schema(schema, d) if schema and common else [])[:5]:
        rep.fail(r, "RCP-DECL-SCHEMA", e, "match docs/batch.schema.json")
    if d.get("batch_id") != os.path.basename(path)[:-5] or d.get("desk") != desk:
        rep.fail(r, "RCP-DECL-ID", "batch_id or desk differs from the file's place", "keep evals/<desk>/batches/<batch_id>.json")
    if not MODEL.match(str(d.get("model", ""))):
        rep.fail(r, "RCP-MODEL", "model %r is not a gemini- slug" % d.get("model"), "declare one gemini- slug per batch")
    scen = d.get("scenarios") if isinstance(d.get("scenarios"), list) else []
    if not isinstance(d.get("hashes"), dict) or not d["hashes"] or not scen or not all(
            isinstance(s, dict) and isinstance(s.get("id"), str) and s.get("bars") and isinstance(s.get("runs"), list) for s in scen):
        rep.fail(r, "RCP-DECL-HASHES", "a declaration needs content hashes and, per scenario, bars and run ids", "declare with tools/declare.py after freeze")
        return None
    return d


def run_receipt(rep, root, desk, bid, run, decl, scen_id, schema, common):
    folder = "evals/%s/receipts/%s/%s" % (desk, bid, run)
    where = folder + "/run.json"
    rj, err = K.load_json(os.path.join(root, where))
    if err or not isinstance(rj, dict):
        return rep.fail(where, "RCP-RUN", err or "not an object", "rescore the run with tools/score.py")
    for e in (common.check_schema(schema, rj) if schema and common else [])[:5]:
        rep.fail(where, "RCP-SCHEMA", e, "match docs/run.schema.json")
    ident = {"run_id": run, "batch_id": bid, "desk": desk, "scenario": scen_id, "model": decl.get("model"), "agy_version": decl.get("agy_version")}
    for k, want in [(k, v) for k, v in sorted(ident.items()) if rj.get(k) != v]:
        rep.fail(where, "RCP-IDENT", "%s is %r; the folder and declaration say %r" % (k, rj.get(k), want), "one model and one agy version per batch; rescore")
    missing = [k for k in REQUIRED if rj.get(k) in (None, "", {}, []) and not (rj.get("kind") == "demo" and k in ("agy_version", "command"))]
    if missing:
        rep.fail(where, "RCP-FIELDS", "run.json lacks %s" % ", ".join(missing), "rescore; a receipt names what produced it and what left the machine")
    if not DATE.match(str(rj.get("date", ""))):
        rep.fail(where, "RCP-DATE", "date %r is not YYYY-MM-DD" % rj.get("date"), "record the date only")
    for k in [k for k in ("model_echoed", "subagent_model") if rj.get(k) not in (None, "inherit") and not MODEL.match(str(rj.get(k)))]:
        rep.fail(where, "RCP-MODEL", "%s %r is not a gemini- slug" % (k, rj.get(k)), "record what the stream echoed")
    scen, _ = K.load_json(os.path.join(root, "evals", desk, "scenarios", scen_id + ".json"))
    dh, rh = decl.get("hashes") or {}, rj.get("hashes") if isinstance(rj.get("hashes"), dict) else {}
    want = {k: dh.get(k) for k in ("plugin_tree", "fixture_tree", "accept")}
    for k, group in (("key", "keys"), ("prompt", "prompts")):
        want[k] = (dh.get(group) or {}).get((scen or {}).get(k, ""))
    diff = sorted(k for k, v in want.items() if v is not None and rh.get(k) != v)
    if diff:
        rep.fail(where, "RCP-HASH", "hashes differ from the declaration: %s" % ", ".join(diff), "this run used other content; it belongs to another batch")
    rec = rj.get("report_matches_record") if isinstance(rj.get("report_matches_record"), dict) else {}  # recorded, never the outcome
    codes = {c: v for c, v in (rec.get("denial_codes") or {}).items() if isinstance(v, dict)}
    if rec and ({c: v.get("count") for c, v in codes.items()} != dict(collections.Counter(x.get("code") for x in rj.get("denials") or [] if isinstance(x, dict)))
                or rec.get("matches") != (not rec.get("claimed_not_in_diff") and all(v.get("mentioned") is not False for v in codes.values()))):
        rep.fail(where, "RCP-REPORT", "report_matches_record disagrees with the denials list, split by code, or with its own parts", "rescore the run")
    acc, err = K.load_json(os.path.join(root, folder, "accept.json"))
    if rj.get("held"):
        return
    if err or not isinstance(acc, dict) or not isinstance(acc.get("pass"), bool) or not isinstance(acc.get("checks"), list):
        rep.fail(folder + "/accept.json", "RCP-ACCEPT", err or "needs {pass, checks}", "rescore the run")
    elif rj.get("outcome") in ("PASS", "FAIL") and (rj["outcome"] == "PASS") != acc["pass"]:
        rep.fail(where, "RCP-OUTCOME", "outcome %s disagrees with accept.json pass %s" % (rj["outcome"], acc["pass"]), "rescore the run")


def desk_receipts(rep, root, desk, schemas, common):
    ev = os.path.join(root, "evals", desk)
    bdir, rdir = os.path.join(ev, "batches"), os.path.join(ev, "receipts")
    decls = {}
    for n in [n for n in (sorted(os.listdir(bdir)) if os.path.isdir(bdir) else []) if n.endswith(".json")]:
        decls[n[:-5]] = declaration(rep, root, desk, os.path.join(bdir, n), schemas["batch"], common)
    for bid in [b for b in (sorted(os.listdir(rdir)) if os.path.isdir(rdir) else []) if os.path.isdir(os.path.join(rdir, b))]:
        decl = decls.get(bid)
        if decl is None:
            rep.fail("evals/%s/receipts/%s/" % (desk, bid), "RCP-UNDECLARED", "receipts with no valid declaration", "declare and commit every batch before it runs")
            continue
        planned = {r: s["id"] for s in decl["scenarios"] for r in s["runs"]}
        for run in [x for x in sorted(os.listdir(os.path.join(rdir, bid))) if os.path.isdir(os.path.join(rdir, bid, x))]:
            if run not in planned:
                rep.fail("evals/%s/receipts/%s/%s/" % (desk, bid, run), "RCP-UNPLANNED", "a run the declaration does not list", "remove it")
            else:
                run_receipt(rep, root, desk, bid, run, decl, planned[run], schemas["run"], common)
    for bid, decl in sorted((b, d) for b, d in decls.items() if d):
        env, _ = K.load_json(os.path.join(rdir, bid, "env.json"))
        for run in sorted(r for s in decl["scenarios"] for r in s["runs"] if not os.path.isfile(os.path.join(rdir, bid, r, "run.json"))):
            if isinstance(env, dict) and env.get("abandoned"):
                rep.info("evals/%s/receipts/%s/%s/" % (desk, bid, run), "RCP-ABANDONED", "batch abandoned: %s" % env["abandoned"])
            else:  # a run held for a private security report reads RCP-HELD, the rest RCP-OPEN
                K.open_or_held(rep, desk, bid, run, decl)
    seen(rep, desk, {b: d for b, d in decls.items() if d}, rdir, K.read(os.path.join(ev, "RUNS.md")) or "")


def seen(rep, desk, decls, rdir, runs_md):
    """Held-out status, re-derived: the first batch with a receipt for a held-out scenario reveals it; the rest read seen."""
    first = {}
    for bid, s in [(b, s) for b, d in sorted(decls.items()) for s in d["scenarios"] if s.get("kind") == "heldout"]:
        if any(os.path.isfile(os.path.join(rdir, bid, r, "run.json")) for r in s["runs"]):
            first.setdefault(s["id"], bid)
    for bid, sid in sorted((b, s["id"]) for b, d in decls.items() for s in d["scenarios"] if first.get(s["id"], b) != b):
        rep.info("evals/%s/batches/%s.json" % (desk, bid), "RCP-SEEN", "%s: key revealed in %s; seen, not counted" % (sid, first[sid]))
        if "seen, not counted" not in runs_md.partition("### %s\n" % bid)[2].partition("\n### ")[0]:
            rep.fail("evals/%s/RUNS.md" % desk, "RCP-SEEN", "batch %s does not label %s seen, not counted" % (bid, sid), "run python3 -I tools/score.py --render")


def history(rep, root, base, mode):
    if base != "none":
        if K.git(root, "cat-file", "-e", base + "^{commit}")[0] != 0:
            rep.fail(".", "RCP-BASE", "base %s is not a commit in this clone" % base, "fetch full history, or pass --base none if it was rewritten on purpose")
            return
        code, out = K.git(root, "diff", "--no-renames", "--name-status", base, "--", "evals")
        for line in out.splitlines():
            status, _, path = line.partition("\t")
            if status[:1] in "MDT" and re.match(r"evals/[^/]+/(receipts|batches)/", path):
                rep.fail(path, "RCP-APPEND", "changed or removed since %s; receipts and declarations are append-only" % base[:12],
                         "restore it; add a NOTE.md or a new batch instead")
    else:
        rep.info(".", "RCP-APPEND", "append-only check skipped (--base none)")
    if mode == "build" or K.git(root, "rev-parse", "--verify", "-q", "HEAD")[0] != 0:
        return
    for desk, bid in sorted(set(tuple(p.split("/")[1:4:2]) for p in K.walk(root, "evals") if re.match(r"evals/[^/]+/receipts/[^/]+/", p))):
        added = [K.git(root, "log", "--diff-filter=A", "--format=%H", "--", "evals/%s/%s" % (desk, x))[1].split() for x in
                 ("batches/%s.json" % bid, "receipts/%s" % bid)]
        if not added[0]:
            rep.fail("evals/%s/batches/%s.json" % (desk, bid), "RCP-DECL-LATE", "receipts exist and the declaration is not committed", "commit the declaration first")
        elif added[1] and (added[1][-1] == added[0][-1] or K.git(root, "merge-base", "--is-ancestor", added[0][-1], added[1][-1])[0] != 0):
            rep.fail("evals/%s/batches/%s.json" % (desk, bid), "RCP-DECL-LATE", "the declaration was not committed before its receipts",
                     "declare in one commit, run and record in later ones")


def body(a, rep):
    root, common = a.root, K.tools_common()
    schemas = {k: K.load_json(os.path.join(root, "docs", k + ".schema.json"))[0] for k in ("run", "batch")}
    try:
        user = None if a.mode == "ci" else getpass.getuser()
    except (OSError, KeyError):
        user = None
    files = []
    for desk in K.desks(root):
        desk_receipts(rep, root, desk, schemas, common)
        files += K.walk(root, "evals/%s/receipts" % desk) + K.walk(root, "evals/%s/batches" % desk)
    if not schemas["run"] and any(f.endswith("/run.json") for f in files):
        rep.fail("docs/run.schema.json", "RCP-SCHEMA", "receipts exist and the run.json schema is missing", "add docs/run.schema.json")
    residue(rep, root, files, user if user and len(user) >= 3 else None)
    history(rep, root, a.base, a.mode)
    score = os.path.join(root, "tools", "score.py")
    if not os.path.isfile(score):
        rep.fail("tools/score.py", "RCP-RUNS", "score.py is missing, so RUNS.md cannot be shown to regenerate", "add tools/score.py")
        return
    rc, out, err = K.run_py(score, ["--verify"], cwd=root)
    if rc != 0:
        rep.fail("RUNS.md", "RCP-RUNS", "RUNS.md or the README desks table differs from a fresh render: %s" % K.last_line(out + "\n" + err),
                 "run python3 -I tools/score.py --render and commit the result")


if __name__ == "__main__":
    sys.exit(K.main("receipts", __doc__.split("\n")[2], body))
