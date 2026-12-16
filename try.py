"""Stage and self-test the eight Google Antigravity knowledge-work starter recipes.

Purpose: run offline deterministic checks across all eight starter recipes, or stage one recipe
  into a fresh git-initialized workspace outside this repository clone.
Reads: recipes/<id>/case/ and recipes/<id>/agents-bundle/ inside this repository.
Writes: only to a temporary directory during self-test, or to <out>/ws outside this repository.
Network: none
Exit codes: 0 on success; 1 on check failure; 2 on invalid or unsafe --out path.
"""
import argparse
import hashlib
import json
import os
import shlex
import shutil
import subprocess
import sys
import tempfile

sys.dont_write_bytecode = True

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "tools"))
import _try_cases as TC  # noqa: E402

RECIPES_DIR = os.path.join(HERE, "recipes")
ISOLATED_GIT = {"GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1"}

RECIPES = {
    "01-verified-filing": {
        "title": "Verified Filing Desk (Inbox report -> deduplicated note + index + append-only log)",
        "models": "Fast scanner tier (index-scanner) + Primary reasoning tier (lead merge + claim-refuter)",
        "prompt": "Use the file-report skill to file Inbox/november-replay-report.md into the Architecture section. Run index-scanner first, keep unresolved links as plain text, update 00 - Architecture Index.md, run claim-refuter, and append one entry to _Log.md.",
    },
    "02-readonly-standup": {
        "title": "Read-Only Morning Standup (Cross-project board & log -> 3-item brief, read-only by construction)",
        "models": "Fast scanner tier (board-sweeper) + Primary reasoning tier (lead priority ranking)",
        "prompt": "Use the standup skill to sweep Action-Board.md, Projects/Payment-Ops.md, and _Log.md as of 2026-11-18 and print what is due within 48 hours, Waiting on you (at most 3 items), and the single next move.",
    },
    "03-claim-tieout": {
        "title": "Maker-Checker Claim Tie-Out (Executive brief with source cites + deterministic number check)",
        "models": "Primary reasoning tier (lead drafter with [EV-##] cites + cold claim-refuter)",
        "prompt": "Use the claim-tieout skill to update brief.md from evidence/EV-01.md and evidence/EV-02.md in a single full-file write. Put a citation after every number, leave ## Sign-off untouched, and run claim-refuter before finishing.",
    },
    "04-adversarial-critic": {
        "title": "Adversarial Research Critic (Two-pass evaluator loop + mechanical prose & limits gate)",
        "models": "Primary reasoning tier (memo-critic in fresh context + lead reviser)",
        "prompt": "Use the evalloop skill to critique memo.md against sources.md with memo-critic, replace unverified numbers, remove dashes and promotional words, and add a non-empty ## Limits section.",
    },
    "05-financial-tieout": {
        "title": "Financial Analysis Tie-Out (Quarterly XBRL flash note + Decimal ratio & period gate)",
        "models": "Fast scanner tier (filing-scanner) + Primary reasoning tier (lead drafter + valuation-refuter)",
        "prompt": "Use the financial-tieout skill to revise valuation-note.md from filings/Q3-facts.json in a single full-file write. Run filing-scanner first, fix any YTD/quarterly mix or ratio math error, leave ## Analyst sign-off untouched, and run valuation-refuter.",
    },
    "06-incident-postmortem": {
        "title": "Evidence-First Incident Postmortem (UTC telemetry chronology + ADR compliance gate)",
        "models": "Fast scanner tier (log-correlator) + Primary reasoning tier (lead drafter + postmortem-skeptic)",
        "prompt": "Use the incident-postmortem skill to revise postmortem.md from telemetry/events.jsonl and adr/*.md in a single full-file write. Order ## Timeline chronologically by UTC, cite [ADR-###] on every corrective action, leave ## Review sign-off untouched, and run postmortem-skeptic.",
    },
    "07-multisession-itops": {
        "title": "Multi-Session IT Operations Readout (Incident-grain SLA + checkpoint pin + human rulings ledger)",
        "models": "Fast scanner tier (telemetry-scanner) + Primary reasoning tier (lead drafter + grain-challenger)",
        "prompt": "Use the itops-readout skill to revise pack/readout.md at deduplicated incident_id grain using resolved_hours from data/incidents.csv and model/definitions.json. Queue EV-01 and EV-02 discrepancies under ## Open human rulings, keep pack/rulings.md and ## Sign-off untouched, and run grain-challenger.",
    },
    "08-fleet-assurance": {
        "title": "Scheduled Fleet Silent-Exit Assurance (Trace & vouch landed outputs + UI timestamp audit)",
        "models": "Fast scanner tier (log-tracer) + Primary reasoning tier (lead drafter + ipe-voucher)",
        "prompt": "Use the fleet-assurance skill to revise assurance-memo.md by tracing telemetry/scheduler-runs.jsonl to telemetry/landed-outputs.json and telemetry/scheduler-ui.json. Report verified landed runs, all silent zero-exit run IDs, and any false last_run UI stamp, keeping ## Assurance sign-off untouched.",
    },
}


def sha256_file(path):
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def check_out_dir(out_dir):
    real_out, real_repo = os.path.realpath(os.path.abspath(out_dir)), os.path.realpath(HERE)
    if real_out in (os.sep, os.path.realpath(os.path.expanduser("~"))) or real_out == real_repo or real_out.startswith(real_repo + os.sep):
        sys.exit("Refused: --out (%s) must be a new folder outside this repository and not $HOME or /." % out_dir)
    if os.path.exists(os.path.join(os.path.abspath(out_dir), "ws")):
        sys.exit("Refused: %s/ws already exists; choose a fresh --out folder." % out_dir)


def stage_recipe(recipe_id, out_dir, check_bounds=True):
    if recipe_id not in RECIPES:
        sys.exit("Unknown recipe '%s'." % recipe_id)
    if check_bounds:
        check_out_dir(out_dir)
    src, ws = os.path.join(RECIPES_DIR, recipe_id), os.path.join(os.path.abspath(out_dir), "ws")
    os.makedirs(ws, exist_ok=True)
    case_dir = os.path.join(src, "case")
    for item in sorted(os.listdir(case_dir)):
        s = os.path.join(case_dir, item)
        d = os.path.join(ws, "AGENTS.md" if item == "WORKSPACE-AGENTS.md" else item)
        shutil.copytree(s, d) if os.path.isdir(s) else shutil.copy2(s, d)
    shutil.copytree(os.path.join(src, "agents-bundle"), os.path.join(ws, ".agents"))
    hooks_path = os.path.join(ws, ".agents", "hooks.json")
    if os.path.isfile(hooks_path):
        with open(hooks_path, encoding="utf-8") as f:
            spec = json.load(f)
        for v in spec.values():
            if isinstance(v, dict):
                v["enabled"] = True
                for entries in v.values():
                    if isinstance(entries, list):
                        for e in entries:
                            hs = e.get("hooks", []) if isinstance(e, dict) and "hooks" in e else ([e] if isinstance(e, dict) else [])
                            for h in hs:
                                if isinstance(h.get("command"), str) and h["command"].startswith("python3 -I scripts/"):
                                    h["command"] = "python3 -I " + shlex.quote(os.path.join(ws, ".agents", h["command"][len("python3 -I "):]))
        with open(hooks_path, "w", encoding="utf-8") as f:
            json.dump(spec, f, indent=2)
    manifest = {}
    for root, dirs, files in os.walk(ws):
        dirs[:] = [d for d in dirs if not d.startswith(".")]
        for fn in files:
            full = os.path.join(root, fn)
            manifest[os.path.relpath(full, ws).replace(os.sep, "/")] = sha256_file(full)
    with open(os.path.join(ws, ".agents", "baseline_manifest.json"), "w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=2)
    with open(os.path.join(ws, ".agents", "recipe-optin.json"), "w", encoding="utf-8") as f:
        json.dump({"recipe": recipe_id}, f, indent=2)
    log_file = os.path.join(ws, "_Log.md")
    if os.path.isfile(log_file):
        shutil.copy2(log_file, os.path.join(ws, ".agents", "baseline_log.txt"))
    env = dict(os.environ, **ISOLATED_GIT)
    subprocess.run(["git", "init", "-q"], cwd=ws, env=env, check=True)
    subprocess.run(["git", "-c", "user.name=kwh-stage", "-c", "user.email=stage@invalid.example", "add", "."], cwd=ws, env=env, check=True)
    subprocess.run(["git", "-c", "user.name=kwh-stage", "-c", "user.email=stage@invalid.example", "commit", "-q", "-m", "staged baseline"], cwd=ws, env=env, check=True)
    return ws


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--stage", choices=sorted(RECIPES.keys()), help="Recipe to stage")
    ap.add_argument("--out", help="Output folder outside this repository")
    args = ap.parse_args()
    if args.stage:
        out = args.out or os.path.join(tempfile.gettempdir(), "kwh-try-" + args.stage)
        ws = stage_recipe(args.stage, out, check_bounds=True)
        info = RECIPES[args.stage]
        print("Staged %s: %s" % (args.stage, info["title"]))
        print("  Workspace path: %s" % ws)
        print("  Model routing:  %s" % info["models"])
        print("  Try prompt:\n    %s" % info["prompt"])
    else:
        TC.run_all(stage_fn=stage_recipe)


if __name__ == "__main__":
    main()
