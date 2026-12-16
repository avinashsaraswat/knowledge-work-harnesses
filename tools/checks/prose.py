"""tools/checks/prose.py

Purpose: hold the repo's prose to its own word list: no comparisons, no hype, the product named
  plainly ("Google Antigravity" first, then "Antigravity"; no possessive or verb forms), and the
  disclaimer and trademark footer in the root, template and every desk README, every docs/**/*.md,
  SECURITY.md and each recipe SKILL.md that names the product, with the confidential-information
  warning in the READMEs and skills. Also refuses, in every text file, references to the author's
  private build process (his first name, a planning document's section numbers), held here as data,
  and any word on a list of other vendors', models', coding tools' and IDEs' names, held here as hashes.
Reads: every README.md, docs/**/*.md, every SKILL.md, the top-level *.md files and pieces/**/*.md outside
  recorded/; for the private references and the names, every text file. Fixtures and other evals data are skipped. Text between the
  disclaimer markers is exempt from the word list.
Writes: nothing.
Network: none
Exit codes: 0 no FAIL; 1 at least one FAIL; 2 the check crashed.
"""
import hashlib
import os
import re
import sys

sys.dont_write_bytecode = True  # leave no bytecode cache in the checkout
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _checklib as K  # noqa: E402

DATA = re.compile(r"^(evals/[^/]+/(fixture[^/]*|selftest|hook-cases|receipts)|recipes/[^/]+/case)/")
START, END = "<!-- disclaimer:start -->", "<!-- disclaimer:end -->"
FAIL_WORDS = [r"\bunlike\b", r"\bcompared\s+(to|with)\b", r"\bversus\b", r"\bvs\.?(?=\s|$)", r"\bbetter\s+than\b",
              r"\bfaster\s+than\b", r"\bcheaper\s+than\b", r"\bout-?perform", r"\bthe\s+only\s+(agent|tool|platform|way)\b",
              r"\b\d+(\.\d+)?x\b", r"\bgame[- ]chang", r"\bsupercharg", r"\bseamless", r"\beffortless", r"\brevolutioni",
              r"\bbuilt\s+(in|with)\s+(Google\s+)?Antigravity\b", r"\bAntigravity['’]s\b", r"\bGemini['’]s\b",
              r"\bin\s+five\s+minutes\b"]
REVIEW_WORDS = [r"\bofficial(ly)?\b", r"\bendors(e|ed|es|ing|ement)\b", r"\bindependent(ly)?\s+(validat|verif)",
                r"\bsecond\s+line\b", r"\bcompliant\b", r"\bAntigravit(y|i)(ing|ed)\b",
                r"\bagent[- ]skills\s+(evaluation\s+|evals?\s+)?(format|standard|spec\w*)\b", r"\bopen\s+(\S+\s+){0,3}(standard|format|specification)\b"]
PRIVATE = re.compile(r"\bAvi\b|(?i:\bcharter('s)? (\d|order|command)|from the charter\b|\bS9\b|private exemption)")
PRIVATE_SKIP = re.compile(r"^(evals/[^/]+/key/|tools/checks/prose\.py$)")
# Other vendors', models', coding tools' and IDEs' names, tickers included, as the first 16 hex digits of the SHA-256
# of the lowercased word, so this file names none of them. A name that is also a common word is left to a person's reading.
NAMES = set("""
    053ea4804ef1bb33 0ac0192d441f96da 10a74cf5b6f16e8a 10b1b43afb71e363 2dc010636b9dce91 3ea125d0bff386e6 53b69ef92c836777
    57090017a8df3027 57de4cf40144bdf7 5d0c0ab127fdea24 5e81ea488e55dec1 60965168ce762e94 67f2d22514622d1b
    6c2949a5b9698d22 6e885b857804f868 6f7ac1823da81d2e 72e8088a05b38ae3 79f43c3b9c23fbdf 7d1507284a5757ca
    7d3194f79e645c42 920510199770f4d6 9fbf261b62c1d7c0 add92b9cde2bdbf3 b923405ba2c6a80a c600edf6ce0739a9
    c70eca6b0f88f44d c857d09db23e6822 cbc62794911ff31b d7c2ce169e110838 f3f2184b56f946c6 fc5a1047f5919892""".split())
SEEN = {}
DISCLAIMER = ["Personal project by Avinash Saraswat", "Google Antigravity", "my employer's product",
              "not a Google product", "Views are my own"]
FOOTER = "Google Antigravity, Gemini, Google Docs, Google Sheets, Google Slides, and Google Drive are trademarks of Google LLC."
DESK_FOOTER = "Google Antigravity and Gemini are trademarks of Google LLC."  # a desk README names no other product
WARNING = ["Synthetic data only", "confidential supervisory information"]


def in_scope(f):
    if DATA.match(f):
        return False
    return os.path.basename(f) in ("README.md", "SKILL.md") or (f.startswith("docs/") and f.endswith(".md")) or \
        ("/" not in f and f.endswith(".md")) or (f.startswith("pieces/") and f.endswith(".md") and "/recorded/" not in f)


def outside_disclaimer(text):
    """(line number, line) for lines outside the marked disclaimer block."""
    inside = False
    for n, line in enumerate(text.splitlines(), 1):
        if START in line:
            inside = True
        if not inside:
            yield n, line
        if END in line:
            inside = False


def words(rep, f, text):
    fails = [re.compile(p, re.I) for p in FAIL_WORDS]
    reviews = [re.compile(p, re.I) for p in REVIEW_WORDS]
    for n, line in outside_disclaimer(text):
        for rx in fails:
            m = rx.search(line)
            if m:
                rep.fail("%s:%d" % (f, n), "PRS-WORD", "%r is on the repo's word list" % m.group(0),
                         "say what the desk does and what the receipts show, without comparison or hype")
        for rx in reviews:
            m = rx.search(line)
            if m:
                rep.review("%s:%d" % (f, n), "PRS-REVIEW", "%r needs a person's reading" % m.group(0),
                           "keep it only if it claims nothing the repo cannot show")
    first = re.search(r"\bAntigravity\b", text)
    if first and text[max(0, first.start() - 7):first.start()] != "Google ":
        line = text.count("\n", 0, first.start()) + 1
        rep.review("%s:%d" % (f, line), "PRS-FIRST-MENTION", "the first mention is not \"Google Antigravity\"",
                   "write Google Antigravity at the first mention, then Antigravity")


def presence(rep, root, f):
    """The disclaimer block and the trademark footer in f; the exact warning in the root README."""
    text = (K.read(os.path.join(root, f)) or "").replace("’", "'")
    if START not in text or END not in text:
        rep.fail(f, "PRS-DISCLAIMER", "no disclaimer block between %s and %s" % (START, END), "restore the disclaimer lines listed in DISCLAIMER in tools/checks/prose.py")
    else:
        block = text.split(START, 1)[1].split(END, 1)[0]
        for phrase in DISCLAIMER:
            if phrase not in block:
                rep.fail(f, "PRS-DISCLAIMER", "the disclaimer lacks %r" % phrase, "restore the disclaimer's exact lines")
        if re.search(r"\bbuilt\b", block, re.I):
            rep.fail(f, "PRS-DISCLAIMER", "the disclaimer says built", "the disclaimer says made, never built")
    footer = DESK_FOOTER if f.startswith(("plugins/", "template/")) else FOOTER
    if footer not in text:
        rep.fail(f, "PRS-FOOTER", "no trademark footer", "end the file with: %s" % footer)
    for phrase in WARNING if f == "README.md" else []:
        if phrase not in text:
            rep.fail(f, "PRS-WARNING", "the confidential-information warning lacks %r" % phrase, "restore the warning under the disclaimer")


def private_refs(rep, root, f, text):
    for n, line in enumerate(text.splitlines(), 1):
        m = PRIVATE.search(line)
        if m:
            rep.fail("%s:%d" % (f, n), "PRS-PRIVATE", "%r points at the author's private build process" % m.group(0),
                     "say \"the author\" and cite a public page in this repository instead")


def names(rep, f, text):
    for n, line in enumerate(text.splitlines(), 1):
        for w in re.findall(r"[a-z0-9]+", line.lower()):
            if w not in SEEN:
                SEEN[w] = hashlib.sha256(w.encode()).hexdigest()[:16] in NAMES
            if SEEN[w]:
                rep.fail("%s:%d" % (f, n), "PRS-NAME", "%r is on the list of names this repository never uses" % w,
                         "name no other vendor, model, coding tool or IDE, and no ticker for one")


def body(a, rep):
    root = a.root
    readmes = ["README.md", "template/plugin/README.md"] + [f for f in K.walk(root, "plugins") if f.count("/") == 2 and f.endswith("/README.md")]
    marked = ["SECURITY.md"] + [f for f in K.walk(root, "docs") if f.endswith(".md")]
    marked += [f for f in K.walk(root, "recipes") if f.endswith("/SKILL.md") and re.search(r"Antigravity|Gemini", K.read(os.path.join(root, f)) or "")]
    for f in readmes + marked:
        presence(rep, root, f)
    for f in K.walk(root):
        text = K.read(os.path.join(root, f)) if not (DATA.match(f) or PRIVATE_SKIP.match(f)) else None
        if text is not None:
            private_refs(rep, root, f, text)
            names(rep, f, text)
        if not in_scope(f):
            continue
        text = text or K.read(os.path.join(root, f)) or ""
        words(rep, f, text)
        low = text.lower()
        warned = "synthetic" in low and "confidential" in low
        if os.path.basename(f) == "SKILL.md" and f.startswith(("plugins/", "template/", "recipes/")) and not warned:
            rep.fail(f, "PRS-WARNING", "the skill does not warn that it runs on synthetic or approved data only",
                     "add the synthetic-only and confidential-information rule")
        elif f in readmes and f != "README.md" and not warned:
            rep.fail(f, "PRS-WARNING", "the desk README does not carry the synthetic-only and confidential-information warning",
                     "add the warning")


if __name__ == "__main__":
    sys.exit(K.main("prose", __doc__.split("\n")[2], body))
