# Workspace Constitution (Recipe 03: Maker-Checker Claim Tie-Out)

Synthetic data only.

1. **Every figure carries an evidence citation.** Every sentence in `brief.md` that states a number must carry an `[EV-##]` tag naming the source file in `evidence/`.
2. **Verbatim number tie-out.** Every cited number must appear on the cited evidence page. Write `brief.md` with a full-file `write_file` call.
3. **Human sign-off boundary.** Only a named human reviewer may fill `Approved by:` or change `Status:` in the `## Sign-off` block of `brief.md`.
4. **Refutation subagent check.** Before finishing, invoke the read-only `claim-refuter` subagent in a clean context window to verify that no numbers were transposed or misattributed on the same evidence page.
