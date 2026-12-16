"""Offline single-file HTML template and Verification Drawer for artifact-pack-v1.

Purpose: render a deterministic, zero-CDN, air-gapped .artifact.html workpaper with sticky TOC,
  Verification & Sign-off Drawer, and SubtleCrypto whole-payload SHA-256 tamper detection. Because
  a browser cannot verify OpenSSH ssh-sig signatures, every state on the page is labeled self-reported.
Reads: validated artifact-pack-v1 dictionaries and rendered HTML fragments in memory.
Writes: nothing; returns the complete deterministic UTF-8 HTML document string.
Network: none
Exit codes: none; library module.
"""
import html
import json
import sys

sys.dont_write_bytecode = True

STATE_META = {
    "VERIFIED": ("VERIFIED (self-reported)", "st-self"),
    "PENDING_HUMAN_RULING": ("PENDING HUMAN RULING (self-reported)", "st-pending"),
    "FAILED_CHECKS": ("FAILED CHECKS (self-reported)", "st-failed"),
    "UNCHECKED": ("UNCHECKED (self-reported)", "st-unchecked"),
}
TITLE_STATE = {"VERIFIED": "checks passed, self-reported", "PENDING_HUMAN_RULING": "pending human ruling",
               "FAILED_CHECKS": "failed checks", "UNCHECKED": "unchecked"}
SELF_NOTE = "Self-reported in browser (a browser cannot check ssh-sig); run tools/art.py verify --allowed-signers."

CSS = """
:root{--bg:#f8fafc;--panel:#fff;--ink:#0f172a;--sub:#475569;--line:#cbd5e1;--code:#f1f5f9;--accent:#1e3a8a}
[data-theme="dark"]{--bg:#0b1120;--panel:#111827;--ink:#f1f5f9;--sub:#94a3b8;--line:#334155;--code:#1e293b;--accent:#60a5fa}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);font-family:-apple-system,'Segoe UI',Helvetica,Arial,sans-serif;line-height:1.6}
body[data-serif="1"] article{font-family:Georgia,'Times New Roman',serif}
.topbar{position:sticky;top:0;z-index:20;background:var(--panel);border-bottom:1px solid var(--line);padding:10px 22px;display:flex;flex-wrap:wrap;align-items:center;justify-content:space-between;gap:10px}
.badge{display:inline-flex;align-items:center;gap:6px;padding:4px 11px;border-radius:99px;font-size:12px;font-weight:700;letter-spacing:.03em}
.st-self{background:#dbeafe;color:#1e40af;border:1px solid #93c5fd}
.st-pending{background:#fef3c7;color:#92400e;border:1px solid #fcd34d}
.st-failed,.st-tampered{background:#fee2e2;color:#991b1b;border:1px solid #fca5a5}
.st-unchecked{background:#e2e8f0;color:#334155;border:1px solid #cbd5e1}
.btns{display:flex;gap:6px;flex-wrap:wrap}button{background:var(--panel);color:var(--ink);border:1px solid var(--line);border-radius:6px;padding:5px 10px;font-size:12px;font-weight:600}
button:hover{border-color:var(--accent)}
.drawer{background:var(--panel);border-bottom:1px solid var(--line);padding:16px 22px;display:none}
.drawer.open{display:block}.dgrid{display:grid;grid-template-columns:repeat(auto-fit,minmax(290px,1fr));gap:14px;margin-bottom:14px}
.dcard{border:1px solid var(--line);border-radius:8px;padding:12px;font-size:12.5px;background:var(--bg)}
.dcard h4{margin:0 0 8px;font-size:13px}.mono{font-family:ui-monospace,SFMono-Regular,Menlo,Consolas,monospace;font-size:11.5px;word-break:break-all}
.shell{max-width:1180px;margin:0 auto;padding:24px 22px;display:grid;grid-template-columns:230px minmax(0,1fr);gap:28px}
body[data-wide="1"] .shell{max-width:1480px}
@media(max-width:860px){.shell{grid-template-columns:1fr}.toc{display:none}}
.toc{position:sticky;top:64px;align-self:start;max-height:calc(100vh - 84px);overflow:auto;font-size:12.5px;border-right:1px solid var(--line);padding-right:14px}
.toc b{display:block;margin-bottom:8px;color:var(--sub);text-transform:uppercase;font-size:11px;letter-spacing:.05em}
.toc a{display:block;color:var(--sub);text-decoration:none;padding:3px 0}.toc a:hover{color:var(--accent)}
.toc .lv-3{padding-left:12px}.toc .lv-4{padding-left:22px}
article{background:var(--panel);border:1px solid var(--line);border-radius:10px;padding:30px 36px;min-width:0}
h1,h2,h3,h4{line-height:1.28;margin-top:1.4em;margin-bottom:.5em}article h1:first-child{margin-top:0}
a{color:var(--accent)}code{background:var(--code);padding:2px 5px;border-radius:4px;font-family:ui-monospace,SFMono-Regular,Menlo,monospace;font-size:.9em}
article [data-code]{border:1px solid var(--line);border-radius:8px;overflow:hidden;margin:14px 0;background:var(--code)}
article [data-codebar]{display:flex;justify-content:space-between;align-items:center;padding:5px 12px;border-bottom:1px solid var(--line);font-size:11.5px;color:var(--sub)}
pre{margin:0;padding:13px;overflow-x:auto}pre code{background:none;padding:0}
.table-wrap,article [data-table]{overflow-x:auto;margin:14px 0}table{width:100%;border-collapse:collapse;font-size:13.5px}
th,td{border:1px solid var(--line);padding:7px 10px}th{background:var(--code);font-weight:700}
blockquote,article aside[data-callout]{margin:14px 0;padding:10px 14px;border-left:4px solid var(--line);background:var(--code);border-radius:0 6px 6px 0}
article aside[data-callout]>strong{display:block;font-size:11.5px;letter-spacing:.04em;margin-bottom:4px}
article aside[data-callout="note"]{border-left-color:#2563eb}article aside[data-callout="tip"]{border-left-color:#16a34a}
article aside[data-callout="important"]{border-left-color:#7c3aed}article aside[data-callout="warning"]{border-left-color:#d97706}
article aside[data-callout="caution"]{border-left-color:#dc2626}
article img{max-width:100%;height:auto;border:1px solid var(--line);border-radius:6px}
article figure[data-diagram]{margin:16px 0;overflow-x:auto;text-align:center}article pre[data-math]{padding:10px 14px;background:var(--code);border-radius:6px}
article li[data-task]{list-style:none;margin-left:-18px}
#lightbox{position:fixed;inset:0;background:rgba(15,23,42,.88);display:none;align-items:center;justify-content:center;z-index:50;padding:24px}
#lightbox.on{display:flex}#lightbox img{max-width:95vw;max-height:92vh;border-radius:8px;background:#fff}
@media print{.topbar,.toc{display:none}.drawer{display:block!important}.shell{display:block}article{border:none;padding:0}}
""".strip()

JS = """
(function(){
  const rawEl = document.getElementById('artifact-pack-v1');
  const badgeEl = document.getElementById('ver-badge');
  const noteEl = document.getElementById('ver-note');
  const markTamper = (msg) => {
    badgeEl.className = 'badge st-tampered';
    badgeEl.textContent = 'MODIFIED SINCE CHECK';
    noteEl.textContent = msg;
    document.getElementById('drawer').classList.add('open');
  };
  function canon(x){
    if(x === null || typeof x !== 'object') return JSON.stringify(x);
    if(Array.isArray(x)) return '[' + x.map(canon).join(',') + ']';
    return '{' + Object.keys(x).sort().map(k => JSON.stringify(k) + ':' + canon(x[k])).join(',') + '}';
  }
  let pack = null;
  try { pack = JSON.parse(rawEl.textContent); } catch(e) { markTamper('Embedded artifact-pack-v1 JSON failed to parse.'); }
  async function sha256Hex(str){
    const buf = await crypto.subtle.digest('SHA-256', new TextEncoder().encode(str));
    return Array.from(new Uint8Array(buf)).map(b => b.toString(16).padStart(2,'0')).join('');
  }
  if(pack && pack.receipt && window.crypto && crypto.subtle){
    const recCopy = Object.assign({}, pack.receipt);
    delete recCopy.bundle_sha256;
    delete recCopy.signature;
    const view = Object.assign({}, pack, {receipt: recCopy});
    Promise.all([sha256Hex(pack.markdown_body || ''), sha256Hex(canon(view))]).then(([mh, bh]) => {
      if(mh !== pack.receipt.markdown_sha256 || bh !== pack.receipt.bundle_sha256){
        markTamper('Recomputed payload SHA-256 mismatches embedded receipt.');
      }
    }).catch(() => {});
  }
  document.getElementById('btn-drawer').addEventListener('click', () => document.getElementById('drawer').classList.toggle('open'));
  document.getElementById('btn-theme').addEventListener('click', () => {
    document.documentElement.dataset.theme = document.documentElement.dataset.theme === 'dark' ? '' : 'dark';
  });
  document.getElementById('btn-wide').addEventListener('click', () => {
    document.body.dataset.wide = document.body.dataset.wide === '1' ? '0' : '1';
  });
  document.getElementById('btn-serif').addEventListener('click', () => {
    document.body.dataset.serif = document.body.dataset.serif === '1' ? '0' : '1';
  });
  document.addEventListener('click', (ev) => {
    const cb = ev.target.closest('[data-copy]');
    if(cb){
      const code = cb.closest('[data-code]').querySelector('code').textContent;
      if(navigator.clipboard) navigator.clipboard.writeText(code);
      cb.textContent = 'Copied'; setTimeout(() => cb.textContent = 'Copy', 1200);
    }
    const im = ev.target.closest('img[data-zoom]');
    if(im){
      const lb = document.getElementById('lightbox');
      lb.querySelector('img').src = im.src; lb.classList.add('on');
    }
  });
  document.getElementById('lightbox').addEventListener('click', (ev) => ev.currentTarget.classList.remove('on'));
})();
""".strip()


def render_drawer(pack):
    rec = pack["receipt"]
    checks, pins, rulings, sig = rec.get("checks") or [], rec.get("evidence_pins") or {}, rec.get("human_rulings") or [], rec.get("signature")
    chk_rows = "".join(
        "<tr><td><code>%s</code></td><td>%s</td><td><b>%s</b></td><td>%s</td><td>%s</td></tr>" % (
            html.escape(c["id"]), html.escape(c["name"]), html.escape(c["status"]), html.escape(c["runner"]), html.escape(c["detail"])
        ) for c in checks
    ) or '<tr><td colspan="5">No automated checks recorded.</td></tr>'
    pin_rows = "".join(
        '<tr><td><code>%s</code></td><td class="mono">%s</td></tr>' % (html.escape(k), html.escape(v)) for k, v in sorted(pins.items())
    ) or '<tr><td colspan="2">No external evidence files pinned.</td></tr>'
    rul_rows = "".join(
        "<tr><td><code>%s</code></td><td><b>%s</b></td><td>%s</td><td><code>%s</code></td></tr>" % (
            html.escape(r["id"]), html.escape(r["status"]), html.escape(r["prompt"]), html.escape(r.get("signature_token") or "unsigned")
        ) for r in rulings
    ) or '<tr><td colspan="4">No human rulings queued.</td></tr>'
    if sig:
        sig_line = "Attached, unverified in browser (%s; run tools/art.py verify --allowed-signers)" % html.escape(sig["scheme"])
    else:
        sig_line = "Unsigned (self-reported)"
    return (
        '<section id="drawer" class="drawer"><div class="dgrid">'
        '<div class="dcard"><h4>Cryptographic Lineage</h4>'
        '<div><b>Source:</b> %s / <code>%s</code> · <b>Created:</b> %s</div>'
        '<div><b>Bundle SHA-256:</b> <span class="mono">%s</span></div>'
        '<div><b>Markdown SHA-256:</b> <span class="mono">%s</span></div>'
        '<div><b>Parent SHA-256:</b> <span class="mono">%s</span></div>'
        '<div><b>Paths scrubbed:</b> %d · <b>Signature:</b> %s</div></div>'
        '<div class="dcard"><h4>Pinned Upstream Evidence (%d)</h4>'
        '<div class="table-wrap"><table><thead><tr><th>Path</th><th>SHA-256</th></tr></thead><tbody>%s</tbody></table></div></div></div>'
        '<div class="dcard" style="margin-bottom:12px"><h4>Deterministic Checks (%d)</h4>'
        '<div class="table-wrap"><table><thead><tr><th>ID</th><th>Check</th><th>Status</th><th>Runner</th><th>Detail</th></tr></thead><tbody>%s</tbody></table></div></div>'
        '<div class="dcard"><h4>Human Rulings &amp; Sign-off Queue (%d)</h4>'
        '<div class="table-wrap"><table><thead><tr><th>ID</th><th>Status</th><th>Prompt</th><th>Token</th></tr></thead><tbody>%s</tbody></table></div></div></section>'
    ) % (
        html.escape(pack["source_kind"]), html.escape(pack["source_id"]), html.escape(pack["created_at"]),
        html.escape(rec["bundle_sha256"]), html.escape(rec["markdown_sha256"]), html.escape(pack.get("parent_sha256") or "root (none)"),
        int(rec["paths_scrubbed"]), sig_line, len(pins), pin_rows, len(checks), chk_rows, len(rulings), rul_rows,
    )


def render_artifact_html(pack, body_html, toc):
    lbl, cls = STATE_META.get(pack["receipt"]["verification_state"], STATE_META["UNCHECKED"])
    title_state = "%s, %s" % (TITLE_STATE.get(pack["receipt"]["verification_state"], "unchecked"),
                              "signature not checked here" if pack["receipt"].get("signature") else "unsigned")
    toc_links = "".join(
        '<a class="lv-%d" href="#%s">%s</a>' % (lv, html.escape(sl, quote=True), html.escape(tx)) for lv, tx, sl in toc if lv <= 4
    ) or '<span style="color:var(--sub)">No headings</span>'
    safe_json = json.dumps(pack, sort_keys=True, ensure_ascii=False).replace("</", "<\\/").replace("<!--", "\\u003c!--")
    return (
        '<!doctype html>\n<html lang="en"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width,initial-scale=1">'
        '<meta http-equiv="Content-Security-Policy" content="default-src \'none\'; img-src data:; style-src \'unsafe-inline\'; script-src \'unsafe-inline\'">'
        '<title>%s · Workpaper, %s</title><style>%s</style></head><body data-wide="0" data-serif="0">'
        '<div class="topbar"><div><span id="ver-badge" class="badge %s">%s</span> '
        '<span id="ver-note" style="font-size:12.5px;color:var(--sub);margin-left:8px">%s</span></div>'
        '<div class="btns"><button type="button" id="btn-drawer">Verification &amp; Pins</button>'
        '<button type="button" id="btn-theme">Dark / Light</button><button type="button" id="btn-wide">Wide</button>'
        '<button type="button" id="btn-serif">Serif</button></div></div>'
        '%s<div class="shell"><nav class="toc"><b>Contents</b>%s</nav><article id="art-body">%s</article></div>'
        '<div id="lightbox"><img alt="Zoomed figure" src="" /></div>'
        '<script type="application/artifact+json" id="artifact-pack-v1">%s</script><script>%s</script></body></html>\n'
    ) % (html.escape(pack["title"]), title_state, CSS, cls, html.escape(lbl), html.escape(SELF_NOTE), render_drawer(pack), toc_links, body_html, safe_json, JS)
