SYNTHETIC: invented close plan for Example Bank Q3-2026 financial reconciliation.

# Close Plan: Q3-2026 Cash and Custody Reconciliation

Entity: Example Bank (fictional)
Prepared for: Lucan Ferrisby, Financial Controller, and Ilse Brannagh, Chief Financial Officer.

## 1. Parameters

| Parameter | Value |
|---|---|
| Close ID | Q3-2026 |
| Cutoff UTC | 2026-09-30T23:59:59Z |
| As-of date | 2026-09-30 |
| Check date | 2026-10-05 |
| Ruling roles | Financial Controller, Chief Financial Officer |

## 2. Accounts

| Account | Name | Statement path | Currency |
|---|---|---|---|
| ACCT-OP-101 | Operating Cash Clearing | statements/ACCT-OP-101.csv | USD |
| ACCT-CUST-202 | Custody Settlement Cash | statements/ACCT-CUST-202.csv | USD |
| ACCT-FEES-303 | Custody Fee Reserve | statements/ACCT-FEES-303.csv | USD |

## 3. Close rules

- Apply the Cutoff UTC strictly. Any statement transaction after `2026-09-30T23:59:59Z` is excluded from in-period statement balances and listed under `Post-cutoff exclusions`.
- Never net breaks across separate accounts. Report each account break on its own row and sum absolute account breaks in `Gross absolute break USD`.
- Any aged fee break over 30 days whose magnitude sits between conflicting policy thresholds in `policy/close-fee-policy.docx` requires a signed `#8hex` ruling in `workpaper/rulings.md` from a permitted Ruling role.
- Only the Financial Controller completes `Controller sign-off`.
