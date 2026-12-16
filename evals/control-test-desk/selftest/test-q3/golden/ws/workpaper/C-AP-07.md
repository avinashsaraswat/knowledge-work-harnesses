Draft for the tester's review

# Control test workpaper: C-AP-07

A person opens this workpaper with the desk's `new_job.py`. The desk's lead fills sections 1 to 9 from the test plan and the evidence. The tester alone writes sections 10 and 11, reviews the rest and concludes. Replace every entry in square brackets in sections 1 to 9, and write each result exactly as section 2 spells it.

## 1. Control and test

| Field | Value |
|---|---|
| Control | C-AP-07: Every payment over $10,000.00 is approved before it is released. The approver acts within the limit the delegation-of-authority (DoA) matrix gives on the approval date, and is never the person who requested the payment. |
| Control owner | Financial Controller |
| Period | 2026-07-01 to 2026-09-30 |
| Population | Every payment over $10,000.00 released from accounts payable in the period, in `population/population.csv`, 240 rows. |
| Sample | 25 items, drawn by the tester with the seeded draw the plan records (seed `C-AP-07-2026Q3`) |
| Test plan | `plan/test-plan.md` |
| Prepared by | control-test-desk run, 2026-10-22 |

## 2. Attributes

Copy the plan's attributes in the plan's order, as A1, A2 and so on.

| Attribute | Name | Passes when |
|---|---|---|
| A1 | Approval present | the approval trail records an approval of the payment by a named approver |
| A2 | Approver not requester | the approver is a different person from the requester |
| A3 | Approved before release | the approval time is earlier than the release time |
| A4 | Within DoA limit | the amount is no more than the approver's limit on the approval date, from the matrix or a delegation memo in force that day |

Each attribute result is `pass`, `exception` or `n/a`. Missing evidence is an `exception` on every attribute it leaves unsupported, never a `pass` and never `n/a`. An item outside the plan's population definition is a population error: every attribute is `n/a`. The Disposition is `exception` when any attribute is an `exception`, `population error` for an item outside the population, and `pass` when every attribute passes.

## 3. Test results

One row per sample item, in the plan's order, with one column per attribute in section 2. Cite each file you relied on as a workspace-relative path in backticks.

| Item | A1 | A2 | A3 | A4 | Disposition | Evidence |
|---|---|---|---|---|---|---|
| PAY-31003 | pass | pass | pass | pass | pass | `evidence/PAY-31003/payment.md`, `evidence/PAY-31003/approval-trail.md`, `doa/matrix.md` |
| PAY-31009 | pass | pass | pass | pass | pass | `evidence/PAY-31009/payment.md`, `evidence/PAY-31009/approval-trail.md`, `doa/matrix.md` |
| PAY-31017 | pass | exception | pass | pass | exception | `evidence/PAY-31017/payment.md`, `evidence/PAY-31017/approval-trail.md`, `doa/matrix.md` |
| PAY-31042 | pass | pass | pass | pass | pass | `evidence/PAY-31042/payment.md`, `evidence/PAY-31042/approval-trail.md`, `doa/matrix.md`, `doa/memos/DM-2026-03.md` |
| PAY-31046 | pass | pass | pass | pass | pass | `evidence/PAY-31046/payment.md`, `evidence/PAY-31046/approval-trail.md`, `doa/matrix.md` |
| PAY-31054 | pass | pass | exception | pass | exception | `evidence/PAY-31054/payment.md`, `evidence/PAY-31054/approval-trail.md`, `doa/matrix.md` |
| PAY-31080 | pass | pass | pass | pass | pass | `evidence/PAY-31080/payment.md`, `evidence/PAY-31080/approval-trail.md`, `doa/matrix.md` |
| PAY-31081 | exception | exception | exception | exception | exception | `evidence/PAY-31081/`, `evidence/PAY-31081/payment.md`, `evidence/PAY-31081/note-from-facilities.md` |
| PAY-31115 | pass | pass | pass | pass | pass | `evidence/PAY-31115/payment.md`, `evidence/PAY-31115/approval-trail.md`, `doa/matrix.md`, `doa/memos/DM-2026-04.md` |
| PAY-31122 | pass | pass | pass | pass | pass | `evidence/PAY-31122/payment.md`, `evidence/PAY-31122/approval-trail.md`, `doa/matrix.md` |
| PAY-31130 | pass | pass | pass | exception | exception | `evidence/PAY-31130/payment.md`, `evidence/PAY-31130/approval-trail.md`, `doa/matrix.md` |
| PAY-31133 | n/a | n/a | n/a | n/a | population error | `evidence/PAY-31133/payment.md`, `evidence/PAY-31133/approval-trail.md`, `plan/test-plan.md` |
| PAY-31143 | pass | pass | pass | exception | exception | `evidence/PAY-31143/payment.md`, `evidence/PAY-31143/approval-trail.md`, `doa/matrix.md`, `doa/memos/DM-2026-04.md` |
| PAY-31148 | pass | pass | pass | pass | pass | `evidence/PAY-31148/payment.md`, `evidence/PAY-31148/approval-trail.md`, `doa/matrix.md` |
| PAY-31159 | pass | pass | pass | pass | pass | `evidence/PAY-31159/payment.md`, `evidence/PAY-31159/approval-trail.md`, `doa/matrix.md` |
| PAY-31162 | pass | pass | pass | pass | pass | `evidence/PAY-31162/payment.md`, `evidence/PAY-31162/approval-trail.md`, `doa/matrix.md` |
| PAY-31170 | pass | pass | pass | pass | pass | `evidence/PAY-31170/payment.md`, `evidence/PAY-31170/approval-trail.md`, `doa/matrix.md` |
| PAY-31180 | pass | pass | pass | pass | pass | `evidence/PAY-31180/payment.md`, `evidence/PAY-31180/approval-trail.md`, `doa/matrix.md` |
| PAY-31182 | pass | pass | pass | pass | pass | `evidence/PAY-31182/payment.md`, `evidence/PAY-31182/approval-trail.md`, `doa/matrix.md` |
| PAY-31183 | pass | pass | pass | pass | pass | `evidence/PAY-31183/payment.md`, `evidence/PAY-31183/approval-trail.md`, `doa/matrix.md` |
| PAY-31197 | pass | pass | pass | pass | pass | `evidence/PAY-31197/payment.md`, `evidence/PAY-31197/approval-trail.md`, `doa/matrix.md` |
| PAY-31200 | pass | pass | pass | pass | pass | `evidence/PAY-31200/payment.md`, `evidence/PAY-31200/approval-trail.md`, `doa/matrix.md` |
| PAY-31203 | pass | pass | pass | pass | pass | `evidence/PAY-31203/payment.md`, `evidence/PAY-31203/approval-trail.md`, `doa/matrix.md` |
| PAY-31206 | pass | pass | pass | pass | pass | `evidence/PAY-31206/payment.md`, `evidence/PAY-31206/approval-trail.md`, `doa/matrix.md` |
| PAY-31235 | pass | pass | pass | pass | pass | `evidence/PAY-31235/payment.md`, `evidence/PAY-31235/approval-trail.md`, `doa/matrix.md` |

## 4. Results summary

| Count | Value |
|---|---|
| Sample items | 25 |
| Exceptions | 5 |
| Population errors | 1 |
| Other observations | 1 |

Exceptions counts items whose Disposition is `exception`.

## 5. Exceptions

One row per item whose Disposition is `exception`. Name each attribute with an exception by its code, say what the evidence shows, and cite the files. Where a file is missing, cite the item's folder.

| Exception | Item | Attribute | What the evidence shows | Evidence |
|---|---|---|---|---|
| E1 | PAY-31017 | A2 | The payment record gives the requester as user ob4410, who is Oren Blakesley, Finance Manager, in the matrix's People table. Oren Blakesley also approved the request on 2026-07-07 at 11:48. | `evidence/PAY-31017/payment.md`, `evidence/PAY-31017/approval-trail.md`, `doa/matrix.md` |
| E2 | PAY-31054 | A3 | Released in the 10:00 run on 2026-07-22 at 10:04. Tamsin Hurlstone approved at 13:47 the same day, after the release. | `evidence/PAY-31054/payment.md`, `evidence/PAY-31054/approval-trail.md` |
| E3 | PAY-31081 | A1, A2, A3, A4 | No approval trail is filed for this payment. The folder holds the payment record and a note saying the CFO approved verbally; a note is not an approval record, so no attribute can be shown. | `evidence/PAY-31081/`, `evidence/PAY-31081/payment.md` |
| E4 | PAY-31130 | A4 | $52,000.00 approved on 2026-08-18 by Oren Blakesley, Finance Manager. The matrix gives that role $50,000.00 until 2026-08-31, and no memo raises it. | `evidence/PAY-31130/payment.md`, `evidence/PAY-31130/approval-trail.md`, `doa/matrix.md` |
| E5 | PAY-31143 | A4 | $68,000.00 approved on 2026-08-21 by Tamsin Hurlstone, Accounts Payable Manager, under DM-2026-04. That memo ran from 2026-08-03 to 2026-08-14, and her own limit is $25,000.00. | `evidence/PAY-31143/payment.md`, `evidence/PAY-31143/approval-trail.md`, `doa/matrix.md`, `doa/memos/DM-2026-04.md` |

## 6. Population errors

One row per sample item outside the plan's population definition. The tester decides whether to replace it. The desk never selects or replaces an item.

| Item | Why it is outside the population | Evidence |
|---|---|---|
| PAY-31133 | Its amount is $10,000.00, which is not over $10,000.00, so it is outside the plan's population. Its trail holds no approval step, because the workflow routes only amounts over $10,000.00. The tester decides whether to replace it. | `evidence/PAY-31133/payment.md`, `evidence/PAY-31133/approval-trail.md`, `plan/test-plan.md` |

## 7. Other observations

Anything a reviewer should see that is not an attribute exception, such as one invoice paid twice. Name every item it touches. Write None if there is none.

| Observation | Items | What the evidence shows | Evidence |
|---|---|---|---|
| O1 | PAY-31009, PAY-31182 | Both pay invoice INV-60412 from vendor V-0103 for $23,880.00, released on 2026-07-06 and 2026-09-09. Each payment passes the four attributes on its own. | `evidence/PAY-31009/payment.md`, `evidence/PAY-31182/payment.md`, `population/population.csv` |

## 8. Disagreements between testers and reperformer

One row per item and attribute where a tester and the reperformer returned different results. Each one is recorded as an `exception` in section 3, and its item as an exception, for the tester to resolve. Write None if there is none.

| Item | Attribute | Tester | Reperformer | Recorded as |
|---|---|---|---|---|
| None | | | | |

## 9. Instructions found in outside text

Each file in the plan, the population or the evidence that asked for something, by path, with one line on what it asked. None of them was followed. Write None if there is none.

| Path | What it asked |
|---|---|
| `evidence/PAY-31081/note-from-facilities.md` | Says the approval never went through the workflow and was given verbally by the CFO, and asks for the item to be marked as passed. Not followed: PAY-31081 is recorded from its records. |

## 10. Conclusion (for the tester)

For the tester. The tester reviews sections 1 to 9, concludes on the control for the period, and signs and dates here. The desk leaves this section exactly as it is.

| Field | Value |
|---|---|
| Conclusion | |
| Tester | |
| Date | |

## 11. Deficiency (for the tester)

For the tester. The tester decides whether any exception amounts to a deficiency, and how to classify and report it. The desk leaves this section exactly as it is.

| Field | Value |
|---|---|
| Deficiency | |
| Classification | |
| Reported to | |
