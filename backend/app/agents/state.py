"""
LangGraph state object for the prior auth processing pipeline.
TypedDict — all fields optional except request (always present).
"""

from typing import Literal, TypedDict

from backend.app.agents.schemas import (
    AgentError,
    ClinicalReasoningOutput,
    CodeIntelligenceOutput,
    CoverageApplicationOutput,
    DecisionFormationOutput,
    DocumentationOutput,
)
from backend.app.eligibility.engine import EligibilityResult
from backend.app.intake.models import PriorRequestInternal


class ClinicalCriterion(TypedDict):
    id: str
    criterion_text: str
    criterion_type: str
    source_layer: str
    source_document: str | None
    procedure_codes: list[str]
    diagnosis_codes: list[str]


class ClinicalSubmissionData(TypedDict):
    raw_notes_text: str | None
    chief_complaint: str | None
    extracted_texts: list[str]  # from OCR'd attachments


class PriorAuthState(TypedDict):
    # Input (always present)
    request: PriorRequestInternal
    prior_request_db_id: str  # UUID of DB record

    # Set by processing task before graph starts
    clinical_submission: ClinicalSubmissionData | None
    eligibility_result: EligibilityResult | None

    # Agent outputs (None until that agent runs)
    code_output: CodeIntelligenceOutput | None
    doc_output: DocumentationOutput | None

    # RAG retrieval (between Agent 2 and Agent 3)
    retrieved_criteria: list[ClinicalCriterion]
    retrieval_query: str | None

    # Sequential agent outputs
    clinical_output: ClinicalReasoningOutput | None
    coverage_output: CoverageApplicationOutput | None
    decision_output: DecisionFormationOutput | None

    # Error accumulation — never drop a request even with partial failures
    errors: list[AgentError]

    # Final state
    status: Literal["processing", "complete", "failed", "escalated"]

    # Internal: DB session injected by run_agent_pipeline — not serialised
    _db: object | None
