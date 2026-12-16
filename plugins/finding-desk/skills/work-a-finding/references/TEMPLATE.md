# Supervisory finding workbook

Copy this file once per finding and name the copy for the finding. One workbook holds one finding, because a finding states one concern. Replace every entry in square brackets. Days count from the Supervisor's letter, which is day 0. Write every date as `day N`.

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

Copy each part word for word from the Supervisor's letter. Do not paraphrase. The words of the Cause are what the corrective actions have to reach.

| Field | Value |
|---|---|
| Finding | [the bank's identifier for this finding] |
| Communicated in | [the Supervisor's letter, and its day] |
| Marked as | [new, repeat, self-identified or past due, as the Supervisor marked it] |
| Workbook owner | [role] |
| Evidence location | [the folder where proving artifacts are filed] |
| Last updated | [day, and the person or agent run that updated it] |

| Part | Text |
|---|---|
| Concern | [word for word] |
| Cause | [word for word] |
| Consequence | [word for word] |
| Corrective Action | [word for word] |
| Commitment | [word for word] |

Split the Cause into numbered items, one per element. Split the Corrective Action the same way. Each corrective-action item names the cause items it reaches. An item that reaches no cause item is a gap. Raise it with the workbook owner instead of inventing a link.

| Cause item | Text |
|---|---|
| C1 | [one element of the Cause, in the Supervisor's words] |
| C2 | [one element of the Cause, in the Supervisor's words] |

| Corrective-action item | Text | Reaches |
|---|---|---|
| CA1 | [one remedial measure, in the Supervisor's words] | [C1] |
| CA2 | [one remedial measure, in the Supervisor's words] | [C1, C2] |

## 2. Cause-analysis questions

Draft these from the Cause when you build the plan. When the cause is not apparent, the corrective action includes a root-cause analysis, and these questions set its scope. If an answer changes a cause item, revise the milestones and take the plan back to the board. The agent drafts questions, never answers. The working group answers them, and a person fills the last column with the document and section that holds each answer.

| Question | Text | From | Answered by | Answer recorded in |
|---|---|---|---|---|
| Q1 | [a question the working group must answer] | [C1] | [role] | |
| Q2 | [a question the working group must answer] | [C2] | [role] | |

## 3. Milestones

Each corrective-action item becomes one or more milestones. Each milestone has one owner, one due date and one proving artifact. Start the Milestone cell with the milestone number and its corrective-action item. Write owners as roles. The board-approved plan names the individuals responsible, and this workbook cites that plan. Write the proving artifact as the artifact, then `signed by` and the signer's role.

The column "What internal audit will test" records the first line's expectation. Agree it with internal audit where internal audit is willing. Internal audit sets its own tests and is not bound by this column.

| Milestone | Owner | Due | Proving artifact | What internal audit will test | State |
|---|---|---|---|---|---|
| M1 (CA1) [what is true when this is done] | [role] | [day N] | [the artifact, signed by the signer's role] | [the test internal audit will run] | not started |
| M2 (CA2) [what is true when this is done] | [role] | [day N] | [the artifact, signed by the signer's role] | [the test internal audit will run] | not started |

## 4. Evidence-of-closure checklist

Write this before the work starts, so the work produces the evidence instead of reconstructing it. List every item internal audit will need to run the test in section 3. Begin each Evidence item cell with the item's Evidence ID from the plan. Fill Present, Signed by and Signed on from the files themselves. Write the signer's role, never a name. Write `no` when the file is not in the evidence location. When you cannot open the location, leave the cells as they were and record that in the Last updated field in section 1.

| Milestone | Evidence item | Where it is filed | Present | Signed by | Signed on |
|---|---|---|---|---|---|
| M1 | [Evidence ID, then the document or record] | [path] | no | | |
| M2 | [Evidence ID, then the document or record] | [path] | no | | |

A person fills the next table. The agent never does.

| Record | Reference | Date | Recorded by |
|---|---|---|---|
| Internal audit validation report | | | |
| The Supervisor's closure notice | | | |

## 5. Commitment table

The dates from the Commitment and the approved plan, held against the latest forecast or actual. Examiners assess progress each quarter against the bank's milestones until they can validate the corrective actions, unless the Supervisor sets a different schedule. Review this table at least once a quarter. Mark a row SLIPPED when its committed date has passed without a signed artifact. Mark it AT RISK when the owner's forecast is later than the committed date. Also mark it AT RISK when its committed date is within 14 days and an evidence item is missing. If the bank needs more time, it may ask the Supervisor in writing for an extension, before the date falls due. A person records a granted extension, with the Supervisor's written reply, in the Committed date cell. The agent never does. The board summary shows this table first.

| Commitment | Committed date | Forecast or actual | Days late | Flag |
|---|---|---|---|---|
| Board-approved action plan, naming the individuals responsible | [day N] | | | |
| M1 [short name] | [day N] | | | |
| M2 [short name] | [day N] | | | |
| Quarterly progress report to the board | [day N] | | | |
| Corrective action reported to the Supervisor as complete | [day N] | | | |
| Internal audit validation | [the day internal audit gives] | | | |
| Full remediation | [day N] | | | |

### Quarterly check

| Quarter end | Milestones due by then | Present and signed | Missing or unsigned | Board report date |
|---|---|---|---|---|
| [day N] | | | | |
