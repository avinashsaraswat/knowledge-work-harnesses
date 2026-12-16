"""tools/checks/showcase.py

Purpose: run tools/showcase.py --json (including --out portal generation under a fixed system temp
  folder) to verify that all five execution modalities pass end to end offline.
Reads: tools/showcase.py and the desks, recipes, and libraries it exercises.
Writes: only a temporary gallery folder outside any git working tree, removed before exit.
Network: none
Exit codes: 0 no FAIL; 1 at least one FAIL; 2 check crashed.
"""
import json
import os
import shutil
import sys
import tempfile

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _checklib as K  # noqa: E402


def body(a, rep):
    root = a.root
    sys.path.insert(0, os.path.join(root, "lib"))
    import artpack_bounds as AB  # noqa: E402
    tmp = tempfile.mkdtemp(prefix="kwh-chk-show-", dir=AB.safe_temp_base())
    gallery = os.path.join(tmp, "gallery")
    try:
        rc, out, err = K.run_py(os.path.join(root, "tools", "showcase.py"), ["--out", gallery, "--json"], cwd=root, timeout=120)
        if rc != 0:
            rep.fail("tools/showcase.py", "SHW-EXIT", "showcase.py exited %d: %s" % (rc, K.last_line(err or out)),
                     "run python3 -I tools/showcase.py and fix any failing modality")
            return
        data = json.loads(out)
        for item in data.get("modalities") or []:
            if not item.get("pass"):
                rep.fail("tools/showcase.py", "SHW-MODALITY-%d" % item.get("modality", 0),
                         "%s failed: %s" % (item.get("name"), item.get("detail")), "fix the failing modality check")
        if not os.path.isfile(os.path.join(gallery, "index.html")):
            rep.fail("tools/showcase.py", "SHW-PORTAL", "showcase --out did not emit index.html", "check _art_site.build_site")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(K.main("showcase", __doc__.split("\n")[2], body))
