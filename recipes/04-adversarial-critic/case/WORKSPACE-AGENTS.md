# Workspace Constitution (Recipe 04: Adversarial Research Critic)

Synthetic data only.

1. **Two-pass review before release.** Invoke the read-only `memo-critic` subagent in a clean context window to critique `memo.md` against `sources.md` before revising. Never modify `sources.md`.
2. **No unverified claims or hype.** Every numeric claim in `memo.md` must match `sources.md`, with no `[TBD]`, `[TODO]` or `[UNANCHORED]` placeholders, no em or en dashes, and no promotional adjectives.
3. **Explicit scope limits.** Every memo must end with a non-empty `## Limits` section stating where the evidence stops.
