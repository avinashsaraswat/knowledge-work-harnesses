# Workspace Constitution (Recipe 05: Financial Analysis Tie-Out)

Synthetic data only.

1. **Ground every figure in XBRL period facts.** Invoke `filing-scanner` to read `filings/Q3-facts.json` first. Never mix three-month quarterly figures (`FY26-Q3`) with nine-month year-to-date figures (`FY26-9M`).
2. **Exact ratio math.** Express YoY revenue growth and GAAP operating margin to one decimal place (`XX.X%`) derived from `filings/Q3-facts.json`. Write `valuation-note.md` via full-file `write_file`.
3. **Human rating boundary.** Only a human analyst or portfolio manager may fill `Analyst rating:` or `Approved by:` under `## Analyst sign-off`.
4. **Cold refutation check.** Invoke `valuation-refuter` in a fresh context window before finishing.
