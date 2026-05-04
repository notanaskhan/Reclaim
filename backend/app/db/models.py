"""
SQLAlchemy 2.0 ORM models for ReClaim.
Design principles:
- All timestamps UTC (timestamptz)
- audit_logs and reviewer_decisions are append-only (enforced at service layer)
- Every table carries tenant_id for multi-tenancy isolation
- pgvector Vector(1536) on clinical_criteria for RAG
"""

import uuid
from datetime import datetime

from pgvector.sqlalchemy import Vector
from sqlalchemy import (
    ARRAY,
    BigInteger,
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy import event
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, Session, mapped_column, relationship
from sqlalchemy.sql import func

from backend.app.core.database import Base


def uuid_pk() -> Mapped[uuid.UUID]:
    return mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)


def now_utc() -> Mapped[datetime]:
    return mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)


# ─── Tenants ──────────────────────────────────────────────────────────────────

class Tenant(Base):
    __tablename__ = "tenants"

    id: Mapped[uuid.UUID] = uuid_pk()
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    license_id: Mapped[str] = mapped_column(String(100), nullable=False, unique=True)
    type: Mapped[str] = mapped_column(String(20), nullable=False)  # TPA | insurer
    emirate: Mapped[str] = mapped_column(String(20), nullable=False)  # dubai | abu_dhabi
    active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = now_utc()

    __table_args__ = (
        CheckConstraint("type IN ('TPA', 'insurer')", name="ck_tenants_type"),
        CheckConstraint("emirate IN ('dubai', 'abu_dhabi')", name="ck_tenants_emirate"),
    )


# ─── Users ────────────────────────────────────────────────────────────────────

class User(Base):
    __tablename__ = "users"

    id: Mapped[uuid.UUID] = uuid_pk()
    tenant_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("tenants.id"), nullable=False)
    email: Mapped[str] = mapped_column(String(255), nullable=False)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    hashed_password: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[str] = mapped_column(String(20), nullable=False)  # reviewer | admin | super_admin
    medical_license_number: Mapped[str | None] = mapped_column(String(100), nullable=True)
    active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    last_login_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = now_utc()

    __table_args__ = (
        UniqueConstraint("tenant_id", "email", name="uq_users_tenant_email"),
        CheckConstraint("role IN ('reviewer', 'admin', 'super_admin')", name="ck_users_role"),
    )


# ─── Persons (insured members) ────────────────────────────────────────────────

class Person(Base):
    __tablename__ = "persons"

    id: Mapped[uuid.UUID] = uuid_pk()
    tenant_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("tenants.id"), nullable=False)
    member_id: Mapped[str] = mapped_column(String(100), nullable=False)  # exactly as printed on card
    emirates_id: Mapped[str | None] = mapped_column(String(20), nullable=True)
    unified_id: Mapped[str | None] = mapped_column(String(50), nullable=True)
    first_name: Mapped[str] = mapped_column(String(100), nullable=False)
    last_name: Mapped[str] = mapped_column(String(100), nullable=False)
    birth_date: Mapped[datetime | None] = mapped_column(DateTime(timezone=False), nullable=True)
    gender: Mapped[str | None] = mapped_column(String(10), nullable=True)
    nationality: Mapped[str | None] = mapped_column(String(100), nullable=True)
    created_at: Mapped[datetime] = now_utc()
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )

    __table_args__ = (
        UniqueConstraint("tenant_id", "member_id", name="uq_persons_tenant_member"),
        Index("ix_persons_emirates_id", "emirates_id"),
        Index("ix_persons_tenant_member", "tenant_id", "member_id"),
    )


# ─── Policies ─────────────────────────────────────────────────────────────────

class Policy(Base):
    __tablename__ = "policies"

    id: Mapped[uuid.UUID] = uuid_pk()
    tenant_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("tenants.id"), nullable=False)
    person_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("persons.id"), nullable=False)
    insurer_id: Mapped[str] = mapped_column(String(100), nullable=False)
    package_name: Mapped[str | None] = mapped_column(String(200), nullable=True)
    product_type: Mapped[str] = mapped_column(String(20), nullable=False)  # basic | enhanced | vip
    start_date: Mapped[datetime] = mapped_column(DateTime(timezone=False), nullable=False)
    expiry_date: Mapped[datetime] = mapped_column(DateTime(timezone=False), nullable=False)
    renewal_date: Mapped[datetime | None] = mapped_column(DateTime(timezone=False), nullable=True)
    gross_premium: Mapped[float | None] = mapped_column(Numeric(12, 2), nullable=True)
    policy_holder_id: Mapped[str | None] = mapped_column(String(100), nullable=True)
    status: Mapped[str] = mapped_column(String(20), default="active", nullable=False)  # active | expired | cancelled
    created_at: Mapped[datetime] = now_utc()

    person: Mapped["Person"] = relationship("Person", lazy="select")

    __table_args__ = (
        CheckConstraint("product_type IN ('basic', 'enhanced', 'vip')", name="ck_policies_product_type"),
        CheckConstraint("status IN ('active', 'expired', 'cancelled')", name="ck_policies_status"),
    )


# ─── Benefit Schedules ────────────────────────────────────────────────────────

class BenefitSchedule(Base):
    __tablename__ = "benefit_schedules"

    id: Mapped[uuid.UUID] = uuid_pk()
    tenant_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("tenants.id"), nullable=False)
    insurer_id: Mapped[str] = mapped_column(String(100), nullable=False)
    product_type: Mapped[str] = mapped_column(String(20), nullable=False)
    activity_code: Mapped[str] = mapped_column(String(20), nullable=False)
    activity_type: Mapped[int | None] = mapped_column(Integer, nullable=True)
    covered: Mapped[bool] = mapped_column(Boolean, nullable=False)
    annual_limit_aed: Mapped[float | None] = mapped_column(Numeric(12, 2), nullable=True)
    visit_limit: Mapped[int | None] = mapped_column(Integer, nullable=True)
    waiting_period_days: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    requires_preauth: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    mandatory_tariff_rate: Mapped[float | None] = mapped_column(Numeric(8, 4), nullable=True)
    contract_multiplier: Mapped[float | None] = mapped_column(Numeric(8, 4), nullable=True)
    effective_date: Mapped[datetime] = mapped_column(DateTime(timezone=False), nullable=False)
    expiry_date: Mapped[datetime | None] = mapped_column(DateTime(timezone=False), nullable=True)

    __table_args__ = (
        Index("ix_benefit_schedules_lookup", "tenant_id", "insurer_id", "product_type", "activity_code"),
    )


# ─── Providers ────────────────────────────────────────────────────────────────

class Provider(Base):
    __tablename__ = "providers"

    id: Mapped[uuid.UUID] = uuid_pk()
    tenant_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("tenants.id"), nullable=False)
    facility_id: Mapped[str] = mapped_column(String(100), nullable=False)  # Shafafiya license
    facility_name: Mapped[str] = mapped_column(String(300), nullable=False)
    facility_type: Mapped[str | None] = mapped_column(String(100), nullable=True)
    emirate: Mapped[str | None] = mapped_column(String(50), nullable=True)
    network_status: Mapped[str] = mapped_column(String(30), nullable=False)  # in_network | out_of_network
    jawda_certified: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    jawda_grade: Mapped[str | None] = mapped_column(String(10), nullable=True)
    active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = now_utc()

    __table_args__ = (
        UniqueConstraint("tenant_id", "facility_id", name="uq_providers_tenant_facility"),
        CheckConstraint("network_status IN ('in_network', 'out_of_network')", name="ck_providers_network"),
    )


# ─── Clinicians ───────────────────────────────────────────────────────────────

class Clinician(Base):
    __tablename__ = "clinicians"

    id: Mapped[uuid.UUID] = uuid_pk()
    tenant_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("tenants.id"), nullable=False)
    provider_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("providers.id"), nullable=False)
    clinician_id: Mapped[str] = mapped_column(String(100), nullable=False)  # DHA/DoH license
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    specialty_code: Mapped[str | None] = mapped_column(String(20), nullable=True)
    specialty_name: Mapped[str | None] = mapped_column(String(200), nullable=True)
    active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    __table_args__ = (
        UniqueConstraint("tenant_id", "clinician_id", name="uq_clinicians_tenant_clinician"),
    )


# ─── Prior Requests ───────────────────────────────────────────────────────────

class PriorRequest(Base):
    __tablename__ = "prior_requests"

    id: Mapped[uuid.UUID] = uuid_pk()
    tenant_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("tenants.id"), nullable=False)
    shafafiya_authorization_id: Mapped[str | None] = mapped_column(String(200), nullable=True, unique=True)
    sender_id: Mapped[str | None] = mapped_column(String(100), nullable=True)
    receiver_id: Mapped[str | None] = mapped_column(String(100), nullable=True)
    member_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("persons.id"), nullable=True)
    policy_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("policies.id"), nullable=True)
    provider_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("providers.id"), nullable=True)
    payer_id: Mapped[str | None] = mapped_column(String(100), nullable=True)
    transaction_date: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    date_ordered: Mapped[datetime | None] = mapped_column(DateTime(timezone=False), nullable=True)
    disposition_flag: Mapped[str | None] = mapped_column(String(20), nullable=True)  # PRODUCTION | TEST
    authorization_type: Mapped[str] = mapped_column(String(30), nullable=False)  # authorization | prescription | cancellation
    encounter_type: Mapped[int | None] = mapped_column(Integer, nullable=True)  # 1-7
    encounter_facility_id: Mapped[str | None] = mapped_column(String(100), nullable=True)
    status: Mapped[str] = mapped_column(String(30), default="received", nullable=False)
    resubmission_type: Mapped[str | None] = mapped_column(String(20), nullable=True)  # correction | complaint
    parent_request_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("prior_requests.id"), nullable=True
    )
    source_channel: Mapped[str] = mapped_column(String(20), default="shafafiya", nullable=False)
    raw_xml: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = now_utc()
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )

    member: Mapped["Person | None"] = relationship("Person", lazy="select")
    policy: Mapped["Policy | None"] = relationship("Policy", lazy="select")
    provider: Mapped["Provider | None"] = relationship("Provider", lazy="select")
    diagnoses: Mapped[list["Diagnosis"]] = relationship("Diagnosis", back_populates="prior_request", lazy="select")
    activities: Mapped[list["Activity"]] = relationship("Activity", back_populates="prior_request", lazy="select")
    attachments: Mapped[list["Attachment"]] = relationship("Attachment", back_populates="prior_request", lazy="select")

    __table_args__ = (
        Index("ix_prior_requests_tenant_status", "tenant_id", "status"),
        Index("ix_prior_requests_member_id", "member_id"),
        CheckConstraint(
            "status IN ('received','processing','pending_info','approved','partial','rejected','cancelled')",
            name="ck_prior_requests_status",
        ),
        CheckConstraint(
            "authorization_type IN ('authorization','prescription','cancellation')",
            name="ck_prior_requests_auth_type",
        ),
        CheckConstraint(
            "source_channel IN ('shafafiya','web_form','tpa_api')",
            name="ck_prior_requests_source",
        ),
    )


# ─── Diagnoses ────────────────────────────────────────────────────────────────

class Diagnosis(Base):
    __tablename__ = "diagnoses"

    id: Mapped[uuid.UUID] = uuid_pk()
    prior_request_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("prior_requests.id"), nullable=False
    )
    type: Mapped[str] = mapped_column(String(20), nullable=False)  # principal | secondary | admitting
    code: Mapped[str] = mapped_column(String(20), nullable=False)
    code_description: Mapped[str | None] = mapped_column(String(500), nullable=True)
    dxinfo_type: Mapped[str | None] = mapped_column(String(20), nullable=True)
    dxinfo_code: Mapped[str | None] = mapped_column(String(50), nullable=True)
    present_on_admission: Mapped[bool | None] = mapped_column(Boolean, nullable=True)

    prior_request: Mapped["PriorRequest"] = relationship("PriorRequest", back_populates="diagnoses")

    __table_args__ = (
        Index("ix_diagnoses_prior_request", "prior_request_id"),
    )


# ─── Activities ───────────────────────────────────────────────────────────────

class Activity(Base):
    __tablename__ = "activities"

    id: Mapped[uuid.UUID] = uuid_pk()
    prior_request_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("prior_requests.id"), nullable=False
    )
    activity_line_id: Mapped[str | None] = mapped_column(String(100), nullable=True)
    activity_type: Mapped[int | None] = mapped_column(Integer, nullable=True)  # 1=drug,3=CPT,4=HCPCS,5=dental,8=service
    code: Mapped[str] = mapped_column(String(50), nullable=False)
    code_description: Mapped[str | None] = mapped_column(String(500), nullable=True)
    start_date: Mapped[datetime | None] = mapped_column(DateTime(timezone=False), nullable=True)
    quantity: Mapped[float | None] = mapped_column(Numeric(10, 2), nullable=True)
    net_amount_aed: Mapped[float | None] = mapped_column(Numeric(12, 2), nullable=True)
    clinician_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("clinicians.id"), nullable=True)
    ordering_clinician_id: Mapped[str | None] = mapped_column(String(100), nullable=True)
    prior_authorization_id: Mapped[str | None] = mapped_column(String(200), nullable=True)  # bridge to ClaimIQ
    decision: Mapped[str | None] = mapped_column(String(20), nullable=True)  # approved | denied | partial
    approved_amount_aed: Mapped[float | None] = mapped_column(Numeric(12, 2), nullable=True)
    denial_code: Mapped[str | None] = mapped_column(String(20), nullable=True)
    patient_share_aed: Mapped[float | None] = mapped_column(Numeric(12, 2), nullable=True)
    created_at: Mapped[datetime] = now_utc()

    prior_request: Mapped["PriorRequest"] = relationship("PriorRequest", back_populates="activities")
    observations: Mapped[list["Observation"]] = relationship("Observation", back_populates="activity", lazy="select")

    __table_args__ = (
        Index("ix_activities_prior_request", "prior_request_id"),
    )


# ─── Observations ─────────────────────────────────────────────────────────────

class Observation(Base):
    __tablename__ = "observations"

    id: Mapped[uuid.UUID] = uuid_pk()
    activity_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("activities.id"), nullable=False)
    type: Mapped[str | None] = mapped_column(String(50), nullable=True)
    code: Mapped[str | None] = mapped_column(String(50), nullable=True)
    value: Mapped[str | None] = mapped_column(String(500), nullable=True)
    value_type: Mapped[str | None] = mapped_column(String(50), nullable=True)

    activity: Mapped["Activity"] = relationship("Activity", back_populates="observations")


# ─── Attachments ──────────────────────────────────────────────────────────────

class Attachment(Base):
    __tablename__ = "attachments"

    id: Mapped[uuid.UUID] = uuid_pk()
    prior_request_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("prior_requests.id"), nullable=False
    )
    activity_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("activities.id"), nullable=True)
    file_name: Mapped[str] = mapped_column(String(500), nullable=False)
    content_type: Mapped[str | None] = mapped_column(String(100), nullable=True)
    blob_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    file_size_bytes: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    extracted_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    extraction_status: Mapped[str] = mapped_column(String(20), default="pending", nullable=False)
    created_at: Mapped[datetime] = now_utc()

    prior_request: Mapped["PriorRequest"] = relationship("PriorRequest", back_populates="attachments")

    __table_args__ = (
        CheckConstraint(
            "extraction_status IN ('pending','complete','failed')",
            name="ck_attachments_extraction_status",
        ),
    )


# ─── Clinical Submissions ─────────────────────────────────────────────────────

class ClinicalSubmission(Base):
    __tablename__ = "clinical_submissions"

    id: Mapped[uuid.UUID] = uuid_pk()
    prior_request_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("prior_requests.id"), nullable=False, unique=True
    )
    raw_notes_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    chief_complaint: Mapped[str | None] = mapped_column(Text, nullable=True)
    symptom_duration_days: Mapped[int | None] = mapped_column(Integer, nullable=True)
    treatments_attempted: Mapped[list | None] = mapped_column(JSONB, nullable=True)
    relevant_comorbidities: Mapped[list | None] = mapped_column(JSONB, nullable=True)
    investigation_results: Mapped[list | None] = mapped_column(JSONB, nullable=True)
    functional_status: Mapped[str | None] = mapped_column(Text, nullable=True)
    contraindications_noted: Mapped[list | None] = mapped_column(JSONB, nullable=True)
    extraction_model_version: Mapped[str | None] = mapped_column(String(50), nullable=True)
    extracted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


# ─── AI Assessments ───────────────────────────────────────────────────────────

class AIAssessment(Base):
    __tablename__ = "ai_assessments"

    id: Mapped[uuid.UUID] = uuid_pk()
    prior_request_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("prior_requests.id"), nullable=False
    )
    assessment_version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    orchestration_run_id: Mapped[str | None] = mapped_column(String(200), nullable=True)
    code_agent_output: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    documentation_agent_output: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    clinical_agent_output: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    coverage_agent_output: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    decision_agent_output: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    retrieved_criteria_ids: Mapped[list | None] = mapped_column(ARRAY(UUID(as_uuid=True)), nullable=True)
    overall_recommendation: Mapped[str | None] = mapped_column(String(30), nullable=True)
    confidence_signal: Mapped[str | None] = mapped_column(String(10), nullable=True)  # high | medium | low
    routing_decision: Mapped[str | None] = mapped_column(String(30), nullable=True)
    routing_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    total_latency_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)
    created_at: Mapped[datetime] = now_utc()

    criteria_assessments: Mapped[list["CriteriaAssessment"]] = relationship(
        "CriteriaAssessment", back_populates="ai_assessment", lazy="select"
    )

    __table_args__ = (
        Index("ix_ai_assessments_prior_request", "prior_request_id"),
        CheckConstraint(
            "overall_recommendation IN ('full_auth','partial_auth','pending_info','rejected')",
            name="ck_ai_assessments_recommendation",
        ),
        CheckConstraint(
            "confidence_signal IN ('high','medium','low')",
            name="ck_ai_assessments_confidence",
        ),
    )


# ─── Criteria Assessments ─────────────────────────────────────────────────────

class CriteriaAssessment(Base):
    __tablename__ = "criteria_assessments"

    id: Mapped[uuid.UUID] = uuid_pk()
    ai_assessment_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("ai_assessments.id"), nullable=False
    )
    criterion_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("clinical_criteria.id"), nullable=True
    )
    criterion_text: Mapped[str] = mapped_column(Text, nullable=False)
    evidence_found: Mapped[bool] = mapped_column(Boolean, nullable=False)
    evidence_description: Mapped[str | None] = mapped_column(Text, nullable=True)
    evidence_strength: Mapped[str | None] = mapped_column(String(20), nullable=True)  # explicit | inferred | absent
    applicable_denial_code: Mapped[str | None] = mapped_column(String(20), nullable=True)

    ai_assessment: Mapped["AIAssessment"] = relationship("AIAssessment", back_populates="criteria_assessments")

    __table_args__ = (
        CheckConstraint(
            "evidence_strength IN ('explicit','inferred','absent')",
            name="ck_criteria_assessments_strength",
        ),
    )


# ─── Reviewer Decisions (append-only) ─────────────────────────────────────────

class ReviewerDecision(Base):
    __tablename__ = "reviewer_decisions"

    id: Mapped[uuid.UUID] = uuid_pk()
    prior_request_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("prior_requests.id"), nullable=False
    )
    ai_assessment_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("ai_assessments.id"), nullable=False
    )
    reviewer_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False)
    reviewed_at: Mapped[datetime] = now_utc()
    decision: Mapped[str] = mapped_column(String(30), nullable=False)
    agreed_with_ai: Mapped[bool] = mapped_column(Boolean, nullable=False)
    override_reason_category: Mapped[str | None] = mapped_column(String(50), nullable=True)
    override_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    time_to_decision_seconds: Mapped[int | None] = mapped_column(Integer, nullable=True)

    __table_args__ = (
        Index("ix_reviewer_decisions_prior_request", "prior_request_id"),
        CheckConstraint(
            "decision IN ('full_auth','partial_auth','pending_info','rejected')",
            name="ck_reviewer_decisions_decision",
        ),
        CheckConstraint(
            "override_reason_category IS NULL OR override_reason_category IN "
            "('insufficient_documentation','policy_interpretation','clinical_judgment','other')",
            name="ck_reviewer_decisions_override_category",
        ),
    )


# ─── Authorisation Records ────────────────────────────────────────────────────

class AuthorisationRecord(Base):
    __tablename__ = "authorisation_records"

    id: Mapped[uuid.UUID] = uuid_pk()
    tenant_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("tenants.id"), nullable=False)
    prior_request_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("prior_requests.id"), nullable=False
    )
    reviewer_decision_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("reviewer_decisions.id"), nullable=False
    )
    authorisation_number: Mapped[str] = mapped_column(String(50), nullable=False, unique=True)
    authorisation_status: Mapped[str] = mapped_column(String(20), default="active", nullable=False)
    approved_activities: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    total_approved_amount_aed: Mapped[float | None] = mapped_column(Numeric(12, 2), nullable=True)
    patient_share_aed: Mapped[float | None] = mapped_column(Numeric(12, 2), nullable=True)
    valid_from: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    valid_to: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    issuing_reviewer_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False)
    created_at: Mapped[datetime] = now_utc()
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )

    reviewer_decision: Mapped["ReviewerDecision"] = relationship("ReviewerDecision", lazy="select")

    __table_args__ = (
        Index("ix_authorisation_records_number", "authorisation_number"),
        CheckConstraint(
            "authorisation_status IN ('active','expired','used','cancelled')",
            name="ck_authorisation_records_status",
        ),
        # eAuth_XXXXX format enforced
        CheckConstraint(
            "authorisation_number LIKE 'eAuth_%'",
            name="ck_authorisation_records_number_format",
        ),
    )


# ─── Information Requests ─────────────────────────────────────────────────────

class InformationRequest(Base):
    __tablename__ = "information_requests"

    id: Mapped[uuid.UUID] = uuid_pk()
    prior_request_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("prior_requests.id"), nullable=False
    )
    ai_assessment_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("ai_assessments.id"), nullable=True
    )
    missing_elements: Mapped[list | None] = mapped_column(JSONB, nullable=True)
    denial_code: Mapped[str] = mapped_column(String(20), default="AUTH-012", nullable=False)
    sent_to_provider_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    response_received_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    response_prior_request_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("prior_requests.id"), nullable=True
    )


# ─── Reviewer Queue ───────────────────────────────────────────────────────────

class ReviewerQueue(Base):
    __tablename__ = "reviewer_queue"

    id: Mapped[uuid.UUID] = uuid_pk()
    tenant_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("tenants.id"), nullable=False)
    prior_request_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("prior_requests.id"), nullable=False, unique=True
    )
    ai_assessment_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("ai_assessments.id"), nullable=True
    )
    assigned_reviewer_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id"), nullable=True
    )
    priority: Mapped[str] = mapped_column(String(20), default="standard", nullable=False)
    queue_status: Mapped[str] = mapped_column(String(20), default="pending", nullable=False)
    entered_queue_at: Mapped[datetime] = now_utc()
    assigned_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    sla_deadline: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    is_complaint: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    # Relationships
    prior_request: Mapped["PriorRequest"] = relationship("PriorRequest", lazy="select", foreign_keys=[prior_request_id])
    ai_assessment: Mapped["AIAssessment | None"] = relationship("AIAssessment", lazy="select", foreign_keys=[ai_assessment_id])
    assigned_reviewer: Mapped["User | None"] = relationship("User", lazy="select", foreign_keys=[assigned_reviewer_id])

    __table_args__ = (
        Index("ix_reviewer_queue_tenant_status", "tenant_id", "queue_status"),
        Index("ix_reviewer_queue_sla", "sla_deadline"),
        CheckConstraint("priority IN ('urgent','standard','low')", name="ck_reviewer_queue_priority"),
        CheckConstraint(
            "queue_status IN ('pending','in_review','completed','escalated')",
            name="ck_reviewer_queue_status",
        ),
    )


# ─── Audit Logs (append-only) ─────────────────────────────────────────────────

class AuditLog(Base):
    __tablename__ = "audit_logs"

    id: Mapped[uuid.UUID] = uuid_pk()
    tenant_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("tenants.id"), nullable=True)
    prior_request_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("prior_requests.id"), nullable=True
    )
    event_type: Mapped[str] = mapped_column(String(100), nullable=False)
    actor_type: Mapped[str] = mapped_column(String(20), nullable=False)  # system | ai_agent | reviewer | admin
    actor_id: Mapped[str | None] = mapped_column(String(200), nullable=True)
    event_data: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    agent_name: Mapped[str | None] = mapped_column(String(100), nullable=True)
    data_sources_used: Mapped[list | None] = mapped_column(JSONB, nullable=True)
    criteria_cited: Mapped[list | None] = mapped_column(JSONB, nullable=True)
    occurred_at: Mapped[datetime] = now_utc()

    __table_args__ = (
        Index("ix_audit_logs_prior_request", "prior_request_id"),
        Index("ix_audit_logs_occurred_at", "occurred_at"),
        Index("ix_audit_logs_event_type", "event_type"),
        CheckConstraint(
            "actor_type IN ('system','ai_agent','reviewer','admin')",
            name="ck_audit_logs_actor_type",
        ),
    )


# ─── Clinical Criteria (pgvector) ─────────────────────────────────────────────

class ClinicalCriteria(Base):
    __tablename__ = "clinical_criteria"

    id: Mapped[uuid.UUID] = uuid_pk()
    source_layer: Mapped[str] = mapped_column(String(20), nullable=False)  # doh | dha | who | international
    source_document: Mapped[str | None] = mapped_column(String(500), nullable=True)
    source_section: Mapped[str | None] = mapped_column(String(200), nullable=True)
    source_version: Mapped[str | None] = mapped_column(String(50), nullable=True)
    effective_date: Mapped[datetime | None] = mapped_column(DateTime(timezone=False), nullable=True)
    procedure_codes: Mapped[list | None] = mapped_column(ARRAY(String), nullable=True)
    diagnosis_codes: Mapped[list | None] = mapped_column(ARRAY(String), nullable=True)
    criterion_text: Mapped[str] = mapped_column(Text, nullable=False)
    criterion_type: Mapped[str] = mapped_column(String(40), nullable=False)
    embedding: Mapped[list | None] = mapped_column(Vector(1536), nullable=True)
    active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = now_utc()
    last_updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )

    __table_args__ = (
        CheckConstraint(
            "source_layer IN ('doh','dha','who','international')",
            name="ck_clinical_criteria_source_layer",
        ),
        CheckConstraint(
            "criterion_type IN ('indication','contraindication','prerequisite','documentation_required')",
            name="ck_clinical_criteria_type",
        ),
    )


# ─── Append-only enforcement (CBUAE 2025 audit compliance) ────────────────────
#
# audit_logs and reviewer_decisions are append-only at the application layer.
# Any UPDATE or DELETE operation will raise AppendOnlyViolation BEFORE flush.
# This is in addition to (not a replacement for) DB-level revoke of UPDATE/DELETE
# privileges on these tables for the application role in production.

class AppendOnlyViolation(Exception):
    """Raised when an UPDATE or DELETE is attempted against an append-only table."""


_APPEND_ONLY_MODELS = (AuditLog, ReviewerDecision)


@event.listens_for(Session, "before_flush")
def _enforce_append_only(session, flush_context, instances):  # noqa: ARG001
    for obj in session.dirty:
        if isinstance(obj, _APPEND_ONLY_MODELS) and session.is_modified(obj, include_collections=False):
            raise AppendOnlyViolation(
                f"{type(obj).__name__} is append-only — UPDATE not permitted. "
                f"Insert a new row instead. Object id={getattr(obj, 'id', '?')}"
            )
    for obj in session.deleted:
        if isinstance(obj, _APPEND_ONLY_MODELS):
            raise AppendOnlyViolation(
                f"{type(obj).__name__} is append-only — DELETE not permitted. "
                f"Object id={getattr(obj, 'id', '?')}"
            )
