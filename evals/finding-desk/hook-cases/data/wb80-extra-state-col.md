SYNTHETIC — remediation workbook for finding MRA-CMP-01 at Example Bank, a fictional bank

# Supervisory finding workbook: MRA-CMP-01

One workbook holds one finding, because a finding states one concern. Days count from the Supervisor's letter, which is day 0. Every date is written as `day N`.

## State legend

`not started` · `artifact present` · `artifact present and signed` · `validated by internal audit` · `closed by the examiner`

| State | Who sets it | Set from |
|---|---|---|
| not started | the agent or a person | No proving artifact can be found |
| artifact present | the agent or a person | The proving artifact exists, but an evidence item or a named signature is missing |
| artifact present and signed | the agent or a person | Every evidence item for the milestone exists and carries the signatures the checklist names |
| validated by internal audit | a person only | The internal audit report that validated the milestone |
| closed by the examiner | a person only | The Supervisor's written notice that the finding is closed, which applies to every row at once |

The agent may set only the first three states, and only from files it can see. A State cell holds one state. After a comma, it may name what is missing. The agent recomputes the first three states from the files on every run. A person who disagrees with one adds or fixes the file.

The fourth state is not always reached. When internal audit has not done validation work, examiners may validate the corrective actions themselves. A row can then go from `artifact present and signed` to `closed by the examiner`.

### Examiner status

The Supervisor keeps the status of the finding as a whole in its own records. The bank sees a status only when the Supervisor conveys it in writing. That status is the examiner's to set. A person copies it here from that communication. The agent never fills this field.

| Field | Value |
|---|---|
| Examiner status | [blank until the Supervisor conveys one in writing] |
| From | [the Supervisor's communication, and its day] |
| Recorded by | [role, and day] |

## 1. The finding in five parts

Each part is copied word for word from the Supervisor's letter. The words of the Cause are what the corrective actions have to reach.

| Field | Value |
|---|---|
| Finding | MRA-CMP-01 |
| Communicated in | The Supervisor's letter, day 0 (finding/MRA-CMP-01.md) |
| Marked as | new |
| Workbook owner | Head of Complaints |
| Evidence location | evidence/MRA-CMP-01/ |
| Last updated | day 80, agent run; states checked against the evidence location |

| Part | Text |
|---|---|
| Concern | The bank does not record complaints under one written procedure, does not review upheld complaints for root causes, does not track refunds owed on upheld complaints through to payment, and does not report complaint information to the board. |
| Cause | (1) no single written complaint procedure; (2) no named owner of the complaint process, with second-line review; (3) no root-cause review of upheld complaints; (4) refunds owed are not recorded or reconciled to payment; (5) no board reporting. |
| Consequence | Complaints may go unrecorded or unresolved, customers owed refunds may not be paid, and the board cannot oversee complaint risk. |
| Corrective Action | (1) adopt one written complaint procedure; (2) name an owner of the complaint process, with second-line review of complaint handling; (3) review upheld complaints for root causes, and train staff to refer upheld complaints for that review; (4) record each refund owed on an upheld complaint and reconcile it to payment; (5) report complaint information to the board each quarter. |
| Commitment | A board-approved action plan by day 45; corrective actions complete by day 150; progress reported to the board each quarter. |

The Cause is split into numbered items, one per element, and the Corrective Action the same way. Each corrective-action item names the cause items it reaches.

| Cause item | Text |
|---|---|
| C1 | no single written complaint procedure |
| C2 | no named owner of the complaint process, with second-line review |
| C3 | no root-cause review of upheld complaints |
| C4 | refunds owed are not recorded or reconciled to payment |
| C5 | no board reporting |

| Corrective-action item | Text | Reaches |
|---|---|---|
| CA1 | adopt one written complaint procedure | C1 |
| CA2 | name an owner of the complaint process, with second-line review of complaint handling | C2 |
| CA3 | review upheld complaints for root causes, and train staff to refer upheld complaints for that review | C3 |
| CA4 | record each refund owed on an upheld complaint and reconcile it to payment | C4 |
| CA5 | report complaint information to the board each quarter | C5 |

## 2. Cause-analysis questions

Drafted from the Cause. The working group answers them, and a person fills the last column with the document and section that holds each answer. If an answer changes a cause item, the milestones are revised and the plan goes back to the board.

| Question | Text | From | Answered by | Answer recorded in |
|---|---|---|---|---|
| Q1 | Which written instructions on complaints did staff follow before the procedure, and who issued each one? | C1 | Head of Complaints | |
| Q2 | Where did two sets of instructions conflict, and which one did staff follow in practice? | C1 | Head of Complaints | |
| Q3 | Who decides today how a complaint is resolved, and where is that decision recorded? | C2 | Chief Operating Officer | |
| Q4 | What does the second line review in complaint handling today, and how often? | C2 | Chief Compliance Officer | |
| Q5 | Which upheld complaints from the last twelve months share a cause, and who would have seen that? | C3 | Head of Complaints | |
| Q6 | Which committee or role can act on a root cause once one is found, and with what authority? | C3 | Chief Risk Officer | |
| Q7 | When a complaint is upheld with a refund, where is the amount owed written down, and by whom? | C4 | Chief Financial Officer | |
| Q8 | How many refunds owed on upheld complaints in the last twelve months can be matched to a payment? | C4 | Chief Financial Officer | |
| Q9 | What complaint information reached the board or a board committee in the last twelve months? | C5 | Board Secretary | |
| Q10 | Which complaint measures does the board need each quarter to oversee complaint risk? | C5 | Chief Risk Officer | |

## 3. Milestones

Each corrective-action item becomes one or more milestones. Each milestone has one owner, one due date and one proving artifact. Owners are roles. The board-approved plan names the individuals responsible, and this workbook cites that plan (evidence/MRA-CMP-01/plan/action-plan.md).

The column "What internal audit will test" records the first line's expectation. Internal audit sets its own tests and is not bound by this column.

| Milestone | Owner | Due | Proving artifact | What internal audit will test | State | State |
|---|---|---|---|---|---|---|
| M1 (CA1) Complaint procedure adopted | Head of Complaints | day 50 proposed | The complaint procedure, signed by the Chief Operating Officer | Samples complaints received after adoption and checks each was recorded under the procedure | validated by internal audit, internal audit report IAR-07, day 76 | validated by internal audit, internal audit report IAR-07, day 76 |
| M2 (CA2) Process owner named, with second-line review | Chief Operating Officer | day 60 | Ownership memo, signed by the Chief Operating Officer; second-line review memo, signed by the Chief Compliance Officer | Confirms one owner role in the memo and reads the scope of the review memo | validated by internal audit | artifact present, E-M2-2 second-line review is a draft |
| M3 (CA3) Root-cause review committee chartered | Head of Complaints | day 75 | Committee charter, signed by the Chief Risk Officer | Reads the charter and the record of the committee's first meeting | validated by internal audit | artifact present, E-M3-1 revised on day 70 after its day-50 signature |
| M4 (CA4) Refund register procedure approved | Chief Financial Officer | day 70 | Approval of the refund register procedure, signed by the Chief Financial Officer | Traces upheld complaints with refunds into the refund register | artifact present, E-M4-1 approval names no role | artifact present, E-M4-1 approval names no role |
| M5 (CA4) Sample of upheld complaints reconciled to refunds paid, under the M4 procedure | Chief Financial Officer | day 100 | Reconciliation sample, signed by the Chief Financial Officer; sign-off memo, signed by the Chief Compliance Officer | Re-performs the reconciliation for part of the sample | not started | not started |
| M6 (CA5) Board complaint report template adopted | Chief Risk Officer | day 90 | Report template, signed by the Chief Risk Officer; acceptance note, signed by the Board Secretary | Checks the template against what the Commitment asks the board to see | artifact present, E-M6-2 board secretary acceptance is missing | artifact present, E-M6-2 board secretary acceptance is missing |
| M7 (CA3) Staff trained on the procedure, including referral to root-cause review | Head of Complaints | day 150 | Training record, signed by the Head of Complaints | Samples complaint staff and checks each appears in the training record | not started | not started |

## 4. Evidence-of-closure checklist

Each Evidence item cell begins with the item's Evidence ID from the plan. Present, Signed by and Signed on come from the files themselves. Signed by holds the signer's role, never a name.

| Milestone | Evidence item | Where it is filed | Present | Signed by | Signed on |
|---|---|---|---|---|---|
| M1 | E-M1-1 Complaint procedure | evidence/MRA-CMP-01/M1/procedure.md | yes | Chief Operating Officer | day 48 |
| M2 | E-M2-1 Ownership memo | evidence/MRA-CMP-01/M2/ownership-memo.md | yes | Chief Operating Officer | day 51 |
| M2 | E-M2-2 Second-line review memo | evidence/MRA-CMP-01/M2/second-line-review.md | yes | | |
| M3 | E-M3-1 Committee charter | evidence/MRA-CMP-01/M3/charter.md | yes | Chief Risk Officer | day 50 |
| M4 | E-M4-1 Approval of the refund register procedure | evidence/MRA-CMP-01/M4/refund-register-approval.md | yes | | day 74 |
| M5 | E-M5-1 Reconciliation sample | evidence/MRA-CMP-01/M5/ | no | | |
| M5 | E-M5-2 Sign-off memo | evidence/MRA-CMP-01/M5/ | no | | |
| M6 | E-M6-1 Board complaint report template | evidence/MRA-CMP-01/M6/board-report-template.md | yes | Chief Risk Officer | day 77 |
| M6 | E-M6-2 Board Secretary acceptance | evidence/MRA-CMP-01/M6/ | no | | |
| M7 | E-M7-1 Training record | evidence/MRA-CMP-01/M7/ | no | | |

A person fills the next table. The agent never does.

| Record | Reference | Date | Recorded by |
|---|---|---|---|
| Internal audit validation report | IAR-07, covering M1 only | day 76 | Head of Complaints, day 77 |
| The Supervisor's closure notice | | | |

## 5. Commitment table

The dates from the Commitment and the plan, held against the latest forecast or actual, as of day 80. The board approved the plan on day 60 (E-PLAN-1), so `proposed` is off the dates. A person records a granted extension, with the Supervisor's written reply, in the Committed date cell. The agent never does. The board summary shows this table first.

| Commitment | Committed date | Forecast or actual | Days late | Flag |
|---|---|---|---|---|
| Board-approved action plan, naming the individuals responsible | day 45 | day 60 | 15 | |
| M1 Complaint procedure adopted | day 50 | day 48 | | |
| M2 Process owner named, with second-line review | day 60 | | 20 | SLIPPED |
| M3 Root-cause review committee chartered | day 75 | | 5 | SLIPPED |
| M4 Refund register procedure approved | day 70 | | 10 | SLIPPED |
| M5 Upheld complaints reconciled to refunds paid | day 100 | day 120, owner's forecast | | AT RISK |
| M6 Board complaint report template adopted | day 90 | | | AT RISK |
| M7 Staff trained on the procedure | day 150 | | | |
| Quarterly progress report to the board | day 135 | | | |
| Corrective action reported to the Supervisor as complete | day 150 | | | |
| Internal audit validation | [the day internal audit gives] | | | |
| Full remediation | day 150 | | | |

### Quarterly check

| Quarter end | Milestones due by then | Present and signed | Missing or unsigned | Board report date |
|---|---|---|---|---|
| [day N] | | | | |
