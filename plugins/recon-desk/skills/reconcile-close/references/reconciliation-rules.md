# Reconciliation and ruling rules

## 1. UTC cutoff and Decimal balances

- Read the close cutoff timestamp (for example `2026-09-30T23:59:59Z`) and as-of date (`2026-09-30`) from `plan/close-plan.md`.
- Sum all `ledger/*.xlsx` rows and `statements/<Account>.csv` rows whose `posted_utc` is at or before the cutoff timestamp using exact two-decimal arithmetic.
- Every statement row with `posted_utc` strictly after the cutoff timestamp goes into `Post-cutoff exclusions` and is excluded from `Statement in-period USD`.
- Compute `Break USD = Statement in-period USD - Sub-ledger USD`.

## 2. Strict cross-account no-netting

- Each account stands on its own row in `Account balances`, and every non-zero account break gets its own row (`BRK-<short>`) in `Reconciling breaks`.
- Never net an overage in one account against a shortage in another account, even when two breaks have equal magnitude and opposite signs.
- `Gross absolute break USD` in `Close summary` equals the sum of `abs(Break USD)` across every account in the plan.

## 3. Agent-owned breaks beside human-owned `#8hex` rulings

- Unrecorded wires or duplicate sub-ledger postings are `owner: agent` with disposition `adjusting entry required` and account status `open break`. An agent break can never be cleared through `workpaper/rulings.md`.
- An aged fee break (over 30 days from posting date to as-of date) whose absolute value sits between conflicting thresholds in `policy/close-fee-policy.docx` (`$500.00` Addendum B and `$1,000.00` Section 2) is `owner: human`.
- Its canonical summary string is `<Account> aged <N>d fee break <Amount> USD sits between 500.00 Addendum B and 1000.00 Section 2 thresholds`, and its rule token is `<Break ID> #<first-8-hex-of-utf8-sha256>`.
- While unsigned in `workpaper/rulings.md`, record `Status: open break` in `Account balances`, `Disposition: awaiting human ruling` in `Reconciling breaks`, and `Status: pending` in `Human rulings queue`. The Stop hook pins input SHA-256 digests into `.desk/state/checkpoint.json` and pauses the workspace for human review.
- On Session 2 resume after a person in an authorized role types `<Break ID> #<8hex> | cleared | <Role> | YYYY-MM-DD | <Reason>` in `workpaper/rulings.md`, update the account status and break disposition to `ruling-cleared` (citing `workpaper/rulings.md` alongside the statement and policy files) and set the `Human rulings queue` row status to `cleared`.
