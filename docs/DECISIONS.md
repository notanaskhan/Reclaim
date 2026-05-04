# ReClaim — Build Decisions

A concise running ledger of architectural decisions, file changes, module state,
and open work for the ReClaim prior-auth reviewer system.

---

## Decisions made

### Stack & runtime
- **Backend**: FastAPI + Postgres 16 (pgvector) + SQLAlchemy 2 (async) + Alembic + Celery + Redis. Deployed via Docker Compose locally.
- **Frontend**: Next.js 14 App Router + TypeScript + Tailwind + shadcn/ui + TanStack Query.
- **LLM provider**: Default to standard **OpenAI (`ChatOpenAI`)** in dev/demo. Production path stays on `AzureChatOpenAI`, gated by `USE_AZURE_OPENAI=true`. No code changes needed to switch.
- **Embeddings**: `text-embedding-3-small`.

### Pipeline architecture
- **LangGraph state machine** with four parallel agents (code, documentation, coverage, compliance) → join → decision agent.
- Agent nodes return **deltas only** (`{"code_output": ...}`), never spread state — required to avoid `INVALID_CONCURRENT_GRAPH_UPDATE` from concurrent writes to shared keys.
- Pydantic outputs serialised with `model_dump(mode="json")` so `Decimal` survives Postgres JSONB writes.
- **Deterministic-first** agents with LLM enrichment; pipeline degrades gracefully when LLM quota fails.

### Async + Celery
- FastAPI keeps a long-lived `engine` + `AsyncSessionLocal` (pool reuse).
- Celery tasks use `task_db_session()` — a one-shot `create_async_engine` inside each task's `asyncio.run()`. Disposed on exit. This kills the "Future attached to a different loop" class of asyncpg bugs from prefork workers.

### Eligibility
- `EligibilityEngine.run()` accepts `exclude_prior_request_id` so the duplicate-detection window does not match the row that's currently being processed against itself.
- Eligibility-rejected cases now still enter the reviewer queue (`queue_status='completed'`, `prior_request.status='rejected'`) so reviewers can see and challenge them.

### Reviewer UI / decision flow
- **No more shared OverrideModal.** Each of the four decisions opens its own form in a right-side drawer.
  - **Approve** — read-only activities table, validity-days input (default 60), internal note.
  - **Partial** — per-activity table prefilled from AI's `coverage_findings`, approve/deny toggle, denial-code dropdown grouped by Shafafiya category, ≥1 denied line required.
  - **Request Info** — chip multiselect of 11 standard missing-element categories prefilled from `documentation_gaps`, custom additions, message to provider. Calls `POST /request-info`.
  - **Deny** — AI-suggested code chips + grouped combobox over the full taxonomy, required ≥10-char clinical rationale.
- AI-comparison strip + inline override-reason block render only when reviewer disagrees with AI.
- Audit Trail tab on the case page renders backend audit log as a vertical pipeline timeline (mirrors landing page "How It Works" visuals); auto-polls while case is `received`/`processing`.

### Backend payload shape (`POST /prior-auth/{id}/decide`)
- `DecideRequest` extended with: `activity_decisions[]`, `validity_days`, `internal_note`, `denial_code`, `clinical_rationale`.
- Server-side `model_validator` enforces:
  - `rejected` → `denial_code` + `clinical_rationale` required.
  - `partial_auth` → ≥1 denied line; every denied line has a `denial_code`.
  - `agreed_with_ai=false` → `override_reason_category` required.
- `process_reviewer_decision` drives `AuthorisationRecord` and per-row `Activity.decision`/`approved_amount_aed`/`denial_code` from reviewer-supplied per-line decisions; falls back to AI/defaults if missing.

### Routing/safety
- `GET /api/v1/prior-auth/denial-codes` declared **above** `GET /{prior_request_id}` so FastAPI doesn't greedy-match `denial-codes` as a UUID.
- Web-form submission no longer eagerly creates a `ReviewerQueue` row; the agent pipeline's `queue_node` is the sole writer (avoids unique-constraint conflicts).

---

## Files changed (recent session)

### Backend
- `backend/app/api/prior_auth.py` — extended `DecideRequest` (+ `ActivityLineDecision`, `model_validator`), added `GET /denial-codes`, removed eager `ReviewerQueue` creation, fixed `reviewer_briefing` mapping.
- `backend/app/services/decision.py` — accepts new fields; per-line approval/denial drives auth record + Activity rows; `validity_days` controls `valid_to`.
- `backend/app/eligibility/engine.py` — `exclude_prior_request_id` parameter on `run()`.
- `backend/app/tasks/processing.py` — uses `task_db_session()`; passes exclusion id to eligibility; eligibility-failed cases now create a `ReviewerQueue` row with `queue_status='completed'`.
- `backend/app/core/database.py` — split into FastAPI `engine`/`AsyncSessionLocal` (pooled) + per-task `task_db_session()` (one-shot engine per task loop).
- `backend/app/agents/graph.py` + `backend/app/agents/nodes.py` — all node returns are now deltas; `model_dump(mode="json")` for serialisation.
- `backend/app/core/logging.py` — `structlog.stdlib.LoggerFactory()`.

### Frontend
- `frontend/src/components/prior-auth/DecisionDrawer.tsx` — **new**, right-side drawer shell + `OverrideBlock` + `useOverrideRequired` hook.
- `frontend/src/components/prior-auth/ApprovalForm.tsx` — **new**.
- `frontend/src/components/prior-auth/PartialApprovalForm.tsx` — **new**.
- `frontend/src/components/prior-auth/RequestInfoForm.tsx` — **new**.
- `frontend/src/components/prior-auth/DenialForm.tsx` — **new**.
- `frontend/src/components/prior-auth/AuditTrailPanel.tsx` — **new**, vertical pipeline UI for audit logs.
- `frontend/src/components/prior-auth/DecisionActions.tsx` — rewritten; every button opens its own drawer; takes `detail` + `aiAssessment` props.
- `frontend/src/components/prior-auth/AIBriefingPanel.tsx` — defensive rendering when `reviewer_briefing` is null.
- `frontend/src/components/prior-auth/OverrideModal.tsx` — **deleted**.
- `frontend/src/app/(app)/queue/[id]/page.tsx` — tab switcher (AI Briefing | Audit Trail), polling for in-flight cases, graceful empty/rejected states.
- `frontend/src/lib/types.ts` — added `ActivityLineDecision`, `DenialCode`, `AuditEntry`, `AuditTrail`; extended `SubmitDecisionPayload`.
- `frontend/src/lib/api.ts` — `getAudit()` returns `AuditTrail`; new `getDenialCodes()`.
- `frontend/src/app/globals.css` — `drawer-slide-in` keyframe.

---

## Current state by module

| Module | State |
| --- | --- |
| Auth & login | Working. JWT, bcrypt 4.0.1 pinned, reviewer seed user. |
| Submission (manual form + XML upload) | Working. XML parse → preview → submit. No eager queue insert. |
| Eligibility engine | Working. Self-duplicate fix in place; ineligible cases visible in queue. |
| LangGraph pipeline | Working end-to-end on real OpenAI. Deterministic fallbacks on LLM failure. Decimal-safe JSONB writes. |
| Celery worker | Working. Per-task DB engine; no event-loop bleed. |
| Reviewer queue list | Working. Includes ineligible/rejected cases. |
| Case detail (left) | Working. Member, policy, provider, diagnoses, activities. |
| AI Briefing (right tab) | Working. Defensive against missing briefing. |
| Audit Trail (right tab) | Working. Live polling, timeline view, failure highlighting. |
| Reviewer decision flow | **Newly redesigned.** Four decision-specific drawers, server-validated payload, denial taxonomy live. Not yet exercised end-to-end on a real case. |
| Analytics | Working baseline; not part of this session. |
| Shafafiya outbound | Stubbed; `shafafiya_uploaded` / `shafafiya_upload_skipped` events emit but no live SOAP delivery. |

---

## Open issues

- **End-to-end smoke of the new drawers** has not been run on a real case yet (backend deployed, frontend built; only `denial-codes` endpoint smoke-tested).
- `process_reviewer_decision` stuffs `clinical_rationale`, `internal_note`, and `denial_code` into `override_note` as tagged lines. A small migration to first-class columns on `ReviewerDecision` would make these reportable; deferred deliberately.
- AI-suggested missing-element prefill in `RequestInfoForm` uses a substring match on the standard category keys. Good for demo; not robust to vocabulary drift from the AI.
- `RequestInfoForm` defaults every line to `denial_code: 'AUTH-012'`. Acceptable, but a per-element mapping would be more precise.
- Two stale Next dev terminals exist; only one process owns port 3004. Cosmetic.
- Frontend bundle still ships the old `slide-in-from-right` import attempt was removed; verify no dependency on `tw-animate-css` runtime.
- Shafafiya outbound delivery is still stubbed.

---

## Next steps

1. **End-to-end test the new decision drawers** against a real submitted case for each of the four flows (Approve / Partial / Request Info / Deny). Verify `AuthorisationRecord`, `Activity` rows, `audit_logs`, and `information_requests` rows are written correctly.
2. Wire **denial-code search/filter** into the combobox (currently uses native `<select>`); 63-code list is workable but not great UX.
3. Replace `override_note` tagged-string storage with first-class columns on `ReviewerDecision` (`clinical_rationale`, `denial_code`, `validity_days`, `internal_note`) — single Alembic migration.
4. Persist `RequestInfoForm` deadline (currently not submitted; add to `RequestInfoPayload` and `InformationRequest` model).
5. **Light up Shafafiya outbound** so approved/denied cases emit a real ResultOfPriorAuthorization XML on confirmation.
6. Add a **reviewer "in-review" lock** on the queue row when a case is opened, so two reviewers don't race on the same case.
7. Tighten the `RequestInfoForm` prefill to a curated AI-element → standard-category map (replace substring matching).
8. Use `docs/ALIGNMENT.md`, `npm run openapi:check`, `NEXT_PUBLIC_API_STRICT=true`, and Playwright smoke in release QA; align `GET /prior-auth/{id}` with `PriorAuthDetail` (response_model or field parity).
