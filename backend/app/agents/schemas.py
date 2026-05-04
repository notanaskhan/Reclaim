"""
Pydantic V2 output schemas for all 5 agents.
Strict validation on all outputs — every agent must produce exactly this structure.
No numeric confidence scores — qualitative signals only (CBUAE requirement).
"""

from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, Field


# ─── Shared sub-models ────────────────────────────────────────────────────────

class CodeFinding(BaseModel):
    code: str
    issue: str
    severity: Literal["error", "warning", "info"]
    denial_code: str | None = None


class ContraindicationFlag(BaseModel):
    type: Literal["drug_drug", "drug_diagnosis", "procedure_procedure", "age_gender"]
    description: str
    denial_code: str = "SURC-001"


class MissingElement(BaseModel):
    element: str
    importance: Literal["required", "recommended"]
    denial_code: str | None = None


class ClinicalFacts(BaseModel):
    chief_complaint: str | None = None
    symptom_duration_days: int | None = None
    treatments_attempted: list[str] = Field(default_factory=list)
    relevant_comorbidities: list[str] = Field(default_factory=list)
    investigation_results: list[str] = Field(default_factory=list)
    functional_status: str | None = None
    contraindications_noted: list[str] = Field(default_factory=list)


class CriterionAssessment(BaseModel):
    criterion_id: str | None = None
    criterion_text: str
    evidence_found: bool
    evidence_description: str
    evidence_strength: Literal["explicit", "inferred", "absent"]
    applicable_denial_code: str | None = None


class ActivityCoverageResult(BaseModel):
    activity_id: str
    code: str
    covered: bool
    approved_amount_aed: Decimal | None = None
    denial_codes: list[str] = Field(default_factory=list)
    limit_flags: list[str] = Field(default_factory=list)
    tariff_note: str | None = None


class BenefitLimitFlag(BaseModel):
    activity_code: str
    limit_type: Literal["annual_monetary", "visit_count"]
    limit_value: str
    current_usage: str


class WaitingPeriodFlag(BaseModel):
    activity_code: str
    waiting_days: int
    eligible_from: str


class TariffDiscrepancy(BaseModel):
    activity_code: str
    submitted_amount_aed: Decimal
    expected_tariff_aed: Decimal
    discrepancy_pct: float
    denial_code: str = "PRCE-001"


class ActivityDecision(BaseModel):
    activity_id: str
    code: str
    decision: Literal["approved", "denied", "partial"]
    approved_amount_aed: Decimal | None = None
    denial_codes: list[str] = Field(default_factory=list)
    rationale: str


class ReviewerBriefing(BaseModel):
    recommendation: Literal["full_auth", "partial_auth", "pending_info", "rejected"]
    primary_rationale: str
    criteria_assessment: list[CriterionAssessment]
    documentation_gaps: list[MissingElement]
    coverage_findings: list[ActivityCoverageResult]
    code_flags: list[CodeFinding]
    primary_denial_codes: list[str]


class AgentError(BaseModel):
    agent_name: str
    error_type: str
    message: str
    recoverable: bool


# ─── Agent 1: Code Intelligence ───────────────────────────────────────────────

class CodeIntelligenceOutput(BaseModel):
    codes_valid: bool
    validation_findings: list[CodeFinding]
    demographic_flags: list[str] = Field(default_factory=list)
    contraindication_flags: list[ContraindicationFlag] = Field(default_factory=list)
    unbundling_risk: bool
    primary_clinical_context: str
    applicable_denial_codes: list[str] = Field(default_factory=list)


# ─── Agent 2: Documentation Completeness ─────────────────────────────────────

class DocumentationOutput(BaseModel):
    documentation_sufficient: bool
    quality_signal: Literal["complete", "partial", "insufficient"]
    present_elements: list[str]
    missing_elements: list[MissingElement]
    structured_clinical_facts: ClinicalFacts
    applicable_denial_codes: list[str] = Field(default_factory=list)


# ─── Agent 3: Clinical Reasoning ──────────────────────────────────────────────

class ClinicalReasoningOutput(BaseModel):
    medical_necessity_finding: Literal["supported", "partial", "unsupported", "insufficient_evidence"]
    criteria_assessment: list[CriterionAssessment]
    clinical_summary: str
    key_evidence_found: list[str]
    key_evidence_missing: list[str]
    confidence_signal: Literal["high", "medium", "low"]
    applicable_denial_codes: list[str] = Field(default_factory=list)


# ─── Agent 4: Coverage Application ───────────────────────────────────────────

class CoverageApplicationOutput(BaseModel):
    coverage_findings: list[ActivityCoverageResult]
    total_approvable_amount: Decimal
    benefit_limit_flags: list[BenefitLimitFlag] = Field(default_factory=list)
    waiting_period_flags: list[WaitingPeriodFlag] = Field(default_factory=list)
    tariff_discrepancies: list[TariffDiscrepancy] = Field(default_factory=list)
    overall_coverage_result: Literal["full", "partial", "not_covered"]
    applicable_denial_codes: list[str] = Field(default_factory=list)


# ─── Agent 5: Decision Formation ─────────────────────────────────────────────

class DecisionFormationOutput(BaseModel):
    recommendation: Literal["full_auth", "partial_auth", "pending_info", "rejected"]
    activity_decisions: list[ActivityDecision]
    primary_denial_codes: list[str] = Field(default_factory=list)
    reviewer_briefing: ReviewerBriefing
    shafafiya_response_xml: str
    routing_decision: Literal["reviewer_required", "auto_process"]
    routing_reason: str
