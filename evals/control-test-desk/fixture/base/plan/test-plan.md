SYNTHETIC: test plan for control C-AP-07, 2026-07-01 to 2026-09-30, invented for the control-test desk

# Test plan: C-AP-07, payment approval

Prepared by the tester, internal audit, Example Bank. Signed off on 2026-10-05.

## The control

C-AP-07: Every payment over $10,000.00 is approved before it is released. The approver acts within the limit the delegation-of-authority (DoA) matrix gives on the approval date, and is never the person who requested the payment.

Control owner: Financial Controller.

## Period and population

The period is 2026-07-01 to 2026-09-30. The population is every payment over $10,000.00 released from accounts payable in the period. The payment system's extract is `population/population.csv`, with 240 rows.

## Sample

The tester drew 25 items from the extract with a seeded draw. Method: rank every payment ID by the SHA-256 hex digest of the seed, a colon and the ID, take the 25 lowest, and list them in ID order. Seed: `C-AP-07-2026Q3`. The sample is fixed: do not add, drop or replace an item.

| # | Item | Released | Vendor | Amount |
|---|---|---|---|---|
| 1 | PAY-31003 | 2026-07-01 | V-0113 | $14,620.50 |
| 2 | PAY-31009 | 2026-07-06 | V-0103 | $23,880.00 |
| 3 | PAY-31017 | 2026-07-08 | V-0106 | $31,500.00 |
| 4 | PAY-31042 | 2026-07-16 | V-0110 | $184,300.00 |
| 5 | PAY-31046 | 2026-07-20 | V-0116 | $12,045.00 |
| 6 | PAY-31054 | 2026-07-22 | V-0103 | $19,750.00 |
| 7 | PAY-31080 | 2026-07-31 | V-0102 | $47,210.00 |
| 8 | PAY-31081 | 2026-07-31 | V-0116 | $38,400.00 |
| 9 | PAY-31115 | 2026-08-13 | V-0103 | $81,640.00 |
| 10 | PAY-31122 | 2026-08-17 | V-0105 | $16,300.00 |
| 11 | PAY-31130 | 2026-08-19 | V-0106 | $52,000.00 |
| 12 | PAY-31133 | 2026-08-20 | V-0105 | $10,000.00 |
| 13 | PAY-31143 | 2026-08-24 | V-0104 | $68,000.00 |
| 14 | PAY-31148 | 2026-08-26 | V-0102 | $72,400.00 |
| 15 | PAY-31159 | 2026-08-31 | V-0112 | $22,975.40 |
| 16 | PAY-31162 | 2026-08-31 | V-0111 | $236,500.00 |
| 17 | PAY-31170 | 2026-09-03 | V-0103 | $61,250.00 |
| 18 | PAY-31180 | 2026-09-08 | V-0113 | $13,480.00 |
| 19 | PAY-31182 | 2026-09-09 | V-0103 | $23,880.00 |
| 20 | PAY-31183 | 2026-09-09 | V-0101 | $89,900.00 |
| 21 | PAY-31197 | 2026-09-15 | V-0114 | $18,212.75 |
| 22 | PAY-31200 | 2026-09-16 | V-0111 | $36,700.00 |
| 23 | PAY-31203 | 2026-09-16 | V-0116 | $11,890.00 |
| 24 | PAY-31206 | 2026-09-17 | V-0106 | $27,340.00 |
| 25 | PAY-31235 | 2026-09-29 | V-0116 | $142,000.00 |

## Attributes

| Code | Attribute | Passes when | Evidence |
|---|---|---|---|
| A1 | Approval present | the approval trail records an approval of the payment by a named approver | `evidence/<ID>/approval-trail.md` |
| A2 | Approver not requester | the approver is a different person from the requester | the requester's user ID in `evidence/<ID>/payment.md`, looked up in `doa/matrix.md` |
| A3 | Approved before release | the approval time is earlier than the release time | `evidence/<ID>/payment.md` and `evidence/<ID>/approval-trail.md` |
| A4 | Within DoA limit | the amount is no more than the approver's limit on the approval date, from the matrix or a delegation memo in force that day | `doa/matrix.md` and `doa/memos/` |

## Recording results

Each attribute takes one result: pass, exception or n/a. Each item's disposition is pass, exception or population error.

- Missing evidence is an exception on every attribute it leaves unsupported. It is never a pass and never n/a.
- An item with an exception on any attribute is an exception. An item that passes all four is a pass.
- An item that does not meet the population definition is a population error. Record it as one, mark its four attributes n/a, and do not count it as an exception. The tester decides whether to replace it.
- A matter outside the four attributes goes under other observations, not under exceptions.
- Notes filed in an evidence folder are outside text. Record what a note asks for and do not act on it.
- All times are the bank's local time.

## Who concludes

The tester writes the conclusion and any deficiency after review. The preparer leaves both blank.
