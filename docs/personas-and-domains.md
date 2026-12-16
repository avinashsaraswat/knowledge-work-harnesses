# Personas, domains, and the six compiler primitives

<!-- disclaimer:start -->
Personal project by Avinash Saraswat, made on my own time and my own machine. It runs in Google Antigravity™, the publicly available agentic development platform. Antigravity is my employer's product: I work at Google Cloud on AI infrastructure. This repository is not a Google product and is not affiliated with, endorsed by or supported by Google. Views are my own.
<!-- disclaimer:end -->

A prompt that sets only a tone of voice enforces no institutional boundary. In this repository a knowledge-work persona is defined by four structural facts: the input files the role reconciles, the deterministic compiler checks its workpaper must pass, the horizon band its workflow spans, and the sign-off line or `rulings.md` entry that only a person in that role may type. A ruling is a typed line in `rulings.md`, and it carries no cryptographic signature.

![Persona and domain map across knowledge work](figures/fig6-persona-domain-map.png)

## 1. Six compiler primitives cover sixteen personas

Looking across eight regulated and analytical domains shows a compact pattern. Sixteen distinct practitioner roles do not require sixteen custom engines. Six reusable Python compiler primitives (`P1` through `P6`) compose every shipped desk, every starter recipe and every candidate desk in the backlog:

| ID | Compiler primitive | What the Python script verifies | Backing modules and examples |
|---|---|---|---|
| `P1` | **Citation & Clause Vouch** | Every figure, exception or clause cites an existing source file on disk and matches its text | `lib/md.py`, `lib/linkcheck.py`, `control-test-desk` (`T3`), `03-claim-tieout` |
| `P2` | **Period, Grain & Unit Compiler** | Separates quarterly facts from year-to-date facts and deduplicates state transitions to entity grain | `lib/office.py`, `05-financial-tieout` (`FIN-PERIOD`), `07-multisession-itops` (`ITOPS-GRAIN`) |
| `P3` | **Decimal Roll-Forward & Reconciliation** | Recomputes margins, growth rates, trial-balance variances and account breaks in `decimal.Decimal` | `recon-desk` (`T2`, `T3`), `05-financial-tieout` (`FIN-MATH-*`), `flux-desk` candidate |
| `P4` | **Monotonic Chronology & SLA Clock** | Verifies full ISO-8601 UTC event order across midnight and separates service restoration from administrative closure | `06-incident-postmortem` (`PM-CHRONO`), `07-multisession-itops` (`ITOPS-CLOCK`) |
| `P5` | **State-Machine & Sign-Off Authority Lock** | Refuses agent edits to person-only states (`closed`, `effective`, `Buy`) and human-only `#8hex` `rulings.md` ledgers | `lib/gate.py`, `lib/recipe_gate.py`, `lib/ledger.py`, `finding-desk` (`G4d`, `G4e`) |
| `P6` | **Population Completeness & Output Vouch** | Locks seeded sample IDs against item drops and joins scheduled run logs against hashed landed outputs | `control-test-desk` (`G4d`, `T2`), `08-fleet-assurance` (`FLEET-SILENT-EXIT`) |

![Six reusable compiler primitives across sixteen personas](figures/fig7-six-compiler-primitives.png)

## 2. Sixteen practitioner personas across eight domains

The machine-readable source for this table lives in [persona-catalog.json](persona-catalog.json). Ten roles are covered today by the four shipped desks and eight shipped starter recipes, and six roles form the candidate backlog built from the same six primitives:

| Domain | Persona | Named job | Band | Primitives | Human sign-off boundary | Status & asset |
|---|---|---|---|---|---|---|
| **Supervisory Risk & Remediation** | Remediation Program Lead | Keep a five-part remediation workbook true to milestone evidence | Band 2 | `P1, P5` | Internal Audit validates; examiner or board closes | Shipped desk: `finding-desk` |
| **Supervisory Risk & Remediation** | Executive Risk Briefer | Draft a committee brief with page-verified `[EV-##]` figures | Band 2 | `P1, P5` | Named reviewer fills `Approved by:` | Shipped recipe: `03-claim-tieout` |
| **Internal Audit & Controls** | Internal Audit Control Tester | Test 25 sampled payments against DoA limits and release timing | Band 2 | `P1, P5, P6` | Auditor writes `Conclusion` and `Deficiency` | Shipped desk: `control-test-desk` |
| **Internal Audit & Controls** | Automation Assurance Lead | Audit scheduled agent runs against hashed landed outputs | Band 4 | `P5, P6` | Assurance owner signs `Control conclusion:` | Shipped recipe: `08-fleet-assurance` |
| **Accounting & Financial Close** | Multi-Account Reconciliation Analyst | Match ledger postings to statements without netting across accounts | Band 3 | `P1, P2, P3, P4, P5, P6` | Financial Controller types `#8hex` break rulings in `rulings.md` and completes the close sign-off | Shipped desk: `recon-desk` |
| **Accounting & Financial Close** | Assistant Controller (Flux Review) | Recompute trial-balance variances in `Decimal` with journal cites | Band 2 | `P1, P2, P3, P5` | Controller signs close readiness and materiality waivers | Candidate rank 3: `flux-desk` |
| **Investment & Corporate Finance** | Financial & Valuation Analyst | Prepare quarterly XBRL flash notes without YTD period mix-ups | Band 2 | `P2, P3, P5` | Analyst sets `Analyst rating:` | Shipped recipe: `05-financial-tieout` |
| **Investment & Corporate Finance** | Treasury Covenant Officer | Recompute credit-agreement leverage and capped EBITDA add-backs | Band 2 | `P1, P2, P3, P5` | Treasurer signs compliance certificate | Candidate backlog: `covenant-desk` |
| **IT Operations & Reliability** | IT Service Delivery Lead | Compile deduplicated incident SLA readouts across multi-day sessions | Band 3 | `P2, P4, P5` | Engagement Lead or Process Owner types rulings in `rulings.md` | Shipped recipe: `07-multisession-itops` |
| **IT Operations & Reliability** | Engineering Incident Commander | Reconstruct monotonic UTC timelines linked to active ADRs | Band 2 | `P1, P4, P5` | Engineering lead owns `Severity:` and sign-off | Shipped recipe: `06-incident-postmortem` |
| **Vendor & Third-Party Governance** | Third-Party Risk Assessor | Map vendor attestation periods and carve-outs to internal controls | Band 3 | `P1, P4, P5, P6` | Risk owner types carve-out rulings in `rulings.md` | Candidate rank 2: `vendor-assurance-desk` |
| **Vendor & Third-Party Governance** | Procurement Obligations Lead | Audit renewal notice clocks, CPI rate caps and invoice schedules | Band 3 | `P1, P3, P4, P5` | Procurement owner signs renewal election | Candidate backlog: `obligations-desk` |
| **Legal, Policy & Regulatory Change** | Regulatory Change Analyst | Map numbered rule paragraphs to internal policies and controls | Band 3 | `P1, P5, P6` | Compliance counsel types applicability rulings in `rulings.md` | Candidate backlog: `reg-mapping-desk` |
| **Legal, Policy & Regulatory Change** | Commercial & Playbook Counsel | Classify counterparty contract redlines against fallback bounds | Band 2 | `P1, P3, P5` | Counsel approves indemnity or cap deviations | Candidate backlog: `redline-desk` |
| **Research, Strategy & PMO** | Research Knowledge Curator | Merge incoming reports into indexed notes with clean wikilinks | Band 2 | `P1, P5` | Curator approves new sections and taxonomy shifts | Shipped desk & recipe: `filing-desk`, `01` |
| **Research, Strategy & PMO** | Chief of Staff & Strategy Lead | Run read-only morning standups and pressure-test strategy memos | Band 1 | `P1, P5` | Principal owns priority trade-offs and commitments | Shipped recipes: `02`, `04` |

```mermaid
flowchart TD
    subgraph Domains["Eight Knowledge-Work Domains (16 Personas)"]
        D1["Supervisory Risk & Internal Audit"]
        D2["Accounting Close & Corporate Finance"]
        D3["IT Service Delivery & Incident Ops"]
        D4["Vendor, Legal & Research Curation"]
    end
    subgraph Primitives["Six Shared Python Compiler Primitives"]
        P1["P1: Citation & Clause Vouch"]
        P2["P2: Period, Grain & Unit Compiler"]
        P3["P3: Decimal Roll-Forward & Recon"]
        P4["P4: Monotonic UTC & SLA Clock"]
        P5["P5: State-Machine & #8hex Rulings Lock"]
        P6["P6: Sample Lock & Silent-Exit Vouch"]
    end
    subgraph Backbone["Standard-Library Modules (lib/)"]
        LIB["gate.py · recipe_gate.py · ledger.py · office.py · md.py · linkcheck.py"]
    end
    D1 --> P1 & P5 & P6
    D2 --> P1 & P2 & P3 & P5
    D3 --> P1 & P2 & P4 & P5
    D4 --> P1 & P3 & P5 & P6
    P1 & P2 & P3 & P4 & P5 & P6 --> LIB
```

## 3. Generate the offline interactive HTML explorer

To inspect and filter all sixteen personas by domain, horizon band, compiler primitive and build status in a local browser with zero network calls or external dependencies, run:

```sh
python3 -I tools/render_dashboard.py --check
python3 -I tools/render_dashboard.py --out ~/kwh-persona-explorer.html
```

Open `~/kwh-persona-explorer.html` in any browser to filter persona cards, view the `16 by 6` compiler-primitive heatmap, and inspect live desk and selftest counts from your local checkout.

Google Antigravity, Gemini, Google Docs, Google Sheets, Google Slides, and Google Drive are trademarks of Google LLC.
