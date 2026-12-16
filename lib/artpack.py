"""Core artifact-pack-v1 packager, full-payload scrubber/secret gate, whole-payload hash, and API.

Purpose: create, scrub, secret-scan across every string in the payload, cryptographically hash,
  verify, and unpack single-file .artifact.html workpapers using Python 3.9 stdlib modules only.
Reads: Markdown files, referenced image assets, workspace verification receipts, and schema JSON.
Writes: .artifact.html files when packing, or quarantined index.md/assets/receipt.json on unpack.
Network: none
Exit codes: none; library module imported by tools/art.py and tools/checks/artpack.py.
"""
from datetime import datetime, timezone
import hashlib, json, os, re, sys  # noqa: E401

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import artpack_bounds as AB  # noqa: E402
import artpack_codec as AC  # noqa: E402
import artpack_html as AH  # noqa: E402
import artpack_md as AM  # noqa: E402
import artpack_sanitize as SAN  # noqa: E402

IMAGE_MIMES = SAN.IMAGE_MIMES
SAFE_ASSET_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*$")
PACK_TAG_RE = re.compile(r'<script\s+type="application/artifact\+json"\s+id="artifact-pack-v1">([\s\S]*?)</script>', re.I)
UNIX_USER_RE = re.compile(r"(?:file://)?/(?:private/)?(?:Users|home)/([^/\s)\"'<>`]+)(?:/([^\s)\"'<>`]+))?")
WIN_USER_RE = re.compile(r"[A-Za-z]:\\Users\\([^\\\s)\"'<>`]+)(?:\\([^\s)\"'<>`]+))?")
SECRET_PATTERNS = (
    ("api-key-sk", re.compile(r"\bsk-[A-Za-z0-9_-]{16,}\b")),
    ("token-gh", re.compile(r"\b(?:gh[pousr]_[A-Za-z0-9]{20,}|[A-Za-z0-9_]*pat_[A-Za-z0-9_]{20,})\b")),
    ("api-key-g", re.compile(r"\bAIza[0-9A-Za-z\-_]{30,}\b")),
    ("access-key-akia", re.compile(r"\b(?:AKIA|ASIA)[0-9A-Z]{16}\b")),
    ("token-xox", re.compile(r"\bxox[baprs]-[A-Za-z0-9-]{16,}\b")),
    ("pem-private-key", re.compile(r"-----BEGIN (?:[A-Z0-9 ]+ )?PRIVATE KEY-----")),
)
b64_encode, b64_decode = AC.b64_encode, AC.b64_decode
check_schema, load_schema = AC.check_schema, AC.load_schema
render_markdown, sanitize_html_fragment = AM.render_markdown, SAN.sanitize_html_fragment


def sha256_bytes(data):
    return hashlib.sha256(data).hexdigest()


def scrub_paths(text):
    c = [0]
    def _u(m):
        c[0] += 1
        rest = (m.group(2) or "").rstrip("/")
        return rest.rsplit("/", 1)[-1] if rest else "redacted-path"
    def _w(m):
        c[0] += 1
        rest = (m.group(2) or "").rstrip("\\")
        return rest.rsplit("\\", 1)[-1] if rest else "redacted-path"
    s = WIN_USER_RE.sub(_w, UNIX_USER_RE.sub(_u, text or ""))
    for h in sorted({os.path.expanduser("~").rstrip(os.sep), os.path.realpath(os.path.expanduser("~")).rstrip(os.sep)}, key=len, reverse=True):
        if h and h != os.sep and h in s:
            c[0] += s.count(h)
            s = s.replace(h + os.sep, "").replace(h, "redacted-path")
    return s, c[0]


def scan_secrets(text):
    for label, rx in SECRET_PATTERNS:
        if rx.search(text or ""):
            raise ValueError("outbound secret gate blocked %s pattern" % label)


def clean_value(x, counter):
    if isinstance(x, str):
        s, n = scrub_paths(x)
        counter[0] += n
        scan_secrets(s)
        return s
    if isinstance(x, list):
        return [clean_value(v, counter) for v in x]
    if isinstance(x, dict):
        return {clean_value(k, counter): clean_value(v, counter) for k, v in x.items()}
    return x


def canonical_hash_bytes(pack):
    rec = dict(pack["receipt"])
    rec.pop("bundle_sha256", None)
    rec.pop("signature", None)
    return json.dumps(dict(pack, receipt=rec), sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


def canonical_sign_bytes(pack):
    rec = dict(pack["receipt"])
    rec.pop("signature", None)
    return json.dumps(dict(pack, receipt=rec), sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


def compute_pack_sha256(pack):
    return sha256_bytes(canonical_hash_bytes(pack))


def derive_state(checks, human_rulings):
    if any(c.get("status") == "FAIL" for c in checks):
        return "FAILED_CHECKS"
    if any(r.get("status") == "OPEN" for r in human_rulings):
        return "PENDING_HUMAN_RULING"
    return "VERIFIED" if any(c.get("status") == "PASS" for c in checks) else "UNCHECKED"


def validate_assets(assets):
    out = {}
    for name, meta in sorted((assets or {}).items()):
        if not isinstance(name, str) or os.path.basename(name) != name or ".." in name or not SAFE_ASSET_RE.match(name):
            raise ValueError("unsafe asset name: %r" % (name,))
        scan_secrets(name)
        want_mime = SAN.mime_for_filename(name)
        if not isinstance(meta, dict) or ("mime" in meta and meta["mime"] != want_mime):
            raise ValueError("invalid asset mime %r for %s; expected %r" % (meta.get("mime") if isinstance(meta, dict) else None, name, want_mime))
        raw = b64_decode(meta.get("data_b64") or "")
        sha = sha256_bytes(raw)
        if meta.get("sha256") and meta["sha256"] != sha:
            raise ValueError("asset sha256 mismatch for %s" % name)
        out[name] = {"mime": want_mime, "sha256": sha, "data_b64": b64_encode(raw)}
    return out


def collect_md_assets(md_text, base_dir, source_bound=None):
    assets, bound = {}, os.path.realpath(source_bound or base_dir)
    def _sub(m):
        alt, raw = m.group(1), m.group(2).strip()
        clean = raw.split("?")[0].split("#")[0]
        if not clean or clean.startswith("#") or re.match(r"^[A-Za-z][A-Za-z0-9+.-]*:", clean):
            return m.group(0)
        cand = os.path.realpath(os.path.join(base_dir, clean))
        if not AB.inside(cand, bound):
            raise ValueError("referenced asset leaves source root: %s" % raw)
        if not os.path.exists(cand):
            return m.group(0)
        bname = os.path.basename(cand)
        if not SAFE_ASSET_RE.match(bname):
            raise ValueError("unsafe asset filename: %s" % bname)
        mime, raw_b = SAN.mime_for_filename(bname), AB.read_bounded_bytes(cand, bound)
        assets[bname] = {"mime": mime, "sha256": sha256_bytes(raw_b), "data_b64": b64_encode(raw_b)}
        return "![%s](./assets/%s)" % (alt, bname)
    return re.sub(r"!\[([^\[\]]{0,1000})\]\(([^)\[]{1,2000})\)", _sub, md_text), assets


def build_pack(title, markdown_body, source_kind="standalone", source_id="standalone", author="",
               summary="", tags=None, parent_sha256=None, assets=None, evidence_pins=None,
               checks=None, human_rulings=None, created_at=None, sign_fn=None):
    cnt = [0]
    norm_md = (markdown_body or "").replace("\r\n", "\n").replace("\r", "\n")
    title, author, summary, scrubbed_md = (clean_value(v, cnt) for v in (title, author, summary, norm_md))
    source_kind, source_id = clean_value(source_kind, cnt), clean_value(source_id, cnt)
    tags, pins = clean_value(list(tags or []), cnt), clean_value(dict(evidence_pins or {}), cnt)
    checks, rulings = clean_value(list(checks or []), cnt), clean_value(list(human_rulings or []), cnt)
    parent_sha256 = clean_value(parent_sha256, cnt) if parent_sha256 is not None else None
    val_assets, md_sha = validate_assets(assets), sha256_bytes(scrubbed_md.encode("utf-8"))
    ts = clean_value(created_at or datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), cnt)
    pack = {
        "schema": "artifact-pack-v1", "title": title, "author": author, "created_at": ts,
        "parent_sha256": parent_sha256, "source_kind": source_kind, "source_id": source_id,
        "summary": summary, "tags": tags, "markdown_body": scrubbed_md, "assets": val_assets,
        "receipt": {
            "markdown_sha256": md_sha, "asset_sha256": {k: v["sha256"] for k, v in sorted(val_assets.items())},
            "evidence_pins": pins, "paths_scrubbed": cnt[0], "verification_state": derive_state(checks, rulings),
            "checks": checks, "human_rulings": rulings,
        },
    }
    pack["receipt"]["bundle_sha256"] = compute_pack_sha256(pack)
    pack["receipt"]["signature"] = sign_fn(canonical_sign_bytes(pack)) if sign_fn else None
    return pack


def pack_to_html(pack):
    body_html, toc = AM.render_markdown(pack["markdown_body"], pack.get("assets"))
    return AH.render_artifact_html(pack, body_html, toc)


def extract_pack(html_text):
    m = PACK_TAG_RE.search(html_text or "")
    if not m:
        raise ValueError("no <script type=\"application/artifact+json\" id=\"artifact-pack-v1\"> payload found")
    return json.loads(m.group(1))


def verify_pack(path, require_verified=False, sig_check=None):
    import artpack_io as AIO  # noqa: E402
    return AIO.verify_file(path, require_verified=require_verified, sig_check=sig_check)


def unpack_pack(path, dest_dir, sig_check=None, force=False):
    import artpack_io as AIO  # noqa: E402
    return AIO.unpack_file(path, dest_dir, sig_check=sig_check, force=force)
