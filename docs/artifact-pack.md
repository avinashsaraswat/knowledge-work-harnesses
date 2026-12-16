# Artifact Studio and the `artifact-pack-v1` verified workpaper format

<!-- disclaimer:start -->
Personal project by Avinash Saraswat, made on my own time and my own machine. It runs in Google Antigravity™, the publicly available agentic development platform. Antigravity is my employer's product: I work at Google Cloud on AI infrastructure. This repository is not a Google product and is not affiliated with, endorsed by or supported by Google. Views are my own.
<!-- disclaimer:end -->

Terminal checks (`tools/verify.py`, `tools/score.py`, and `lib/ledger.py`) prove on a developer machine or CI runner whether a desk or starter recipe passed its rules on pinned evidence. Reviewers in audit, risk, finance, and operations still need a safe way to read, challenge, sign, and archive that workpaper offline.

`lib/artpack.py` and `tools/art.py` close that delivery gap with a single-file, zero-server `.artifact.html` workpaper (`artifact-pack-v1`), cryptographic revision diffing (`diff`), and a static portal builder (`build-site`). Every script runs on Python 3.9 or later using the standard library only, with `Network: none`.

## 1. Dual nature of `.artifact.html` (`artifact-pack-v1`)

One `.artifact.html` file serves human readers and automated pipelines at the same time:

1. **Zero-install offline browser document.** Opening `workpaper.artifact.html` offline in Chrome, Safari, or Edge renders pipe tables, task lists, alert callouts, code blocks, SVG diagrams, base64 figures, a `sec-*` table of contents, and a Verification Drawer. Every `.artifact.html` carries `Content-Security-Policy: default-src 'none'` and zero external links: a web address in the source shows as plain text. Embedded JavaScript recomputes `SHA-256(markdown_body)` and the canonical whole-payload `bundle_sha256` through `SubtleCrypto`, switching the top badge to `MODIFIED SINCE CHECK` on any mismatch. The check in the browser covers the JSON only. It does not compare the visible page with the JSON, so it misses an edit made to the page alone. `art.py verify` catches that edit.
2. **Lossless whole-payload cryptographic bundle.** The same HTML file embeds `<script type="application/artifact+json" id="artifact-pack-v1">` under the contract in [artifact-pack-v1.schema.json](artifact-pack-v1.schema.json). That payload stores UTF-8 Markdown, base64 raster images, `parent_sha256` lineage, upstream evidence SHA-256 pins, check rows, human rulings, and an optional OpenSSH signature. Both `receipt.bundle_sha256` and `receipt.signature` cover the entire canonical payload, including `checks`, `human_rulings`, and `verification_state`.

## 2. Verification states, self-reported browser labels, and CLI signature verification

`receipt.verification_state` is derived mechanically from `receipt.checks` and `receipt.human_rulings`:

| `verification_state` | Deterministic condition | Browser badge on `.artifact.html` and portals | `art.py verify --allowed-signers` output |
|---|---|---|---|
| `VERIFIED` | Whole-payload `bundle_sha256` matches; `checks` has at least one `PASS` item and zero `FAIL` items; zero `human_rulings` have status `OPEN`. | `VERIFIED (self-reported)` | `VERIFIED (signed and verified: <principal>)` |
| `PENDING_HUMAN_RULING` | Whole-payload hash matches and zero `checks` failed, while one or more `human_rulings` are `OPEN` or a sign-off section is blank. | `PENDING HUMAN RULING (self-reported)` | `PENDING_HUMAN_RULING (signed and verified: <principal>)` |
| `FAILED_CHECKS` | Whole-payload hash matches, and one or more deterministic checks reported `FAIL`. | `FAILED CHECKS (self-reported)` | `FAILED_CHECKS (signed and verified: <principal>)` |
| `UNCHECKED` | Whole-payload hash matches, `checks` is empty or contains only `SKIP` rows, and no open human sign-off section is present. | `UNCHECKED (self-reported)` | `UNCHECKED (signed and verified: <principal>)` |

Without `--allowed-signers`, `art.py verify` names no signer. It prints `UNSIGNED: internally consistent only` in place of `VERIFIED`, and after the state name for the other three, as in `FAILED_CHECKS; UNSIGNED: internally consistent only`. A pack that carries a signature also gets `attached signature not checked`. The page title names the state too, followed by `unsigned` or `signature not checked here`.

Four strict integrity rules govern every bundle:

1. Browser pages always read `self-reported` because a web browser cannot verify an OpenSSH `ssh-sig` block. Only `python3 -I tools/art.py verify --allowed-signers <file>` reports `signed and verified` from `allowed_signers` via `ssh-keygen -Y find-principals`.
2. Passing `--require-verified` to `art.py verify` fails unless `--allowed-signers` is supplied, `ssh-keygen` verifies a matching principal, and `verification_state` is `VERIFIED`.
3. Running `art.py verify` regenerates the complete HTML document from the embedded JSON payload and checks byte-for-byte parity with the file on disk. Editing a single character of visible text or styling outside the JSON payload fails verification.
4. Blank human sign-off sections and all-SKIP check lists never pass as `VERIFIED`. Across every desk and starter recipe, any blank or placeholder sign-off heading, field, or table row records an `OPEN` human ruling (`PENDING_HUMAN_RULING`). That covers examiner status in `finding-desk`, tester conclusion and deficiency tables in `control-test-desk`, and sign-off blocks in `filing-desk` and recipes `01` through `08`. A check list containing only `SKIP` entries evaluates to `UNCHECKED`.

## 3. Commands and sharing workflows

Stage a workspace in Google Antigravity, a terminal hook runtime, or a batch loop under a fixed system temporary folder, then package, verify, diff, unpack, or publish a static portal:

```sh
# 1. Stage a workspace under a system temporary folder
TMP_RUN="$(mktemp -d)"
python3 -I tools/dropin.py 07-multisession-itops --out "$TMP_RUN/itops"

# 2. Package Round 1 (pauses at PENDING_HUMAN_RULING (self-reported))
python3 -I tools/art.py pack "$TMP_RUN/itops/ws" -o "$TMP_RUN/readout-r1.artifact.html"

# 3. Pack Round 2 with an OpenSSH signature, after the typed rulings and ## Sign-off are complete
python3 -I tools/art.py pack "$TMP_RUN/itops/ws" \
  --parent "$TMP_RUN/readout-r1.artifact.html" \
  --sign ~/.ssh/id_ed25519 \
  -o "$TMP_RUN/readout-r2.artifact.html"

# 4. Cryptographic revision diff across Round 1 and Round 2 (--json for CI pipelines)
python3 -I tools/art.py diff "$TMP_RUN/readout-r1.artifact.html" \
  "$TMP_RUN/readout-r2.artifact.html"

# 5. CI pull-request gate (verifies signature, principal, state, and byte-for-byte HTML parity)
python3 -I tools/art.py verify "$TMP_RUN/readout-r2.artifact.html" \
  --allowed-signers ~/.config/kwh/allowed_signers --require-verified

# 6. Quarantined unpack (index.md and receipt.json record trust: external and signature_verified: false;
#    add --allowed-signers <file> to check the signature and record true)
python3 -I tools/art.py unpack "$TMP_RUN/readout-r2.artifact.html" --out "$TMP_RUN/imported"

# 7. Static zero-backend team portal
python3 -I tools/art.py build-site "$TMP_RUN" --out "$TMP_RUN/portal" --title "Q3 Assurance Pack"
```

## 4. Deterministic revision comparison (`art.py diff`)

Multi-round assurance reviews need proof of what changed between an unsigned draft and a signed final bundle. Running `python3 -I tools/art.py diff <older.artifact.html> <newer.artifact.html> [--json]` verifies both bundles first through `verify_file`, then emits a deterministic comparison from `tools/_art_diff.py`:

- Missing files or bad flags exit `2`, and any tampered visible HTML, schema error, or hash mismatch in either bundle stops the command immediately with exit code `1`. Valid bundles exit `0` and print a plain-text summary or sorted JSON (`--json`).
- Parent lineage (`lineage_linked`) confirms `newer.parent_sha256 == older.receipt.bundle_sha256` alongside `older_bundle_sha256`, `newer_bundle_sha256`, `newer_parent_sha256`, and `state_change` (`from` and `to`).
- Upstream pin tracking (`evidence_pins`) lists `added`, `removed`, and `changed` file paths plus `unchanged_count`. Check and ruling dicts (`checks`, `human_rulings`) report status `transitions` (`FAIL` to `PASS`, `OPEN` to `SIGNED`) plus `added` and `removed` IDs. `SIGNED` is the state name for a typed ruling line or a completed sign-off; it does not mean an OpenSSH signature. Asset digests (`assets`) diff `receipt.asset_sha256`, and `markdown_diff` gives the `difflib.unified_diff` lines across `markdown_body`.

## 5. Source containment, script isolation, outbound scrubbing, and HTML sanitization

- When `pack` or `build-site` verifies a workspace, `tools/verify.py` runs only this repository's own scripts under `plugins/` and `recipes/`. Staged scripts inside `.agents/scripts` or `.agents/plugins/*/scripts` never run.
- Both `pack` and `build-site` accept sources only inside this repository or fixed OS temporary folders, ignoring `TMPDIR` when it points inside the home folder. Directory walks fail closed on unreadable folders and re-verify `realpath` at read time. They also refuse `/`, `$HOME`, any ancestor of `$HOME`, and escaping symlinks. Output flags (`-o` and `--out`) refuse to overwrite existing targets without `--force` and refuse paths inside any git working tree.
- Outbound packing runs `clean_value` in `lib/artpack.py` to scrub user paths and scan for secrets across every string and dictionary key in the pack. That scan covers `checks[].detail`, `human_rulings` prompts and tokens, `evidence_pins` keys, metadata, and Markdown bodies.
- Before rendering HTML, `lib/artpack_md.py` restores placeholders and passes the fragment through `lib/artpack_sanitize.py`. The sanitizer drops `class` and `id` attributes from body content, drops stray end tags, drops raw-text elements (`title`, `textarea`, `noscript`, `script`, `style`), and prefixes heading IDs with `sec-`. Links to `https://`, `http://` and network-share addresses show as plain text with the address beside the label; `mailto:` and in-page links stay links. Asset MIME types come strictly from a fixed raster extension list (`.png`, `.jpg`, `.jpeg`, `.gif`, `.webp`), and anything else fails at `pack` and `verify`.
- `unpack` refuses to write through a symlink at any of its targets, with or without `--force`. `verify`, `diff` and `pack` strip control characters from every pack string before printing it, so a pack cannot send commands to your terminal.

Google Antigravity, Gemini, Google Docs, Google Sheets, Google Slides, and Google Drive are trademarks of Google LLC.
