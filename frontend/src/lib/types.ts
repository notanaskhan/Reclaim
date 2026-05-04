// ─── Prior Auth Request ───────────────────────────────────────────────────────

export type PriorAuthStatus =
  | 'received'
  | 'processing'
  | 'pending_info'
  | 'approved'
  | 'partial'
  | 'rejected'
  | 'cancelled'

export type AIRecommendation = 'full_auth' | 'partial_auth' | 'pending_info' | 'rejected'
export type DocumentationQuality = 'complete' | 'partial' | 'insufficient'
export type ConfidenceSignal = 'high' | 'medium' | 'low'
export type QueuePriority = 'urgent' | 'standard' | 'low'
export type AuthorizationType = 'authorization' | 'prescription' | 'cancellation'
export type EncounterType = 1 | 2 | 3 | 4 | 5 | 6 | 7

export const ENCOUNTER_LABELS: Record<number, string> = {
  1: 'Outpatient',
  2: 'Inpatient',
  3: 'Day Case',
  4: 'Home',
  5: 'Emergency',
  6: 'Same Day',
  7: 'Urgent',
}

// ─── List view item ───────────────────────────────────────────────────────────

export interface PriorAuthListItem {
  id: string
  shafafiya_authorization_id: string | null
  status: PriorAuthStatus
  authorization_type: AuthorizationType
  is_complaint: boolean
  member_id: string | null
  member_name: string | null
  payer_id: string | null
  payer_name: string | null
  provider_name: string | null
  primary_diagnosis_code: string | null
  primary_diagnosis_description: string | null
  primary_procedure_code: string | null
  primary_procedure_description: string | null
  encounter_type: EncounterType | null
  transaction_date: string | null
  sla_deadline: string | null
  ai_recommendation: AIRecommendation | null
  documentation_quality: DocumentationQuality | null
  confidence_signal: ConfidenceSignal | null
  queue_priority: QueuePriority
  source_channel: 'shafafiya' | 'web_form' | 'tpa_api'
}

// ─── Member & Policy ──────────────────────────────────────────────────────────

export interface MemberInfo {
  id: string
  member_id: string
  emirates_id: string
  first_name: string
  last_name: string
  birth_date: string | null
  gender: string | null
}

export interface PolicyInfo {
  id: string
  insurer_id: string
  package_name: string | null
  product_type: 'basic' | 'enhanced' | 'vip'
  start_date: string | null
  expiry_date: string | null
  status: 'active' | 'expired' | 'cancelled'
}

export interface ProviderInfo {
  id: string
  facility_name: string
  facility_type: string | null
  emirate: string | null
  network_status: 'in_network' | 'out_of_network'
  jawda_certified: boolean
}

// ─── Diagnosis & Activity ─────────────────────────────────────────────────────

export interface DiagnosisLine {
  id: string
  type: 'principal' | 'secondary' | 'admitting'
  code: string
  code_description: string | null
}

export interface ActivityLine {
  id: string
  activity_type: number | null
  code: string
  code_description: string | null
  quantity: number | null
  net_amount_aed: number | null
  decision: 'approved' | 'denied' | 'partial' | null
  approved_amount_aed: number | null
  denial_code: string | null
}

// ─── AI Assessment ────────────────────────────────────────────────────────────

export interface CriterionAssessment {
  criterion_id: string
  criterion_text: string
  evidence_found: boolean
  evidence_description: string
  evidence_strength: 'explicit' | 'inferred' | 'absent'
  applicable_denial_code: string | null
}

export interface MissingElement {
  element: string
  denial_code: string | null
}

export interface CodeFinding {
  code: string
  issue: string
  denial_code: string | null
}

export interface ActivityCoverageResult {
  activity_id: string
  code: string
  covered: boolean
  approved_amount_aed: string | null
  denial_codes: string[]
  limit_flags: string[]
}

export interface ReviewerBriefing {
  recommendation: AIRecommendation
  primary_rationale: string
  criteria_assessment: CriterionAssessment[]
  documentation_gaps: MissingElement[]
  coverage_findings: ActivityCoverageResult[]
  code_flags: CodeFinding[]
  primary_denial_codes: string[]
}

export interface AIAssessment {
  id: string
  assessment_version: number
  overall_recommendation: AIRecommendation | null
  confidence_signal: ConfidenceSignal | null
  documentation_quality: DocumentationQuality | null
  routing_decision: 'reviewer_required' | 'auto_process' | null
  routing_reason: string | null
  reviewer_briefing: ReviewerBriefing | null
  created_at: string
}

// ─── Full Case Detail ─────────────────────────────────────────────────────────

export interface EligibilityResult {
  passed: boolean
  checks: { name: string; passed: boolean; denial_code: string | null; reason: string }[]
}

export interface PriorAuthDetail {
  id: string
  shafafiya_authorization_id: string | null
  status: PriorAuthStatus
  authorization_type: AuthorizationType
  encounter_type: EncounterType | null
  transaction_date: string | null
  date_ordered: string | null
  is_complaint: boolean
  resubmission_type: 'correction' | 'complaint' | null
  source_channel: 'shafafiya' | 'web_form' | 'tpa_api'
  sla_deadline: string | null
  member: MemberInfo | null
  policy: PolicyInfo | null
  provider: ProviderInfo | null
  diagnoses: DiagnosisLine[]
  activities: ActivityLine[]
  latest_assessment: AIAssessment | null
  authorisation_number: string | null
}

// ─── Reviewer Decision ────────────────────────────────────────────────────────

export type ReviewerDecisionType = 'full_auth' | 'partial_auth' | 'pending_info' | 'rejected'
export type OverrideReasonCategory =
  | 'insufficient_documentation'
  | 'policy_interpretation'
  | 'clinical_judgment'
  | 'other'

export interface ActivityLineDecision {
  activity_id: string
  decision: 'approved' | 'denied'
  approved_amount_aed?: number | null
  denial_code?: string | null
  line_note?: string | null
}

export interface SubmitDecisionPayload {
  decision: ReviewerDecisionType
  ai_assessment_id: string
  agreed_with_ai: boolean
  override_reason_category?: OverrideReasonCategory
  override_note?: string

  // full_auth / partial_auth fields
  activity_decisions?: ActivityLineDecision[]
  validity_days?: number
  internal_note?: string

  // rejected fields
  denial_code?: string
  clinical_rationale?: string

  // timing (frontend-measured, fallback for server-side computation)
  time_to_decision_seconds?: number
}

export interface RequestInfoPayload {
  missing_elements: { element: string; importance?: 'required' | 'recommended'; denial_code?: string }[]
  note?: string
}

// ─── Denial code taxonomy ─────────────────────────────────────────────────────

export interface DenialCode {
  code: string
  description: string
  category: string
  category_label: string
}

// ─── Web Form Submit ──────────────────────────────────────────────────────────

export interface SubmitMember {
  member_id: string
  emirates_id: string
  first_name: string
  last_name: string
  birth_date?: string
  gender?: 'male' | 'female'
  nationality?: string
}

export interface SubmitPolicy {
  payer_id: string
  package_name?: string
  product_type?: 'basic' | 'enhanced' | 'vip'
}

export interface SubmitProvider {
  sender_id: string
  facility_name: string
  facility_type?: string
  emirate?: 'dubai' | 'abu_dhabi'
}

export interface SubmitDiagnosis {
  type: 'principal' | 'secondary' | 'admitting'
  code: string
  description?: string
}

export interface SubmitActivity {
  code: string
  type: number // 1=drug,3=CPT,4=HCPCS,5=dental,8=service
  description?: string
  quantity: number
  net: number
  ordering_clinician_id?: string
}

export interface SubmitAttachment {
  file_name: string
  content_type: string
  base64_content: string
}

export interface SubmitPriorAuthPayload {
  authorization_type: AuthorizationType
  encounter_type: EncounterType
  encounter_facility_id?: string
  is_complaint: boolean
  member: SubmitMember
  policy: SubmitPolicy
  provider: SubmitProvider
  diagnoses: SubmitDiagnosis[]
  activities: SubmitActivity[]
  clinical_narrative?: string
  chief_complaint?: string
  symptom_duration_days?: number
  attachments: SubmitAttachment[]
}

// ─── Authorisation ────────────────────────────────────────────────────────────

export interface AuthorisationRecord {
  id: string
  authorisation_number: string
  prior_request_id: string
  authorisation_status: 'active' | 'expired' | 'used' | 'cancelled'
  total_approved_amount_aed: string
  patient_share_aed: string
  valid_from: string
  valid_to: string
  created_at: string
}

// ─── Analytics ────────────────────────────────────────────────────────────────

export interface DashboardStats {
  // Operational pulse
  queue_depth: number
  pending_review: number
  avg_tat_minutes: number
  sla_breached_count: number
  sla_compliance: number          // decimal 0-1
  // Volume
  requests_today: number
  seven_day_avg: number
  // Outcome distribution (today)
  approved_today: number
  partial_today: number
  rejected_today: number
  pending_info_today: number
  // AI
  ai_agreement_rate: number       // decimal 0-1
  avg_processing_time_ms: number
}

export interface DenialPatternEntry {
  denial_code: string
  category: string
  count: number
  percentage: number  // decimal 0-1
}

export interface AIAccuracyStats {
  total_reviewed: number
  agreed_with_ai: number
  agreement_rate: number  // decimal 0-1
  override_by_category: Record<string, number>
  avg_time_to_decision_seconds: number
}

export interface TrendPoint {
  date: string
  denial_rate: number
  approval_rate: number
  pending_info_rate: number
  total_requests: number
}

// ─── Audit Trail ──────────────────────────────────────────────────────────────

export interface AuditEntry {
  id: string
  event_type: string
  actor_type: 'system' | 'ai_agent' | 'reviewer' | string
  actor_id: string | null
  agent_name: string | null
  criteria_cited: unknown
  event_data: Record<string, unknown> | null
  occurred_at: string
}

export interface AuditTrail {
  prior_request_id: string
  total_entries: number
  entries: AuditEntry[]
}

// ─── System ───────────────────────────────────────────────────────────────────

export interface HealthResponse {
  status: string
  version: string
  shafafiya_connector: 'connected' | 'disconnected' | 'error'
  queue_depth: number
}
