"""Offline OpenSSH signature creation and principal-bound verification for artifact-pack-v1.

Purpose: sign canonical whole-payload bytes with ssh-keygen -Y sign (leaving signer_hint empty
  unless --signer-hint is passed) and verify armored signatures by resolving the signer identity
  solely from allowed_signers via ssh-keygen -Y find-principals, never from signer_hint.
Reads: the caller's SSH signing key or allowed_signers file when explicitly requested on the CLI.
Writes: temporary files inside a fixed system temp directory, removed immediately on return.
Network: none
Exit codes: none; helper module imported by tools/art.py.
"""
import os
import subprocess
import sys
import tempfile

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
if os.path.join(REPO, "lib") not in sys.path:
    sys.path.insert(0, os.path.join(REPO, "lib"))
import artpack as AP  # noqa: E402
import artpack_bounds as AB  # noqa: E402

NAMESPACE = "artifact-pack-v1"


def sign_payload(payload_bytes, key_path, signer_hint=""):
    kpath = os.path.abspath(key_path)
    if not os.path.isfile(kpath):
        raise ValueError("signing key not found: %s" % key_path)
    hint, _ = AP.scrub_paths(signer_hint if isinstance(signer_hint, str) else "")
    AP.scan_secrets(hint)
    with tempfile.TemporaryDirectory(dir=AB.safe_temp_base()) as tmp:
        msg_path = os.path.join(tmp, "payload.json")
        with open(msg_path, "wb") as fh:
            fh.write(payload_bytes)
        proc = subprocess.run(
            ["ssh-keygen", "-Y", "sign", "-q", "-f", kpath, "-n", NAMESPACE, msg_path],
            capture_output=True, text=True, timeout=30,
        )
        if proc.returncode != 0:
            raise RuntimeError("ssh-keygen sign failed: %s" % (proc.stderr or proc.stdout).strip())
        with open(msg_path + ".sig", encoding="utf-8") as fh:
            armored = fh.read()
    return {"scheme": "ssh-sig", "namespace": NAMESPACE, "signer_hint": hint, "armored_sig": armored}


def verify_signature(payload_bytes, sig_obj, allowed_signers_path):
    apath = os.path.abspath(allowed_signers_path)
    if not os.path.isfile(apath):
        return False, None, "allowed_signers file not found: %s" % allowed_signers_path
    if not isinstance(sig_obj, dict) or sig_obj.get("scheme") != "ssh-sig" or sig_obj.get("namespace") != NAMESPACE:
        return False, None, "bundle carries no valid artifact-pack-v1 ssh-sig block"
    with tempfile.TemporaryDirectory(dir=AB.safe_temp_base()) as tmp:
        sig_path = os.path.join(tmp, "payload.sig")
        with open(sig_path, "w", encoding="utf-8") as fh:
            fh.write(sig_obj.get("armored_sig") or "")
        fp = subprocess.run(
            ["ssh-keygen", "-Y", "find-principals", "-s", sig_path, "-f", apath],
            capture_output=True, text=True, timeout=30,
        )
        principals = [ln.strip() for ln in fp.stdout.splitlines() if ln.strip()] if fp.returncode == 0 else []
        if not principals:
            return False, None, "no matching principal in allowed_signers"
        ident = principals[0]
        vp = subprocess.run(
            ["ssh-keygen", "-Y", "verify", "-f", apath, "-I", ident, "-n", NAMESPACE, "-s", sig_path],
            input=payload_bytes, capture_output=True, timeout=30,
        )
        if vp.returncode != 0:
            err = vp.stderr.decode("utf-8", "replace").strip() or "ssh-keygen verify rejected signature"
            return False, None, err
    return True, ident, "signed and verified (%s)" % ident
