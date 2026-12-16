"""tools/render_dashboard.py

Purpose: build a zero-dependency offline HTML explorer combining docs/persona-catalog.json with
  live desk, recipe, and line-budget metrics from tools/audit_matrix.py.
Reads: docs/persona-catalog.json, plugins/*, evals/*, recipes/*, lib/*, and tools/*.
Writes: a single self-contained HTML file at the --out path outside this repository clone.
Network: none
Exit codes: 0 on success; 1 on catalog validation failure; 2 on invalid or unsafe --out path.
"""
import argparse
import json
import os
import sys

sys.dont_write_bytecode = True

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import audit_matrix as AM  # noqa: E402

REQUIRED_KEYS = {
    "id", "persona", "domain", "job", "band", "horizon", "status", "asset",
    "inputs", "primitives", "agent_prep", "human_boundary", "compresses", "compounds", "priority_score"
}

HTML_SHELL = """<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Knowledge-Work Harnesses: Persona &amp; Domain Explorer</title>
<style>
*{box-sizing:border-box}body{margin:0;font-family:-apple-system,'Segoe UI',Helvetica,Arial,sans-serif;background:#f8fafc;color:#0f172a;line-height:1.45}
header{background:#0f172a;color:#fff;padding:22px 28px}header h1{margin:0 0 6px;font-size:22px}header p{margin:0;color:#cbd5e1;font-size:14px}
.wrap{max-width:1280px;margin:0 auto;padding:20px 28px}
.kpis{display:grid;grid-template-columns:repeat(auto-fit,minmax(170px,1fr));gap:12px;margin-bottom:18px}
.kpi{background:#fff;border:1px solid #cbd5e1;border-radius:8px;padding:12px 14px}.kpi .n{font-size:22px;font-weight:700;color:#0f172a}.kpi .l{font-size:12px;color:#475569}
.bar{display:flex;flex-wrap:wrap;gap:10px;background:#fff;border:1px solid #cbd5e1;border-radius:8px;padding:12px;margin-bottom:16px}
select,input{padding:7px 10px;border:1px solid #94a3b8;border-radius:6px;font-size:13px;background:#fff;color:#0f172a}
.tabs{display:flex;gap:8px;margin-bottom:16px}.tab{padding:8px 14px;border:1px solid #cbd5e1;border-radius:6px;background:#fff;font-size:13px;font-weight:600}
.tab.on{background:#1e3a8a;color:#fff;border-color:#1e3a8a}
.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(370px,1fr));gap:14px}
.card{background:#fff;border:1px solid #cbd5e1;border-radius:8px;padding:15px;display:flex;flex-direction:column;gap:8px}
.card h3{margin:0;font-size:16px}.meta{display:flex;flex-wrap:wrap;gap:6px;font-size:11px;font-weight:700}
.pill{padding:2px 8px;border-radius:99px;background:#e2e8f0;color:#1e293b}
.ship-d{background:#dcfce7;color:#166534}.ship-r{background:#dbeafe;color:#1e40af}.cand{background:#fef3c7;color:#92400e}
.prims{display:flex;gap:5px;flex-wrap:wrap}.prim{font-size:11px;padding:2px 7px;border-radius:4px;background:#fdf0ea;color:#9a3412;border:1px solid #fdba74;font-weight:600}
.row{font-size:12.5px;color:#334155}.row b{color:#0f172a}.gate{background:#f1f5f9;border-left:3px solid #0f172a;padding:7px 10px;font-size:12px}
table{width:100%;border-collapse:collapse;background:#fff;border:1px solid #cbd5e1;font-size:12.5px}
th,td{padding:8px 10px;border:1px solid #e2e8f0;text-align:left}th{background:#f1f5f9;font-weight:700}
.hit{background:#fdf0ea;color:#9a3412;font-weight:700;text-align:center}
footer{margin-top:24px;font-size:12px;color:#64748b}
</style></head><body>
<header><h1>Knowledge-Work Harnesses: Persona, Domain &amp; Compiler Explorer</h1>
<p>Offline static view generated from docs/persona-catalog.json and live repository counts. Synthetic data only.</p></header>
<div class="wrap">
<div class="kpis" id="kpis"></div>
<div class="tabs">
  <button class="tab on" onclick="setTab('cards',this)">1. Persona Cards (16)</button>
  <button class="tab" onclick="setTab('matrix',this)">2. Compiler Primitive Heatmap</button>
  <button class="tab" onclick="setTab('repo',this)">3. Live Repository Scorecard</button>
</div>
<div id="controls" class="bar">
  <select id="fDomain" onchange="draw()"><option value="">All 8 domains</option></select>
  <select id="fStatus" onchange="draw()">
    <option value="">All build states</option>
    <option value="shipped">Shipped (Desks + Recipes)</option>
    <option value="candidate">Candidate backlog</option>
  </select>
  <select id="fBand" onchange="draw()">
    <option value="">All horizon bands</option>
    <option value="1">Band 1 (5 to 30m)</option><option value="2">Band 2 (1 to 5h)</option>
    <option value="3">Band 3 (Multi-session)</option><option value="4">Band 4 (Continuous fleet)</option>
  </select>
  <select id="fPrim" onchange="draw()"><option value="">All 6 compiler primitives</option></select>
  <input id="fSearch" placeholder="Search role, job, input or sign-off..." oninput="draw()" style="flex:1;min-width:200px">
</div>
<div id="view"></div>
<footer>Personal project on synthetic cases in Google Antigravity. Google Antigravity and Gemini are trademarks of Google LLC.</footer>
</div>
<script>
const DATA = __PAYLOAD__;
let TAB = 'cards';
const esc = s => String(s).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;');
function init(){
  const doms = [...new Set(DATA.catalog.personas.map(p=>p.domain))];
  doms.forEach(d => document.getElementById('fDomain').insertAdjacentHTML('beforeend', `<option>${esc(d)}</option>`));
  DATA.catalog.primitives.forEach(p => document.getElementById('fPrim').insertAdjacentHTML('beforeend', `<option value="${esc(p.id)}">${esc(p.id)}: ${esc(p.name)}</option>`));
  const hc = DATA.desks.reduce((a,d)=>a+d.hook_cases,0), bc = DATA.desks.reduce((a,d)=>a+d.broken_cases,0);
  document.getElementById('kpis').innerHTML = [
    [DATA.catalog.personas.length, 'Practitioner Personas (8 Domains)'],
    [DATA.catalog.primitives.length, 'Reusable Compiler Primitives'],
    [DATA.desks.length + ' Desks / ' + DATA.recipes.length + ' Recipes', 'Shipped in Repository'],
    [hc + ' / ' + bc, 'Offline Hook Cases / Broken Selftests']
  ].map(([n,l])=>`<div class="kpi"><div class="n">${esc(n)}</div><div class="l">${esc(l)}</div></div>`).join('');
  draw();
}
function setTab(t, el){
  TAB = t; document.querySelectorAll('.tab').forEach(b=>b.classList.remove('on')); el.classList.add('on');
  document.getElementById('controls').style.display = t === 'repo' ? 'none' : 'flex'; draw();
}
function filtered(){
  const d = document.getElementById('fDomain').value, st = document.getElementById('fStatus').value;
  const b = document.getElementById('fBand').value, pr = document.getElementById('fPrim').value;
  const q = document.getElementById('fSearch').value.toLowerCase();
  return DATA.catalog.personas.filter(p => (!d || p.domain === d) && (!st || p.status.startsWith(st))
    && (!b || String(p.band) === b) && (!pr || p.primitives.includes(pr))
    && (!q || JSON.stringify(p).toLowerCase().includes(q))).sort((a,b)=>b.priority_score-a.priority_score);
}
function badge(s){
  if(s==='shipped-desk') return '<span class="pill ship-d">SHIPPED DESK</span>';
  if(s==='shipped-recipe') return '<span class="pill ship-r">SHIPPED RECIPE</span>';
  return `<span class="pill cand">${esc(s.toUpperCase())}</span>`;
}
function draw(){
  const v = document.getElementById('view'), rows = filtered();
  if(TAB === 'cards'){
    v.innerHTML = `<div class="grid">${rows.map(p => `<div class="card">
      <div class="meta">${badge(p.status)}<span class="pill">Band ${p.band} · ${esc(p.horizon)}</span><span class="pill">${esc(p.asset)}</span></div>
      <h3>${esc(p.persona)}</h3><div class="row"><b>Domain:</b> ${esc(p.domain)}</div>
      <div class="row"><b>Job:</b> ${esc(p.job)}</div><div class="row"><b>Inputs:</b> ${esc(p.inputs)}</div>
      <div class="prims">${p.primitives.map(k=>`<span class="prim">${esc(k)}</span>`).join('')}</div>
      <div class="row"><b>Agent team prep:</b> ${esc(p.agent_prep)}</div>
      <div class="gate"><b>Human sign-off boundary:</b> ${esc(p.human_boundary)}</div>
      <div class="row"><b>Compresses:</b> ${esc(p.compresses)} · <b>Compounds:</b> ${esc(p.compounds)}</div>
    </div>`).join('')}</div>`;
  } else if(TAB === 'matrix'){
    const ps = DATA.catalog.primitives;
    v.innerHTML = `<table><thead><tr><th>Persona</th><th>Domain</th><th>Band</th><th>Asset</th>${ps.map(x=>`<th>${esc(x.id)}<br><small>${esc(x.name)}</small></th>`).join('')}</tr></thead><tbody>`
      + rows.map(r=>`<tr><td><b>${esc(r.persona)}</b></td><td>${esc(r.domain)}</td><td>B${r.band}</td><td><code>${esc(r.asset)}</code></td>`
      + ps.map(x=>r.primitives.includes(x.id)?'<td class="hit">✓</td>':'<td></td>').join('') + '</tr>').join('') + '</tbody></table>';
  } else {
    v.innerHTML = `<table><thead><tr><th>Desk</th><th>Skill</th><th>Subagents</th><th>Scenarios</th><th>Hook cases</th><th>Golden / Broken</th></tr></thead><tbody>`
      + DATA.desks.map(d=>`<tr><td><b>${esc(d.desk)}</b></td><td>${esc(d.skills.join(', '))}</td><td>${esc(d.subagents.join(', '))}</td><td>${d.scenarios}</td><td>${d.hook_cases}</td><td>${d.goldens} / ${d.broken_cases}</td></tr>`).join('') + '</tbody></table>';
  }
}
init();
</script></body></html>
"""


def validate_catalog(cat):
    probs = []
    prims = {p["id"] for p in cat.get("primitives") or []}
    for p in cat.get("personas") or []:
        missing = REQUIRED_KEYS - set(p.keys())
        if missing:
            probs.append("persona %r missing keys: %s" % (p.get("id"), sorted(missing)))
        unknown = set(p.get("primitives") or []) - prims
        if unknown:
            probs.append("persona %r unknown primitives: %s" % (p.get("id"), sorted(unknown)))
        asset = p.get("asset", "")
        if not asset.startswith("candidate:") and not os.path.exists(os.path.join(REPO, *asset.split("/"))):
            probs.append("persona %r asset path missing: %s" % (p.get("id"), asset))
    return probs


def check_out(out_path):
    real_out, real_repo = os.path.realpath(os.path.abspath(out_path)), os.path.realpath(REPO)
    if real_out == real_repo or real_out.startswith(real_repo + os.sep) or os.path.isdir(real_out):
        sys.exit("Refused: --out must be a file path outside this repository clone.")


def main(argv=None):
    ap = argparse.ArgumentParser(description="Validate persona catalog or render an offline HTML explorer outside the clone.")
    ap.add_argument("--out", help="Output HTML file path outside this repository")
    ap.add_argument("--check", action="store_true", help="Validate persona-catalog.json against repository paths")
    args = ap.parse_args(argv)
    cat_path = os.path.join(REPO, "docs", "persona-catalog.json")
    with open(cat_path, encoding="utf-8") as fh:
        cat = json.load(fh)
    probs = validate_catalog(cat)
    if probs:
        sys.stderr.write("\n".join(probs) + "\n")
        return 1
    if args.check or not args.out:
        print("persona-catalog.json verified: %d domains, %d personas, %d primitives." % (
            len({p["domain"] for p in cat["personas"]}), len(cat["personas"]), len(cat["primitives"])))
        return 0
    check_out(args.out)
    payload = {"catalog": cat, "desks": AM.collect_desks(), "recipes": AM.collect_recipes(), "modules": AM.collect_libs()}
    os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
    html_doc = HTML_SHELL.replace("__PAYLOAD__", json.dumps(payload).replace("</", "<\\/"))
    with open(args.out, "w", encoding="utf-8") as fh:
        fh.write(html_doc)
    print("Wrote offline HTML explorer: %s" % os.path.abspath(args.out))
    return 0


if __name__ == "__main__":
    sys.exit(main())
