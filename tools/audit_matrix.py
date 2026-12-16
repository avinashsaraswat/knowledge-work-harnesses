"""tools/audit_matrix.py

Purpose: print a deterministic structural and verification scorecard across every desk, starter
  recipe, and shared library module in this repository to support end-to-end review.
Reads: plugins/*, evals/*, recipes/*, lib/*, and tools/* inside this repository.
Writes: nothing; prints Markdown or JSON summary tables to standard output.
Network: none
Exit codes: 0 on success; 2 on usage error.
"""
import argparse
import glob
import json
import os
import sys

sys.dont_write_bytecode = True

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def line_count(path):
    with open(path, encoding="utf-8", errors="replace") as fh:
        return sum(1 for _ in fh)


def collect_desks():
    rows = []
    pdir = os.path.join(REPO, "plugins")
    for name in sorted(os.listdir(pdir)):
        dp = os.path.join(pdir, name)
        ev = os.path.join(REPO, "evals", name)
        if not os.path.isdir(dp):
            continue
        pol_path = os.path.join(dp, "scripts", "policy.json")
        pol = json.load(open(pol_path, encoding="utf-8")) if os.path.isfile(pol_path) else {}
        dj_path = os.path.join(ev, "desk.json")
        dj = json.load(open(dj_path, encoding="utf-8")) if os.path.isfile(dj_path) else {}
        scripts = sorted(glob.glob(os.path.join(dp, "scripts", "*.py")))
        hcases = glob.glob(os.path.join(ev, "hook-cases", "*.json"))
        scens = glob.glob(os.path.join(ev, "scenarios", "*.json"))
        goldens = glob.glob(os.path.join(ev, "selftest", "*", "golden"))
        brokens = glob.glob(os.path.join(ev, "selftest", "*", "broken", "*"))
        frozen = os.path.isfile(os.path.join(ev, "FROZEN.json"))
        vals = glob.glob(os.path.join(ev, "validate", "*.json"))
        rows.append({
            "desk": name,
            "skills": sorted((dj.get("skills") or {}).keys()),
            "subagents": pol.get("subagents") or [],
            "scripts": len(scripts),
            "max_lines": max([line_count(s) for s in scripts] or [0]),
            "scenarios": len(scens),
            "hook_cases": len(hcases),
            "goldens": len(goldens),
            "broken_cases": len(brokens),
            "frozen": frozen,
            "validated": bool(vals),
        })
    return rows


def collect_recipes():
    rows = []
    rdir = os.path.join(REPO, "recipes")
    for name in sorted(os.listdir(rdir)):
        rp = os.path.join(rdir, name)
        if not os.path.isdir(rp):
            continue
        ab = os.path.join(rp, "agents-bundle")
        hooks = json.load(open(os.path.join(ab, "hooks.json"), encoding="utf-8"))
        skills = sorted(os.listdir(os.path.join(ab, "skills"))) if os.path.isdir(os.path.join(ab, "skills")) else []
        agents = sorted(os.path.splitext(a)[0] for a in os.listdir(os.path.join(ab, "agents")) if a.endswith(".md"))
        scripts = sorted(os.path.basename(s) for s in glob.glob(os.path.join(ab, "scripts", "*.py")))
        case_files = sum(len(fs) for _, _, fs in os.walk(os.path.join(rp, "case")))
        rows.append({
            "recipe": name,
            "skill": skills[0] if skills else "",
            "agents": agents,
            "hooks": len(hooks),
            "scripts": scripts,
            "case_files": case_files,
        })
    return rows


def collect_libs():
    out = []
    for sub in ("lib", "tools"):
        for path in sorted(glob.glob(os.path.join(REPO, sub, "*.py"))):
            out.append({"file": os.path.relpath(path, REPO).replace(os.sep, "/"), "lines": line_count(path)})
    return out


def render_md(desks, recipes, libs):
    out = ["# Repository Audit Matrix\n", "## Desks (`plugins/` + `evals/`)\n"]
    out.append("| Desk | Skill | Read-only subagents | Scripts (max lines) | Scenarios | Hook cases | Selftests (golden / broken) | Freeze / Validate |")
    out.append("|---|---|---|---|---|---|---|---|")
    for d in desks:
        fv = "%s / %s" % ("yes" if d["frozen"] else "pending", "yes" if d["validated"] else "pending")
        out.append("| `%s` | `%s` | `%s` | %d (%d) | %d | %d | %d / %d | %s |" % (
            d["desk"], ", ".join(d["skills"]), ", ".join(d["subagents"]), d["scripts"],
            d["max_lines"], d["scenarios"], d["hook_cases"], d["goldens"], d["broken_cases"], fv))
    out.append("\n## Starter recipes (`recipes/`)\n")
    out.append("| Recipe | Skill | Read-only subagents | Hooks | Bundled scripts | Case files |")
    out.append("|---|---|---|---|---|---|")
    for r in recipes:
        out.append("| `%s` | `%s` | `%s` | %d | `%s` | %d |" % (
            r["recipe"], r["skill"], ", ".join(r["agents"]), r["hooks"], ", ".join(r["scripts"]), r["case_files"]))
    out.append("\n## Shared engine & tool line budgets (200-line ceiling)\n")
    out.append("| Module | Lines | Headroom |")
    out.append("|---|---|---|")
    for m in libs:
        out.append("| `%s` | %d | %d |" % (m["file"], m["lines"], 200 - m["lines"]))
    return "\n".join(out)


def main(argv=None):
    ap = argparse.ArgumentParser(description="Print deterministic audit matrix across desks, recipes, and shared modules.")
    ap.add_argument("--json", action="store_true", help="Print JSON output")
    args = ap.parse_args(argv)
    desks, recipes, libs = collect_desks(), collect_recipes(), collect_libs()
    if args.json:
        print(json.dumps({"desks": desks, "recipes": recipes, "modules": libs}, indent=2))
    else:
        print(render_md(desks, recipes, libs))
    return 0


if __name__ == "__main__":
    sys.exit(main())
