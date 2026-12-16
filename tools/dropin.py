"""Drop-in workspace stager for every desk and starter recipe.

Purpose: stage one desk scenario or starter recipe into <out>/ws outside this repository and emit
  <out>/TASK.md plus <out>/hooks-flat-cli.json beside ws/ so structured-hook, flat-CLI-hook, and
  hookless runtimes can execute the same deterministic controls without modifying ws/.
Reads: plugins/<desk>/, evals/<desk>/, or recipes/<id>/ via tools/stage.py and try.py.
Writes: <out>/ws/, <out>/TASK.md, <out>/hooks-flat-cli.json, and (for desks) <out>/baseline.json.
Network: none
Exit codes: 0 on --list or successful staging; 1 on stage refusal; 2 on usage error.
"""
import argparse
import importlib.util
import json
import os
import shlex
import sys

sys.dont_write_bytecode = True

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
DEFAULT_SCENARIOS = {
    "finding-desk": "update-day-080",
    "filing-desk": "file-report",
    "control-test-desk": "test-q3",
    "recon-desk": "close-q3",
}


def _load_mod(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _abs_cmd(cmd, base_dir):
    prefix = "python3 -I "
    if not isinstance(cmd, str) or not cmd.startswith(prefix):
        return cmd
    rest = cmd[len(prefix):].strip()
    parts = shlex.split(rest)
    return prefix + " ".join(shlex.quote(p) for p in [os.path.join(base_dir, parts[0])] + parts[1:])


def _extract_flat_hooks(hooks_file, base_dir):
    out = {}
    if not os.path.isfile(hooks_file):
        return {"hooks": out}
    with open(hooks_file, encoding="utf-8") as fh:
        raw = json.load(fh)
    for block in raw.values():
        if not isinstance(block, dict) or block.get("enabled") is False:
            continue
        for event in ("SessionStart", "PreToolUse", "Stop"):
            entries = block.get(event)
            if not isinstance(entries, list):
                continue
            cmds = []
            for entry in entries:
                items = entry.get("hooks", []) if isinstance(entry, dict) and "hooks" in entry else [entry]
                for item in items:
                    if isinstance(item, dict) and isinstance(item.get("command"), str):
                        cmds.append({
                            "type": "command",
                            "command": _abs_cmd(item["command"], base_dir),
                            "timeout": int(item.get("timeout", 10)),
                        })
            if cmds:
                item_wrap = {"matcher": ".*", "hooks": cmds} if event == "PreToolUse" else {"hooks": cmds}
                out.setdefault(event, []).append(item_wrap)
    return {"hooks": out}


def _write_companion_files(out_dir, ws, title, skill_rel, prompt_text, flat_hooks):
    hooks_out = os.path.join(out_dir, "hooks-flat-cli.json")
    with open(hooks_out, "w", encoding="utf-8") as fh:
        json.dump(flat_hooks, fh, indent=2)
        fh.write("\n")
    verify_py = os.path.join(REPO, "tools", "verify.py")
    clean_prompt = prompt_text[len("/plan "):] if prompt_text.startswith("/plan ") else prompt_text
    proc = ("`%s`" % os.path.join(ws, skill_rel)) if skill_rel else "none (gate-only control scenario; follow the prompt below)"
    step3 = ("follow `%s` in `%s`" % (skill_rel, ws)) if skill_rel else ("run the prompt below in `%s`" % ws)
    task_md = "\n".join([
        "# Drop-In Task Brief: %s" % title,
        "",
        "Synthetic data only. Never place confidential supervisory, client, or personal records in an unapproved service.",
        "",
        "- **Workspace root**: `%s`" % ws,
        "- **Procedure (`SKILL.md`)**: %s" % proc,
        "- **Flat CLI hook config**: `%s`" % hooks_out,
        "- **Standalone verifier**: `python3 -I %s %s`" % (shlex.quote(verify_py), shlex.quote(ws)),
        "- **Browser review packet**: `python3 -I %s pack %s -o %s`" % tuple(shlex.quote(p) for p in (os.path.join(REPO, "tools", "art.py"), ws, os.path.join(out_dir, "review.artifact.html"))),
        "",
        "## Capability Routing (Model-Independent)",
        "",
        "- **Fast read-only scanner tier**: use a low-latency model for index, table, or telemetry sweeps.",
        "- **Primary reasoning tier**: use a high-reasoning model for full-file synthesis and fresh-context refutation.",
        "",
        "## Three Ways to Run",
        "",
        "1. **Structured `toolCall` hook runtime (such as Google Antigravity)**: open `%s` directly; `.agents/` hooks are active." % ws,
        "2. **Flat `tool_input` CLI hook runtime**: load or merge `%s` into the runtime's local hook settings and run in `%s`." % (hooks_out, ws),
        "3. **Hookless runtime, API loop, or CI job**: %s, then run `python3 -I %s %s` until exit code `0`." % (step3, shlex.quote(verify_py), shlex.quote(ws)),
        "",
        "## Prompt",
        "",
        "```text",
        clean_prompt.strip(),
        "```",
        "",
    ])
    task_out = os.path.join(out_dir, "TASK.md")
    with open(task_out, "w", encoding="utf-8") as fh:
        fh.write(task_md)
    return task_out, hooks_out


def _list_targets(try_mod):
    print("Desks (%d):" % len(DEFAULT_SCENARIOS))
    for desk, default_sc in sorted(DEFAULT_SCENARIOS.items()):
        sc_dir = os.path.join(REPO, "evals", desk, "scenarios")
        scs = sorted(n[:-5] for n in os.listdir(sc_dir) if n.endswith(".json"))
        print("  %-22s default scenario: %-16s (all: %s)" % (desk, default_sc, ", ".join(scs)))
    print("\nStarter recipes (8):")
    for rid, info in sorted(try_mod.RECIPES.items()):
        print("  %-22s %s" % (rid, info["title"]))
    return 0


def _stage_recipe(try_mod, rid, out_dir):
    try:
        return try_mod.stage_recipe(rid, out_dir, check_bounds=True)
    except SystemExit as exc:
        raise RuntimeError(str(exc))


def main(argv=None):
    ap = argparse.ArgumentParser(description="Stage a runtime-independent workspace with companion hook and verify files.")
    ap.add_argument("target", nargs="?", help="desk name or recipe id (use --list to view all 12 targets)")
    ap.add_argument("--scenario", help="scenario id when staging a desk (defaults to the primary scenario)")
    ap.add_argument("--out", help="new output folder outside this repository")
    ap.add_argument("--force", action="store_true", help="write into an output folder that is not empty")
    ap.add_argument("--list", action="store_true", help="list all available desks and starter recipes")
    args = ap.parse_args(argv)
    stage_mod = _load_mod("kwh_stage_cli", os.path.join(HERE, "stage.py"))
    try_mod = _load_mod("kwh_try_cli", os.path.join(REPO, "try.py"))
    if args.list:
        return _list_targets(try_mod)
    if not args.target or not args.out:
        ap.error("provide <target> and --out <folder>, or pass --list")
    if args.target in try_mod.RECIPES and args.scenario:
        sys.stderr.write("dropin.py: --scenario applies only to desks, not starter recipe '%s'\n" % args.target)
        return 2
    out_dir = os.path.abspath(args.out)
    if not args.force and os.path.lexists(out_dir) and not (os.path.isdir(out_dir) and not os.listdir(out_dir)):
        sys.stderr.write("dropin.py: refused: %s is not an empty folder; pick a new one, or pass --force\n" % out_dir)
        return 1
    try:
        if args.target in DEFAULT_SCENARIOS:
            sc_id = args.scenario or DEFAULT_SCENARIOS[args.target]
            info = stage_mod.stage(args.target, sc_id, out_dir)
            ws = info["ws"]
            pbase = os.path.join(ws, ".agents", "plugins", args.target)
            hooks_data = _extract_flat_hooks(os.path.join(pbase, "hooks.json"), pbase)
            sdir = os.path.join(pbase, "skills")
            first_skill = sorted(os.listdir(sdir))[0] if os.path.isdir(sdir) and os.listdir(sdir) else ""
            skill_rel = os.path.join(".agents", "plugins", args.target, "skills", first_skill, "SKILL.md") if first_skill else ""
            pfile = os.path.join(REPO, "evals", args.target, info["scenario"].get("prompt", ""))
            if os.path.isfile(pfile):
                with open(pfile, encoding="utf-8") as fh:
                    ptext = fh.read()
            else:
                ptext = args.target
            title = "%s (%s)" % (args.target, sc_id)
        elif args.target in try_mod.RECIPES:
            ws = _stage_recipe(try_mod, args.target, out_dir)
            abase = os.path.join(ws, ".agents")
            hooks_data = _extract_flat_hooks(os.path.join(abase, "hooks.json"), abase)
            sdir = os.path.join(abase, "skills")
            first_skill = sorted(os.listdir(sdir))[0] if os.path.isdir(sdir) and os.listdir(sdir) else ""
            skill_rel = os.path.join(".agents", "skills", first_skill, "SKILL.md") if first_skill else ""
            title = try_mod.RECIPES[args.target]["title"]
            ptext = try_mod.RECIPES[args.target]["prompt"]
        else:
            sys.stderr.write("dropin.py: unknown target '%s' (pass --list)\n" % args.target)
            return 2
        task_out, hooks_out = _write_companion_files(out_dir, ws, title, skill_rel, ptext, hooks_data)
    except Exception as exc:
        sys.stderr.write("dropin.py: %s\n" % exc)
        return 1
    print("Staged %s\n  Workspace: %s\n  Brief:     %s\n  CLI hooks: %s" % (title, ws, task_out, hooks_out))
    return 0


if __name__ == "__main__":
    sys.exit(main())
