# ReClaim — Engineering Specification
> Active development reference. Read PRODUCT_BRIEF.md first for context. This document covers stack, data model, agent schemas, API design, integration architecture, and build sequence.

---

## 1. Tech Stack

| Layer | Technology | Notes |
|-------|-----------|-------|
| Backend API | Python 3.12 + FastAPI | Async, auto-docs, OAuth2 built-in |
| Database | PostgreSQL 16 + pgvector | Primary DB + vector store in one |
| ORM | SQLAlchemy 2.0 + Alembic | Async ORM, migrations |
| Validation | Pydantic V2 | All agent inputs/outputs, all API schemas |
| Task queue | Celery + Redis | Async AI inference jobs |
| AI orchestration | LangGraph | Agent state machine |
| LLM | Azure OpenAI GPT-4o (UAE North) | Data residency compliance |
| Embeddings | text-embedding-3-small via Azure OpenAI UAE North | Criteria library RAG |
| Vector DB | pgvector extension on PostgreSQL | Avoid separate vector DB — simpler, data-resident |
| Shafafiya connector | zeep (Python SOAP client) | WSDL at shafafiya.doh.gov.ae |
| Frontend | Next.js 14 App Router + TypeScript | Reviewer dashboard |
| UI components | Tailwind CSS + shadcn/ui | |
| Data fetching | TanStack Query | |
| Charts | Recharts | Analytics panel |
| Infrastructure | Azure Container Apps (backend) + Azure Static Web Apps (frontend) | UAE North region only |
| Storage | Azure Blob Storage UAE North | PHI documents — encrypted at rest |
| Secrets | Azure Key Vault | UAE-resident key management |
| Monitoring | Azure Monitor + Application Insights | Structured logging, agent trace logging |
| CI/CD | GitHub Actions | |
| Testing | pytest (backend) + Playwright (E2E) | |
| Local dev | Docker Compose | All services containerised |

**Critical infrastructure rule:** Every service, storage account, and compute resource must be deployed to Azure UAE North (`uaenorth`). No exceptions for any workload that touches PHI. Enforce via Azure Policy at subscription level.

---

## 2. Repository Structure

```
reclaim/
├── backend/
│   ├── app/
│   │   ├── api/          # FastAPI routers
│   │   ├── agents/       # LangGraph agent definitions
│   │   ├── core/         # Config, auth, middleware
│   │   ├── db/           # SQLAlchemy models, migrations
│   │   ├── intake/       # Adapter layer (Shafafiya, form, TPA API)
│   │   ├── eligibility/  # Rules engine
│   │   ├── criteria/     # Clinical criteria library + RAG
│   │   ├── services/     # Business logic
│   │   └── shafafiya/    # Shafafiya connector service
│   ├── tests/
│   └── alembic/
├── frontend/
│   ├── app/              # Next.js App Router
│   ├── components/
│   └── lib/
├── infra/                # Bicep/Terraform for Azure
├── docs/
│   ├── PRODUCT_BRIEF.md
│   └── ENGINEERING_SPEC.md
└── docker-compose.yml
```

---

## 3. Data Model

### Design Principles
- Shafafiya entity names used internally — no translation layer needed at integration time
- Audit log is append-only — never UPDATE, only INSERT
- Every AI decision is a versioned entity — supports re-assessment without losing history
- Multi-tenant from day one — every table includes `tenant_id` (the TPA/insurer client)
- All timestamps in UTC, stored as `timestamptz`

### Core Entities

#### `tenants`
The TPA or insurer client. Top-level isolation boundary.
```
id, name, license_id (Shafafiya SenderID/ReceiverID), type (TPA|insurer),
emirate (dubai|abu_dhabi), active, created_at
```

#### `persons`
The insured member. Maps to Shafafiya Person entity.
```
id, tenant_id, member_id (insurance card number — exactly as printed),
emirates_id, unified_id, first_name, last_name, birth_date, gender,
nationality, created_at, updated_at
```
Index on `(tenant_id, member_id)` and `(emirates_id)`.

#### `policies`
The insurance contract. Maps to Shafafiya Financing/Contract entity.
```
id, tenant_id, person_id, insurer_id, package_name, product_type (basic|enhanced|vip),
start_date, expiry_date, renewal_date, gross_premium, policy_holder_id,
status (active|expired|cancelled), created_at
```

#### `benefit_schedules`
The coverage rules per policy product. Populated from insurer contract data.
```
id, tenant_id, insurer_id, product_type, activity_code, activity_type,
covered (bool), annual_limit_aed, visit_limit, waiting_period_days,
requires_preauth (bool), mandatory_tariff_rate, contract_multiplier,
effective_date, expiry_date
```

#### `providers`
Healthcare facility or clinician. Maps to Shafafiya Provider entity.
```
id, tenant_id, facility_id (Shafafiya license), facility_name,
facility_type, emirate, network_status (in_network|out_of_network),
jawda_certified (bool), jawda_grade, active, created_at
```

#### `clinicians`
Individual clinicians attached to providers.
```
id, tenant_id, provider_id, clinician_id (DHA/DoH license number),
name, specialty_code, specialty_name, active
```

#### `prior_requests`
The core transaction entity. Maps to Shafafiya PriorRequest/Authorization.
```
id, tenant_id, shafafiya_authorization_id (globally unique per standard),
sender_id, receiver_id, member_id (FK persons), policy_id (FK policies),
provider_id (FK providers), payer_id,
transaction_date, date_ordered, disposition_flag,
authorization_type (authorization|prescription|cancellation),
encounter_type (int 1-7), encounter_facility_id,
status (received|processing|pending_info|approved|partial|rejected|cancelled),
resubmission_type (null|correction|complaint),
parent_request_id (FK self — for complaint/correction chains),
source_channel (shafafiya|web_form|tpa_api),
raw_xml (text — original Shafafiya XML, nullable for non-Shafafiya sources),
created_at, updated_at
```
Index on `(tenant_id, status)`, `(shafafiya_authorization_id)`, `(member_id)`.

#### `diagnoses`
Diagnosis codes attached to a prior request. One-to-many.
```
id, prior_request_id, type (principal|secondary|admitting),
code (ICD-10-CM), code_description, dxinfo_type, dxinfo_code,
present_on_admission
```

#### `activities`
The procedure/service lines within a prior request. One-to-many.
```
id, prior_request_id, activity_line_id (Shafafiya Activity.ID),
activity_type (int: 1=drug generic, 3=CPT, 4=HCPCS, 5=dental, 8=service),
code, code_description, start_date, quantity, net_amount_aed,
clinician_id (FK clinicians), ordering_clinician_id,
prior_authorization_id (the link to authorisation — bridge to ClaimIQ),
decision (null|approved|denied|partial),
approved_amount_aed, denial_code, patient_share_aed,
created_at
```

#### `observations`
Structured clinical data attached to an activity. Shafafiya Observation entity.
```
id, activity_id, type, code, value, value_type
```

#### `attachments`
Clinical documents attached to a request.
```
id, prior_request_id, activity_id (nullable — can be request-level),
file_name, content_type, blob_url (Azure Blob UAE North),
file_size_bytes, extracted_text (nullable — from OCR),
extraction_status (pending|complete|failed),
created_at
```

#### `clinical_submissions`
Parsed and structured clinical evidence. Separate from the raw request.
```
id, prior_request_id,
raw_notes_text (combined extracted text from all attachments + free text),
chief_complaint, symptom_duration_days,
treatments_attempted (jsonb array),
relevant_comorbidities (jsonb array),
investigation_results (jsonb array),
functional_status, contraindications_noted (jsonb array),
extraction_model_version, extracted_at
```

#### `ai_assessments`
Versioned AI assessment output. Multiple assessments per request possible (re-runs after new documentation).
```
id, prior_request_id, assessment_version (int, increments on re-run),
orchestration_run_id (LangGraph run ID for trace lookup),
code_agent_output (jsonb), documentation_agent_output (jsonb),
clinical_agent_output (jsonb), coverage_agent_output (jsonb),
decision_agent_output (jsonb),
retrieved_criteria_ids (array of criteria IDs used),
overall_recommendation (full_auth|partial_auth|pending_info|rejected),
confidence_signal (high|medium|low),
routing_decision (reviewer_required|auto_process),
routing_reason,
total_latency_ms, created_at
```
Append-only. Never update.

#### `criteria_assessments`
Line-level criterion match results from the Clinical Reasoning agent.
```
id, ai_assessment_id, criterion_id (FK clinical_criteria),
criterion_text, evidence_found (bool), evidence_description,
evidence_strength (explicit|inferred|absent),
applicable_denial_code
```

#### `reviewer_decisions`
The human act of reviewing and deciding. Immutable once recorded.
```
id, prior_request_id, ai_assessment_id (which assessment was shown),
reviewer_id (FK users), reviewed_at,
decision (full_auth|partial_auth|pending_info|rejected),
agreed_with_ai (bool),
override_reason_category (null|insufficient_documentation|policy_interpretation|clinical_judgment|other),
override_note (text, optional),
time_to_decision_seconds
```
Append-only. Never update. This is your primary training data entity.

#### `authorisation_records`
Generated when a decision is approve (full or partial). The bridge to ClaimIQ.
```
id, tenant_id, prior_request_id, reviewer_decision_id,
authorisation_number (globally unique, format eAuth_XXXXX),
authorisation_status (active|expired|used|cancelled),
approved_activities (jsonb — list of approved activity IDs with amounts),
total_approved_amount_aed, patient_share_aed,
valid_from, valid_to (expiry — typically 60 days per standard),
issuing_reviewer_id, created_at, updated_at
```
Index on `(authorisation_number)` — ClaimIQ queries this constantly.

#### `information_requests`
When decision is `pending_info` — structured request for additional documentation.
```
id, prior_request_id, ai_assessment_id,
missing_elements (jsonb array — specific items required),
denial_code (AUTH-012),
sent_to_provider_at, response_received_at, response_prior_request_id
```

#### `audit_logs`
Immutable audit trail. CBUAE 2025 compliance foundation.
```
id, tenant_id, prior_request_id (nullable),
event_type (request_received|eligibility_checked|ai_assessed|reviewer_decided|
             authorisation_issued|response_sent|override_recorded|...),
actor_type (system|ai_agent|reviewer|admin),
actor_id, event_data (jsonb — full structured payload),
agent_name (if actor_type=ai_agent),
data_sources_used (jsonb array),
criteria_cited (jsonb array),
occurred_at (timestamptz)
```
Append-only. No UPDATE or DELETE ever. This table satisfies DHIC inspection requirements.

#### `clinical_criteria`
The UAE clinical criteria library stored as vector-searchable documents.
```
id, source_layer (doh|dha|who|international),
source_document, source_section, source_version, effective_date,
procedure_codes (array — CPT/HCPCS codes this criterion applies to),
diagnosis_codes (array — ICD-10 codes this criterion applies to),
criterion_text (full text of the criterion),
criterion_type (indication|contraindication|prerequisite|documentation_required),
embedding (vector 1536 — text-embedding-3-small),
active (bool), created_at, last_updated_at
```

#### `users`
TPA/insurer staff using the platform.
```
id, tenant_id, email, name, role (reviewer|admin|super_admin),
medical_license_number (nullable — for reviewer role),
active, last_login_at, created_at
```

#### `reviewer_queue`
Operational queue state. Not an audit record — a working state table.
```
id, tenant_id, prior_request_id, ai_assessment_id,
assigned_reviewer_id (nullable), priority (urgent|standard|low),
queue_status (pending|in_review|completed|escalated),
entered_queue_at, assigned_at, completed_at,
sla_deadline (timestamptz — based on DHA/DoH mandate),
is_complaint (bool — flags complaint PriorRequests for visual differentiation)
```

---

## 4. Shafafiya Connector Service

Runs as an independent background service (separate Celery worker, not embedded in FastAPI). Has different operational characteristics — continuous, polling-based, batch processing.

### Polling Loop (Prior Auth transactions)
```
every N seconds:
  1. CheckForNewPriorAuthorizationTransactions(login, pwd, SenderID)
     → returns 0 (new available) or 2 (nothing new)
  2. if 0: GetNewPriorAuthorizationTransactions(login, pwd, SenderID)
     → returns list of FileID + metadata
  3. for each FileID:
     a. DownloadTransactionFile(login, pwd, FileID)
     b. Parse XML → PriorRequestInternal object
     c. Write to prior_requests table (status=received)
     d. Enqueue AI processing job in Celery
     e. SetTransactionDownloaded(login, pwd, FileID)
```

### Polling Intervals
- Prescription type requests: poll every 30 seconds (1-minute auto-approval timeout per business rules)
- Standard authorization requests: poll every 2 minutes
- Use separate polling loops per transaction type

### Upload Loop (PriorAuthorization responses)
When a reviewer decision is recorded, the Decision Formation Agent produces Shafafiya-format XML. The connector uploads it:
```
UploadTransaction(login, pwd, fileContent=xml_bytes, fileName=auth_response_filename)
→ returns TransactionID on success
→ log TransactionID to audit_logs
```

### Error Handling
- Return code -1 (login failed): alert + stop polling, requires manual intervention
- Return code -2 (validation failed): log error XML, flag request for manual review
- Return code -4 (unexpected error): retry with exponential backoff, max 3 retries, then escalate
- Return code 1 (success with warnings): process normally, log warnings to audit_logs
- Network timeout: retry with backoff, never drop a transaction silently

### Web Services Returned Value Codes
```
0  = success
1  = success with warnings (log, continue)
2  = no new prior auth transactions (normal — do nothing)
-1 = login failed (stop, alert)
-2 = validation failed with errors (log error report)
-3 = invalid input parameter (bug — fix and redeploy)
-4 = unexpected error (retry with backoff)
```

---

## 5. Intake Normalisation Layer

### Adapter Pattern
All adapters produce `PriorRequestInternal` — a Pydantic model that mirrors the Shafafiya schema with additional ReClaim fields. The pipeline downstream never knows which adapter was used.

### Adapters to Build (phased)
1. `ShafafiyaXMLAdapter` — parses PriorRequest XML, validates against schema, maps to internal model. **Build first.**
2. `WebFormAdapter` — receives structured JSON from the submission form, maps to internal model. **Build for pilot.**
3. `TPAApiAdapter` — receives TPA-internal format (varies per client), configurable field mapping. **Build at pilot time for specific TPA.**

### Document Processing Sub-component
On attachment receipt:
1. Store base64-decoded PDF to Azure Blob (UAE North), generate secure URL
2. Enqueue text extraction job (Azure Document Intelligence or pdfplumber for text PDFs, Azure OCR for scanned)
3. On extraction complete: update `attachments.extracted_text`, trigger re-assessment if request already in queue
4. Link extracted text to `clinical_submissions.raw_notes_text`

---

## 6. LangGraph Agent Orchestration

### State Object
```python
PriorAuthState:
  request: PriorRequestInternal
  clinical_submission: ClinicalSubmission
  eligibility_result: EligibilityResult
  code_output: CodeIntelligenceOutput        # from Agent 1
  doc_output: DocumentationOutput            # from Agent 2
  retrieved_criteria: list[ClinicalCriterion] # RAG retrieval node
  clinical_output: ClinicalReasoningOutput   # from Agent 3
  coverage_output: CoverageApplicationOutput # from Agent 4
  decision_output: DecisionFormationOutput   # from Agent 5
  errors: list[AgentError]
  status: processing|complete|failed|escalated
```

### Graph Topology
```
START
  │
  ├──[parallel]──► code_validation_node (Agent 1)
  ├──[parallel]──► documentation_node (Agent 2)
  │
  [join_node] ──► criteria_retrieval_node (RAG — not an agent, no LLM)
                   │
                   ▼
              clinical_reasoning_node (Agent 3)
                   │
                   ▼
              coverage_application_node (Agent 4)
                   │
                   ▼
              decision_formation_node (Agent 5)
                   │
                   ▼
              [conditional_edge]
                   ├── routing=auto_process ──► output_node ──► END
                   └── routing=reviewer_required ──► queue_node ──► END
```

**Phase 1:** conditional edge always routes to `queue_node`. Auto-process gate opens in Phase 2.

### Agent Output Schemas (Pydantic V2 — strict validation on all)

**CodeIntelligenceOutput:**
```
codes_valid: bool
validation_findings: list[CodeFinding]
demographic_flags: list[str]
contraindication_flags: list[ContraindicationFlag]
unbundling_risk: bool
primary_clinical_context: str
applicable_denial_codes: list[str]
```

**DocumentationOutput:**
```
documentation_sufficient: bool
quality_signal: complete|partial|insufficient  # NOT a number
present_elements: list[str]
missing_elements: list[MissingElement]
structured_clinical_facts: ClinicalFacts
applicable_denial_codes: list[str]
```

**ClinicalReasoningOutput:**
```
medical_necessity_finding: supported|partial|unsupported|insufficient_evidence
criteria_assessment: list[CriterionAssessment]  # one per criterion, explicit match
clinical_summary: str
key_evidence_found: list[str]
key_evidence_missing: list[str]
confidence_signal: high|medium|low
applicable_denial_codes: list[str]
```

**CoverageApplicationOutput:**
```
coverage_findings: list[ActivityCoverageResult]  # line-level
total_approvable_amount: Decimal
benefit_limit_flags: list[BenefitLimitFlag]
waiting_period_flags: list[WaitingPeriodFlag]
tariff_discrepancies: list[TariffDiscrepancy]
overall_coverage_result: full|partial|not_covered
applicable_denial_codes: list[str]
```

**DecisionFormationOutput:**
```
recommendation: full_auth|partial_auth|pending_info|rejected
activity_decisions: list[ActivityDecision]
primary_denial_codes: list[str]
reviewer_briefing: ReviewerBriefing
shafafiya_response_xml: str
routing_decision: reviewer_required|auto_process
routing_reason: str
```

### Observability
Every agent execution logged to `audit_logs` with: agent name, input hash, output, latency, token count, model version, retrieval query + results (for Agent 3). Use LangSmith or Azure Monitor structured logging. Every decision must be fully replayable from logs.

---

## 7. Eligibility Rules Engine

Pure Python. No LLM. All checks return `EligibilityCheckResult(passed: bool, denial_code: str | None, reason: str)`.

### Checks (execute in order, fail fast)
1. **EmiratesID format** — regex `784-\d{4}-\d{7}-\d`
2. **Member active** — call `GetPersonInsuranceHistory(emiratesID)` → check PolicyExpiryDate ≥ requested service date
3. **Policy coverage** — lookup `benefit_schedules` for each requested activity code
4. **Procedure requires pre-auth** — lookup `benefit_schedules.requires_preauth`
5. **Waiting period** — lookup `benefit_schedules.waiting_period_days` vs policy start date
6. **Benefit limits** — lookup prior utilisation vs annual/visit limits
7. **Provider network** — lookup `providers.network_status` for the requesting facility
8. **Duplicate detection** — check `prior_requests` for same member + same activity + overlapping dates

All eight checks deterministic. Results stored in eligibility layer of audit log before AI layer is invoked.

---

## 8. API Design

### Authentication
JWT bearer tokens. Two roles: `reviewer`, `admin`. Super admin managed separately.

### Core Endpoints (FastAPI)

**Prior Auth**
```
POST   /api/v1/prior-auth/submit          # Web form submission (pilot)
GET    /api/v1/prior-auth/queue           # Reviewer queue with filters
GET    /api/v1/prior-auth/{id}            # Full case detail
POST   /api/v1/prior-auth/{id}/decide     # Reviewer decision
POST   /api/v1/prior-auth/{id}/request-info  # Request additional information
GET    /api/v1/prior-auth/{id}/audit      # Audit trail for a request
```

**Authorisations**
```
GET    /api/v1/authorisations/{auth_number}  # Lookup by auth number (ClaimIQ queries this)
GET    /api/v1/authorisations              # List with filters
```

**Analytics**
```
GET    /api/v1/analytics/dashboard         # Summary stats for the reviewer dashboard
GET    /api/v1/analytics/denial-patterns   # Denial code distribution
GET    /api/v1/analytics/ai-accuracy       # Agreement rate, override categories
```

**Admin**
```
POST   /api/v1/admin/tenants               # Onboard new TPA client
PUT    /api/v1/admin/benefit-schedules     # Update insurer benefit schedules
POST   /api/v1/admin/criteria              # Add/update clinical criteria library
GET    /api/v1/admin/shafafiya/status      # Connector health
```

### Async Pattern
AI processing is async. `POST /prior-auth/submit` returns immediately with `{id, status: "processing"}`. Frontend polls `GET /prior-auth/{id}` or uses WebSocket subscription to receive status update when AI assessment is complete.

---

## 9. Frontend — Reviewer Dashboard

### Key Screens

**Queue View (home screen)**
- Status tabs: All | Pending Review | Requires Follow Up | Approved | Rejected (mirror OIC/ClaimGlide pattern — familiar to UAE TPA staff)
- Table columns: Patient, Payer, Procedure, Diagnosis, Submitted, AI Recommendation, Documentation Quality, SLA deadline, Complaint flag
- Complaint requests visually differentiated (amber highlight)
- Sorting: SLA deadline ascending by default (most urgent first)
- Real-time updates via polling or WebSocket

**Decision View (per request)**
- Left panel: request details — member info, policy summary, diagnosis codes, procedure codes, encounter type, clinician, requesting facility
- Right panel: AI briefing — recommendation at top, criteria assessment criterion-by-criterion, documentation gaps, coverage findings, code flags
- Pre-auth link panel: if a PriorAuthorization record exists for this member + procedure, surface it automatically in a sidebar. Do not require manual lookup.
- Actions: Approve / Partial Approve / Request Info / Deny
- Override flow: if reviewer's decision differs from AI recommendation — trigger override modal with two required fields (reason category dropdown + decision) and optional note

**Analytics Panel**
- Today's stats: total requests, auto-approved (Phase 2), reviewer-decided, avg processing time, queue depth
- Trend charts: 7-day denial rate, auto-approval rate, TAT
- These numbers are what you put in front of the CFO at review meetings

---

## 10. Build Sequence — 16 Weeks to Pilot-Ready

### Weeks 1–2: Foundation
- Repo setup (monorepo structure above)
- Docker Compose — PostgreSQL + Redis + FastAPI skeleton + Next.js skeleton
- Database schema — all tables above, Alembic migrations
- JWT auth — two roles, middleware
- Azure UAE North environment — resource group, Container Apps, Blob Storage, Key Vault
- CI/CD — GitHub Actions, build + test pipeline

### Weeks 3–4: Intake + Eligibility
- `ShafafiyaXMLAdapter` — parse PriorRequest XML to `PriorRequestInternal`
- `WebFormAdapter` — form submission → internal model
- Eligibility rules engine — all 8 checks, Shafafiya `GetPersonInsuranceHistory` integration
- Seed data — 30 synthetic members, 3 policy types, 20 pre-auth scenarios

### Weeks 5–6: Clinical Criteria Library
- DoH guideline ingestion — download, chunk, embed, store in pgvector
- WHO gap-fill layer — ingest priority procedures not covered by DoH
- RAG retrieval node — query by validated codes, return structured criterion objects
- Evaluate retrieval quality — top-20 procedure types by UAE TPA volume

### Weeks 7–9: Agent Implementation
- LangGraph state machine scaffold
- Agent 1: Code Intelligence
- Agent 2: Documentation Completeness (hardest — bilingual NLP)
- Agent 3: Clinical Reasoning
- Agent 4: Coverage Application
- Agent 5: Decision Formation
- Pydantic V2 output schemas, strict validation on all outputs
- Agent observability logging to Azure Monitor

### Weeks 10–11: Reviewer UI
- Queue view — status tabs, table, SLA countdown
- Decision view — split panel, AI briefing, pre-auth link sidebar
- Override modal — two required fields + optional note
- Analytics panel — basic stats

### Weeks 12–13: Shafafiya Connector
- `zeep` SOAP client setup against staging endpoint
- Polling loop — CheckForNew → GetNew → Download → Parse → Queue
- Upload loop — Decision → XML generation → UploadTransaction
- Error handling for all return codes
- Transaction reconciliation

### Weeks 14–15: Integration Testing + Shadow Mode Setup
- End-to-end test with synthetic data against Shafafiya staging
- Shadow mode architecture — AI runs, decisions logged but not acted on
- KPI logging — agreement rate, processing time, queue depth
- Audit trail verification — CBUAE compliance check

### Week 16: Pilot Readiness
- Security review — penetration test, data residency audit
- DPA template finalised with UAE healthcare lawyer
- Performance testing — target: AI assessment complete in <15 seconds for 95th percentile
- Runbook — deployment, monitoring, escalation procedures
- Demo script — 15-minute TPA CMO demo with realistic synthetic data

---

## 11. Key Technical Constraints

| Constraint | Rule |
|-----------|------|
| Data residency | All PHI processing on Azure UAE North. Enforced via Azure Policy. |
| Audit log | Append-only. No UPDATE or DELETE on `audit_logs` or `reviewer_decisions`. |
| Agent confidence | Never expose a numeric confidence score to reviewers. Qualitative only. |
| Denial codes | Every AI output that recommends non-approval must include at least one denial code from the taxonomy. No free-text-only denials. |
| Shafafiya auth number format | Must be `eAuth_XXXX` — validated on every reference |
| EmiratesID | Mandatory on all requests from 2013 onwards. Validate format before eligibility check. |
| Member ID | Must match insurance card exactly — no normalisation, no reformatting |
| Prescription pre-auth | Out of scope V1. Reject prescription-type PriorRequests with a clear error, do not process. |
| LLM for eligibility | Forbidden. Eligibility layer is deterministic rules only. |
| Test vs production | Never mix. DispositionFlag=TEST on all staging transactions. |
