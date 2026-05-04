# Backend–frontend alignment matrix

Manual QA companion to automation (`npm run openapi:check`, Zod in `parseApi.ts`, `pytest backend/tests/test_prior_auth_api.py`, `npm run e2e`). Update this file when behaviour or API contracts change.

| Area | Backend source | Frontend surface | Invariant |
|------|----------------|------------------|-----------|
| Case lifecycle | `PriorRequest.status`, `ReviewerQueue` | `frontend/src/app/(app)/queue/[id]/page.tsx` | Decision bar only when `status in (received, processing)` and `latest_assessment` exists |
| Queue list | `GET /prior-auth/queue` → `QueueItem` (now exposes `member_id`, `payer_name`, `primary_diagnosis_description`, `primary_procedure_description`) | `QueueTable.tsx`, `PriorAuthListItem` in `types.ts` | Row click → `/queue/{id}`; all list strings tolerate null fallbacks; `SlaDisplay` accepts `string \| null` |
| Case detail | `GET /prior-auth/{id}` → `PriorRequestDetailResponse` (Pydantic) | `CaseDetailPanel.tsx`, `PriorAuthDetail` in `types.ts` | Detail returns numeric `net_amount_aed`/`approved_amount_aed`; `is_complaint` and `sla_deadline` come from `ReviewerQueue`; UI hides empty member/policy/provider gracefully |
| AI briefing | `latest_assessment.reviewer_briefing` nullable | `AIBriefingPanel.tsx` | Must tolerate null briefing and partial nested arrays |
| Audit | `GET /prior-auth/{id}/audit` | `AuditTrailPanel.tsx` | Every `event_type` from backend should map to a stage or fall through gracefully |
| Decisions | `POST …/decide` `DecideRequest`, `decision.py` | `DecisionActions.tsx`, four drawer forms | Payload rules: partial needs ≥1 denied line + denial per denied row; reject needs code + rationale; disagree needs `override_reason_category` |
| Request info | `POST …/request-info` → `RequestInfoPayload(missing_elements: list[MissingElementItem])` | `RequestInfoForm.tsx` | `missing_elements[].element` required; `importance` ∈ {required,recommended}; `denial_code` optional; backend stamps `AUTH-012` server-side |
| Denial taxonomy | `GET /prior-auth/denial-codes` | `PartialApprovalForm.tsx`, `DenialForm.tsx` | Dropdown source is server list; static route registered before `/{id}` |
| Auth | `POST /auth/login` → `LoginResponse(access_token,user_id,name,role,tenant_id)` | `app/login/page.tsx`, `lib/auth.ts` | Login uses typed `authApi.login`; full session persisted via `persistSession` (token + user metadata) |

## Contract artifacts

- Snapshot: `contracts/openapi.json` (regenerate via `npm run openapi:sync` in `frontend/` or `scripts/openapi_sync.sh` from repo root).
- Generated TS: `frontend/src/lib/openapi/schema.ts`.
- Runtime guard: `NEXT_PUBLIC_API_STRICT=true` enables throwing Zod failures in `frontend/src/lib/parseApi.ts`.

## How to run checks locally

1. Backend up: `docker compose up -d backend` (or local uvicorn).
2. `cd frontend && npm ci && npm run openapi:check` — fails on uncommitted drift.
3. `docker compose exec backend pytest backend/tests/test_prior_auth_api.py -q`
4. Frontend + backend running: `cd frontend && npm run e2e:install && npm run e2e`
