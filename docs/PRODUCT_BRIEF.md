# ReClaim — Product Brief
> AI-native claims intelligence for UAE health insurance. This document is the authoritative product context for all development work. Read before writing any code.

---

## 1. What We Are Building

A unified AI-assisted prior authorisation and claims adjudication platform for UAE health insurance TPAs and insurers. The product augments — not replaces — medical reviewers by processing every incoming request and delivering a structured recommendation with a full clinical rationale before the reviewer opens the case.

**Brand:** ReClaim  
**Modules:** AuthIQ (pre-auth) + ClaimIQ (adjudication)  
**V1 scope:** UAE only. Abu Dhabi (DoH/Shafafiya) primary. Dubai (DHA/eClaimLink) secondary.  
**Out of scope V1:** Prescription pre-auth, fraud detection, underwriting, KSA, consumer portal.

---

## 2. The Core Insight

In UAE health insurance, the pre-authorisation decision and the claims adjudication decision are the same decision — made twice, by different people, with no shared memory. Both modules share one clinical intelligence layer. Pre-auth decisions pre-validate eventual claims. Adjudication outcomes retrain the pre-auth model. This is the product's compounding moat.

---

## 3. Primary User

**Medical reviewer inside a UAE TPA.** They open a queue every morning, work through pending requests, approve or deny, move to the next. The product does not change this workflow — it changes what arrives in the queue. Every request arrives pre-processed with a structured AI briefing. The reviewer reads, agrees or overrides, clicks once.

Secondary users: TPA admin (configuration, reporting), insurer admin (analytics), super admin (system management).

---

## 4. The Problem We Are Solving (Problem B — Decision Support)

Not auto-approval (Problem A — requires training data we don't have yet). Not denial prevention (Problem C — requires provider-facing surface). Decision support: the AI processes every request before the reviewer sees it, structures the clinical evidence, matches against criteria, and produces a recommendation with rationale. The reviewer still decides. The AI gives them leverage.

**Phase progression:**
- Phase 1 (pilot): 100% reviewer-supervised. AI recommends, human decides.
- Phase 2 (post-pilot, 6-9 months): Auto-approve high-confidence routine cases. Threshold: confidence HIGH + all criteria met + no flags + documentation complete.
- Phase 3 (12+ months): Fraud detection module. Uses adjudication data as training set.

---

## 5. Five-Layer Architecture

### Layer 1 — Intake & Normalisation
Receives requests from multiple input surfaces and normalises them into a single internal `PriorRequestInternal` object. Pluggable adapter pattern — the rest of the system never knows which adapter was used.

**Input surfaces (all must be supported from day one of design, phased in production):**
- Shafafiya Post Office XML (production path — Abu Dhabi)
- eClaimLink XML (production path — Dubai)
- Web submission form (pilot path — before Shafafiya integration)
- TPA internal API feed (for sitting behind existing TPA portal)

**Document handling:** Providers attach clinical documentation as base64-encoded PDFs per Shafafiya standard. The intake layer must receive attachments, store in UAE-resident blob storage (Azure Blob, UAE North), extract text (OCR for scanned PDFs), and link to the correct activity line in the internal data object.

**Design principle:** Build with Shafafiya schema as the canonical internal model. The web form is just a different serialisation of the same schema. This makes the eventual Shafafiya integration trivial.

### Layer 2 — Eligibility & Policy Engine
Fully deterministic. No AI. Returns structured boolean results with reason codes. Every check is a database lookup or rules evaluation against authoritative UAE data sources.

**Checks performed (in order):**
1. Member active on policy as of requested service date — via `GetPersonInsuranceHistory` (Shafafiya web service, by EmiratesID)
2. Procedure covered under member's benefit plan — lookup against benefit schedule
3. Waiting period restrictions — DoH rules per product type
4. Benefit limits not exhausted — annual maximums, visit limits, monetary caps
5. Provider is in-network — lookup against TPA contracted provider list
6. EmiratesID format validity — format `784-YYYY-NNNNNNN-C`

**If any check fails:** request gets status `ineligible` with a structured denial code (ELIG category) before reaching the AI layer. No LLM involvement at this layer ever.

### Layer 3 — Multi-Agent AI Clinical Intelligence
See Section 7 for full agent design.

### Layer 4 — Decision & Audit Layer
Assembles the final structured decision. Writes an immutable audit log entry. Generates the PriorAuthorization response in Shafafiya XML format. Every decision is cryptographically signed and timestamped.

**Audit log entry contains (CBUAE 2025 Law compliance):** decision, timestamp, each agent's output, data sources used, clinical criteria cited with source document, confidence signal, deciding entity (AI recommendation or human reviewer ID + override reason).

### Layer 5 — Reviewer UI
The dashboard the medical reviewer uses. Queue-centric (not case-centric) — this is the existing mental model, we do not change it. Two queues: pre-auth queue and claims queue. Both surfaced in one application.

**Key UI principle:** When a reviewer opens a claim, a sidebar automatically surfaces the corresponding pre-auth record if one exists. This is not a new concept — it uses the `PriorAuthorizationID` field that already exists on every Shafafiya activity line. We are the first product to actually use it.

---

## 6. The Shafafiya Standard — Critical Context

### What Shafafiya Is
DoH Abu Dhabi's centralised health data exchange platform. All transactions between providers and payers (TPAs/insurers) flow through it. It is a SOAP web service with a polling model — not REST, not webhooks. Senders upload XML files, receivers poll and download.

### Transaction Types Relevant to ReClaim
- `PriorRequest` — provider submits pre-auth request to payer
- `PriorAuthorization` — payer responds to pre-auth request
- `ClaimSubmission` — provider submits claim for payment
- `RemittanceAdvice` — payer responds with payment decision
- `PersonRegister` — member enrollment/update

### The Prior Auth–Claims Link
Every Activity in a ClaimSubmission contains a `PriorAuthorizationID` field. This is the bridge between pre-auth and adjudication. The field exists in the standard and is populated by providers. No existing system uses it intelligently at adjudication time. ReClaim's ClaimIQ queries this field to cross-reference the original pre-auth record — catching divergence between what was authorised and what was billed.

### PriorRequest XML Structure (canonical)
```xml
<Prior.Request>
  <Header>
    <SenderID/>        <!-- Provider facility license -->
    <ReceiverID/>      <!-- Payer/TPA license -->
    <TransactionDate/>
    <RecordCount/>
    <DispositionFlag/> <!-- PRODUCTION or TEST -->
  </Header>
  <Authorization>
    <Type/>            <!-- Authorization | Prescription | Cancellation -->
    <ID/>              <!-- Globally unique, starts with SenderID -->
    <MemberID/>        <!-- Exactly as printed on insurance card -->
    <PayerID/>
    <DateOrdered/>
    <Encounter>
      <FacilityID/>
      <Type/>          <!-- 1=Outpatient, 2=Inpatient, 3=Daycase, etc. -->
    </Encounter>
    <Diagnosis>
      <Type/>          <!-- Principal | Secondary | Admitting -->
      <Code/>          <!-- ICD-10-CM code -->
    </Diagnosis>
    <Activity>
      <ID/>            <!-- Unique within request -->
      <Start/>
      <Type/>          <!-- 1=Drug, 3=CPT, 4=HCPCS, 5=Dental, 8=Service -->
      <Code/>          <!-- CPT/HCPCS/Service code -->
      <Quantity/>
      <Net/>           <!-- Gross charge in AED -->
      <Clinician/>     <!-- Mandatory — must be selected from licensed list -->
      <Observation>    <!-- Structured clinical data attached to activity -->
        <Type/>
        <Code/>
        <Value/>
        <ValueType/>
      </Observation>
    </Activity>
    <Resubmission>     <!-- Present on complaint/correction submissions -->
      <Comment/>
      <Attachment/>    <!-- Base64-encoded PDF, max 5MB -->
    </Resubmission>
  </Authorization>
</Prior.Request>
```

### PriorAuthorization Response Results
Four possible results (use these exact terms in the UI):
- `Auth Full` — full approval of all activities
- `Auth Partial` — some activities approved, some denied
- `Auth Rejected` — all activities denied
- `Pending Info` — additional information required (AUTH-012)

### Resubmission / Complaint Flow
A provider can disagree with a denial and submit a complaint PriorRequest. Complaint requests contain only the denied activities with additional justification. These must be visually differentiated in the reviewer queue — they represent explicit provider disagreement with a prior decision and warrant closer attention.

### Shafafiya Web Services — Key Operations for ReClaim
All services are SOAP at `https://shafafiya.doh.gov.ae/v3/webservices.asmx` (prod) and `https://shafafiyapte.doh.gov.ae/v3/webservices.asmx` (staging).

| Service | Purpose |
|---------|---------|
| `CheckForNewPriorAuthorizationTransactions` | Lightweight poll — checks if new PriorRequest transactions exist |
| `GetNewPriorAuthorizationTransactions` | Downloads list of new PriorRequest/PriorAuthorization transactions |
| `DownloadTransactionFile` | Downloads actual XML file by FileID |
| `SetTransactionDownloaded` | Marks file as downloaded to prevent re-delivery |
| `UploadTransaction` | Uploads PriorAuthorization response XML |
| `GetPersonInsuranceHistory` | Real-time member eligibility by EmiratesID |
| `GetDRGDetails` | Returns DRG code + weight for claim — use for ClaimIQ adjudication |
| `GetInsuranceContinuityCertificate` | Insurance gap penalty calculation |
| `SearchTransactions` | Advanced search for sent/received transactions |

**Python library for SOAP:** use `zeep`. Develop against staging. Never send test data to production endpoint.

### Denial Code Taxonomy
The AI layer's output must map to these structured codes — not free text. Key categories:

| Category | Coverage |
|----------|---------|
| ELIG | Eligibility failures (member not covered, wrong provider, etc.) |
| AUTH | Authorisation failures (invalid auth number, outside validity date, etc.) |
| BENX | Benefit limit failures (annual max reached, sublimit exceeded) |
| CLAI | Claim-level issues (duplicate, date inconsistencies, etc.) |
| CODE | Coding issues (invalid diagnosis, age/gender inconsistency, etc.) |
| DUPL | Duplicate claim/service |
| MNEC | Medical necessity (not clinically indicated, too frequent, alternative available) |
| NCOV | Not covered (diagnosis, pre-existing, service) |
| PRCE | Pricing issues (calculation discrepancy, bundling, wrong tariff) |
| TIME | Timing failures (submission expired, info not received in time) |
| SURC | Safety contraindications (drug-drug, drug-diagnosis, procedure-procedure) |

Full code list: ELIG-001/005/006/007, AUTH-001/003/004/005/006/007/008/009/010/011/012, BENX-002/005, CLAI-007/008/009/010/011/012/014/017/018, CODE-010/012/013/014/015, DUPL-001/002, MNEC-003/004/005/006, NCOV-001/002/003/025, PRCE-001/002/003/006/007/008/009/010/011, TIME-001/002/003, COPY-001, SURC-001 through SURC-008, WRNG-001.

---

## 7. Multi-Agent AI Architecture

### Pattern
Hybrid parallel/sequential. Independent agents run in parallel. Dependent agents run sequentially with full context from upstream agents. No agent does its own RAG retrieval — the orchestrator handles retrieval and passes criteria as structured context.

### Orchestration
LangGraph state machine. State object carries the full request and accumulates agent outputs. Error handling: degrade gracefully — if one agent fails, flag the gap, route to human review with partial briefing. Never create a dead request.

### The Five Agents

**Agent 1 — Code Intelligence** *(parallel)*
Validates ICD-10-CM codes, CPT/HCPCS codes, code pair logic, demographic consistency, contraindications (SURC codes), unbundling risk. LLM role: minimal — deterministic lookups for validation, LLM only for ambiguous code pair logic and generating clinical context summary for downstream agents.

**Agent 2 — Documentation Completeness** *(parallel)*
Assesses whether sufficient clinical documentation exists to evaluate medical necessity. Extracts structured clinical facts from free text and observations. Identifies missing elements. This is the hardest NLP task — Arabic-English bilingual clinical notes. Output includes `structured_clinical_facts` object used by Agent 3.

**Agent 3 — Clinical Reasoning** *(sequential, after 1+2)*
Receives validated codes, documentation assessment, and pre-retrieved clinical criteria. Assesses criterion by criterion whether evidence meets each requirement. Produces explicit criterion match assessment — not a holistic score. Confidence signal: HIGH / MEDIUM / LOW based on evidence completeness.

**Agent 4 — Coverage Application** *(sequential, after 3)*
Applies policy rules to the clinical finding. Line-level coverage decision per activity. Tariff validation. Benefit limit checks. Contract multiplier application. Minimal LLM — mostly deterministic rule application.

**Agent 5 — Decision Formation** *(sequential, after 4)*
Synthesises all agent outputs into the final structured decision. Selects primary denial codes. Generates reviewer briefing. Formats Shafafiya PriorAuthorization response XML. Determines routing: `reviewer_required` (Phase 1 always) or `auto_process` (Phase 2+).

### RAG Retrieval (between Agent 2 and Agent 3)
Orchestrator queries pgvector using validated codes as query terms. Returns relevant criteria from the clinical criteria library. Passed as structured context to Agent 3. Every retrieval query and result is logged — auditable and reproducible.

### Clinical Criteria Library (two-layer hierarchy)
- **Layer 1 (foundation):** DoH and DHA published clinical guidelines — authoritative, UAE-specific, covers high-volume procedures. Source: Shafafiya portal and doh.gov.ae.
- **Layer 2 (gap fill):** WHO and international clinical guidelines for procedures not covered by DoH/DHA — adapted and validated by medical advisor.
- **Layer 3 (pattern intelligence — activates at Phase 2):** Derived from design partner TPA's historical decisions. Not used as criteria — used as confidence signal and escalation flag.

Library maintenance: DoH publishes updates continuously (V2025.1 + rolling addenda). Must have a process for ingesting updates. Owned by medical advisor initially, clinical operations function at scale.

### Reviewer Briefing Hierarchy (what the reviewer sees)
1. Recommendation (Full Auth / Partial / Pending Info / Rejected) + primary rationale
2. Criteria assessment — criterion by criterion
3. Documentation gaps — specific missing elements
4. Coverage findings — line-level
5. Code flags — any validation issues

### Override Design
Two required fields: (1) structured reason category — dropdown with four options: insufficient clinical documentation / policy interpretation differs / clinical judgment differs from criteria / other. (2) Final decision. One optional field: free text note. No confidence scores shown to reviewer — show qualitative documentation quality signal instead (complete / partial / insufficient).

---

## 8. UAE Regulatory Context

### Data Residency (non-negotiable)
Federal Law No. 2 of 2019 (UAE ICT Health Law): all health data must be stored and processed on UAE-resident servers. 25-year retention. Every AI inference on patient/claims data must happen on UAE-resident infrastructure. Use Azure UAE North or AWS me-central-1. No offshore cloud for any PHI processing.

### CBUAE Law No. 6 of 2025
AI decisions must be explainable and auditable. Senior management of the TPA/insurer is personally liable for algorithmic errors. Every decision must output a structured rationale citing specific guidelines. Transition deadline for technology facilitators: September 2026.

### ADGM Data Protection Regulations 2021
GDPR-equivalent. All ADGM-incorporated entities processing personal data must register as data controllers. Data Processing Agreement required with each TPA client before pilot goes live.

### DHA PD-05-2025 (effective November 2025)
45-day adjudication mandate. 0.03%/day delay penalties. Electronic submissions only. Structured denial codes mandatory. Remittance advice posting within 45 days for first adjudication, 30 days for resubmissions.

### Shafafiya Integration Requirements
To connect to Shafafiya as a payer-side technology vendor: formal DoH vendor registration required. Submit application to DHA Health Informatics Department. Timeline: 4–12 weeks. Begin this process immediately after incorporation — runs in parallel with product development.

---

## 9. Target Client Profile

**Primary ICP:** Mid-tier UAE TPA processing 50K–300K claims/month, 5–20 medical reviewers, 18–25% denial rate, already on eClaimLink/Shafafiya. Examples: Nextcare, Mednet, NAS Neuron, Aafiya, Almadallah.

**Design partner agreement must include:** 3 years anonymised historical pre-auth decisions with outcomes (training data), access to internal pre-auth management system API, 90-day shadow mode period, paid pilot fee (minimum AED 50,000).

**Shadow mode:** Run AI in parallel with existing process for 6–8 weeks before go-live. AI makes decisions but does not act on them. Target: 75%+ agreement with reviewer decisions by Week 8 before going live.

---

## 10. Key Product Decisions (Locked)

| Decision | Choice | Reason |
|----------|--------|--------|
| Approach | Problem B (decision support) | No training data yet; supervised approach first |
| UI paradigm | Queue-centric not case-centric | Matches existing reviewer mental model |
| Partial approvals | Line-level per Shafafiya standard | Regulatory alignment, cleaner data model |
| Prescription pre-auth | Out of scope V1 | Different users, different timing, separate product surface |
| Criteria retrieval | External auditable RAG, not tool calls | CBUAE auditability requirement |
| Error handling | Graceful degradation, route to human | Clinical workflow must never produce dead requests |
| Confidence display | Qualitative (complete/partial/insufficient) not numeric | Clinical professionals do not trust percentage scores |
| Override flow | Two required fields + one optional | Enough signal for training without friction that undermines supervision |
