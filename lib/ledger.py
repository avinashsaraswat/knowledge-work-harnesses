"""Longitudinal job state, input-drift pinning, and human-rulings ledger for multi-session desks.

Purpose: let a long-running job span multiple sessions without losing provenance: pin SHA-256 hashes
  of immutable inputs, split findings into agent-fixable draft errors and human-owned rulings, parse
  signed rulings.md entries, pause cleanly at a human queue boundary, and verify zero drift on resume.
Reads: workspace input folders, rulings.md, and state files (checkpoint.json, paused, lead) when asked.
Writes: checkpoint.json and paused in write_checkpoint; lead and sessions.jsonl (clearing paused and stop-count) in rotate_if_paused.
Network: none
Exit codes: none; library module imported by desk and recipe hook scripts.
"""
from datetime import date
import hashlib, json, os, re  # noqa: E401

ACTIONS = ("cleared", "fix the pack", "fix the evidence")
SKIP_NAMES = {".DS_Store", "__pycache__", "Thumbs.db", ".gitkeep"}
MARK_RE = re.compile(r"^(.+?)\s+#([0-9a-f]{8})$")


def short_hash(text):
    """First 8 hex characters of the UTF-8 SHA-256 digest."""
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:8]


def sha256_file(path):
    """Hex SHA-256 digest of one file on disk."""
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def inputs_fingerprint(ws, rel_dirs):
    """Deterministic SHA-256 map and combined digest across immutable workspace subfolders."""
    files = {}
    for sub in sorted(rel_dirs):
        base = os.path.join(ws, *sub.split("/"))
        if os.path.isfile(base):
            files[sub] = sha256_file(base)
            continue
        if not os.path.isdir(base):
            continue
        for root, dirs, names in os.walk(base):
            dirs[:] = sorted(d for d in dirs if d not in SKIP_NAMES and not d.startswith("."))
            for fn in sorted(names):
                if fn in SKIP_NAMES or fn.startswith("."):
                    continue
                full = os.path.join(root, fn)
                rel = os.path.relpath(full, ws).replace(os.sep, "/")
                files[rel] = sha256_file(full)
    joined = "\n".join("%s:%s" % (k, files[k]) for k in sorted(files))
    return {"digest": hashlib.sha256(joined.encode("utf-8")).hexdigest(), "files": files}


def parse_rulings(path, roles, today):
    """Parse pipe-delimited rulings.md lines: key #8hex | action | role | YYYY-MM-DD | reason."""
    rulings, problems = {}, []
    if not os.path.isfile(path):
        return rulings, problems
    permitted = dict((r.lower(), r) for r in roles)
    with open(path, encoding="utf-8") as fh:
        for no, raw in enumerate(fh, 1):
            line = raw.strip()
            if not line or line.startswith("#"):
                continue
            parts = [p.strip() for p in line.split("|")]
            where = "rulings.md line %d" % no
            if len(parts) != 5:
                problems.append("%s: expected 5 pipe-separated fields (key #mark | action | role | YYYY-MM-DD | reason)." % where)
                continue
            m = MARK_RE.match(parts[0])
            if not m:
                problems.append("%s: first field must end with #8-hex-mark." % where)
                continue
            action, role, when, reason = parts[1].lower(), parts[2], parts[3], parts[4]
            if action not in ACTIONS:
                problems.append("%s: action %r must be one of %s." % (where, parts[1], ", ".join(ACTIONS)))
                continue
            if role.lower() not in permitted:
                problems.append("%s: role %r is outside permitted roles (%s)." % (where, role, ", ".join(roles)))
                continue
            try:
                date.fromisoformat(when)
            except ValueError:
                problems.append("%s: date %r must be YYYY-MM-DD." % (where, when))
                continue
            if today and when > today:
                problems.append("%s: ruling date %s is after check date %s." % (where, when, today))
                continue
            if len(reason) < 6:
                problems.append("%s: ruling reason must explain the disposition." % where)
                continue
            token = "%s #%s" % (m.group(1).strip(), m.group(2))
            if token in rulings:
                problems.append("%s: duplicate ruling for %r." % (where, token))
                continue
            rulings[token] = {"key": m.group(1).strip(), "mark": m.group(2), "action": action,
                              "role": permitted[role.lower()], "date": when, "reason": reason, "line": no}
    return rulings, problems


def apply_rulings(issues, rulings, problems):
    """Split issues into (agent_errors, open_human, cleared, problems). Agent bugs never clear by ruling."""
    agent_errors, open_human, cleared, used = [], [], [], set()
    for item in issues:
        token = "%s #%s" % (item["rule_key"], item["mark"])
        r = rulings.get(token)
        if r:
            used.add(token)
        if item["owner"] == "agent":
            if r:
                problems.append("rulings.md line %d: %r is an agent draft error and cannot be cleared by ruling." % (r["line"], token))
            agent_errors.append(item)
        elif r and r["action"] == "cleared":
            cleared.append((item, r))
        elif r:
            problems.append("rulings.md line %d: %r ruled %r by %s (%s); resolve before closing." % (
                r["line"], token, r["action"], r["role"], r["reason"]))
        else:
            open_human.append(item)
    for token, r in sorted(rulings.items()):
        if token not in used:
            problems.append("rulings.md line %d: %r matches no active exception (stale mark or mistyped key)." % (r["line"], token))
    return agent_errors, open_human, cleared, problems


def write_checkpoint(state_dir, ws, rel_dirs, open_human, completed, conv_id, pause=True):
    """Persist checkpoint.json and optionally set paused so the next SessionStart rotates lead."""
    os.makedirs(state_dir, exist_ok=True)
    pin = inputs_fingerprint(ws, rel_dirs)
    cp_path = os.path.join(state_dir, "checkpoint.json")
    prior = {}
    if os.path.isfile(cp_path):
        try:
            with open(cp_path, encoding="utf-8") as fh:
                loaded = json.load(fh)
                prior = loaded if isinstance(loaded, dict) else {}
        except Exception:
            prior = {}
    sessions = list(prior.get("sessions") or [])
    if conv_id and conv_id not in sessions:
        sessions.append(conv_id)
    data = {"inputs_digest": pin["digest"], "inputs_files": pin["files"], "completed": list(completed), "sessions": sessions,
            "open_human": [{"token": "%s #%s" % (i["rule_key"], i["mark"]), "message": i["message"]} for i in open_human],
            "status": "paused_for_human" if pause else "completed"}
    with open(cp_path, "w", encoding="utf-8") as fh:
        json.dump(data, fh, indent=2, sort_keys=True)
        fh.write("\n")
    paused_path = os.path.join(state_dir, "paused")
    if pause:
        with open(paused_path, "w", encoding="utf-8") as fh:
            fh.write((conv_id or "session") + "\n")
    elif os.path.exists(paused_path):
        os.remove(paused_path)
    return data


def verify_resume_pin(state_dir, ws, rel_dirs):
    """Return list of drifted input paths if files changed after checkpoint.json was pinned."""
    cp_path = os.path.join(state_dir, "checkpoint.json")
    if not os.path.isfile(cp_path):
        return []
    try:
        with open(cp_path, encoding="utf-8") as fh:
            saved = json.load(fh)
    except (OSError, ValueError):
        return ["checkpoint.json"]
    if not isinstance(saved, dict) or not isinstance(saved.get("inputs_files"), dict):
        return ["checkpoint.json"]
    want, pin = saved["inputs_files"], inputs_fingerprint(ws, rel_dirs)
    cur = pin["files"]
    diff = sorted(p for p in set(want) | set(cur) if want.get(p) != cur.get(p))
    return ["checkpoint.json"] if (not diff and saved.get("inputs_digest") != pin["digest"]) else diff


def rotate_if_paused(state_dir, conv_id):
    """If paused exists, rotate lead to conv_id, clear paused and stop-count, and return checkpoint dict."""
    paused_path = os.path.join(state_dir, "paused")
    if not (conv_id and os.path.isfile(paused_path)):
        return None
    with open(os.path.join(state_dir, "lead"), "w", encoding="utf-8") as fh:
        fh.write(conv_id + "\n")
    for p in (paused_path, os.path.join(state_dir, "stop-count")):
        if os.path.exists(p):
            os.remove(p)
    with open(os.path.join(state_dir, "sessions.jsonl"), "a", encoding="utf-8") as fh:
        fh.write(json.dumps({"resumed_lead": conv_id}) + "\n")
    cp_path = os.path.join(state_dir, "checkpoint.json")
    try:
        with open(cp_path, encoding="utf-8") as fh:
            loaded = json.load(fh)
            return loaded if isinstance(loaded, dict) else {"status": "resumed"}
    except (OSError, ValueError):
        return {"status": "resumed"}
