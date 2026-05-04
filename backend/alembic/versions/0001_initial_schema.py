"""initial schema — all ReClaim tables

Revision ID: 0001
Revises:
Create Date: 2026-05-02
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from pgvector.sqlalchemy import Vector
from sqlalchemy.dialects import postgresql

revision: str = "0001"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # Enable pgvector extension
    op.execute("CREATE EXTENSION IF NOT EXISTS vector")
    op.execute('CREATE EXTENSION IF NOT EXISTS "uuid-ossp"')

    # ── tenants ──────────────────────────────────────────────────────────────
    op.create_table(
        "tenants",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("uuid_generate_v4()")),
        sa.Column("name", sa.String(200), nullable=False),
        sa.Column("license_id", sa.String(100), nullable=False, unique=True),
        sa.Column("type", sa.String(20), nullable=False),
        sa.Column("emirate", sa.String(20), nullable=False),
        sa.Column("active", sa.Boolean(), nullable=False, server_default="true"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.CheckConstraint("type IN ('TPA', 'insurer')", name="ck_tenants_type"),
        sa.CheckConstraint("emirate IN ('dubai', 'abu_dhabi')", name="ck_tenants_emirate"),
    )

    # ── users ─────────────────────────────────────────────────────────────────
    op.create_table(
        "users",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("uuid_generate_v4()")),
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("tenants.id"), nullable=False),
        sa.Column("email", sa.String(255), nullable=False),
        sa.Column("name", sa.String(200), nullable=False),
        sa.Column("hashed_password", sa.String(255), nullable=False),
        sa.Column("role", sa.String(20), nullable=False),
        sa.Column("medical_license_number", sa.String(100), nullable=True),
        sa.Column("active", sa.Boolean(), nullable=False, server_default="true"),
        sa.Column("last_login_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.UniqueConstraint("tenant_id", "email", name="uq_users_tenant_email"),
        sa.CheckConstraint("role IN ('reviewer', 'admin', 'super_admin')", name="ck_users_role"),
    )

    # ── persons ───────────────────────────────────────────────────────────────
    op.create_table(
        "persons",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("uuid_generate_v4()")),
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("tenants.id"), nullable=False),
        sa.Column("member_id", sa.String(100), nullable=False),
        sa.Column("emirates_id", sa.String(20), nullable=True),
        sa.Column("unified_id", sa.String(50), nullable=True),
        sa.Column("first_name", sa.String(100), nullable=False),
        sa.Column("last_name", sa.String(100), nullable=False),
        sa.Column("birth_date", sa.DateTime(timezone=False), nullable=True),
        sa.Column("gender", sa.String(10), nullable=True),
        sa.Column("nationality", sa.String(100), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.UniqueConstraint("tenant_id", "member_id", name="uq_persons_tenant_member"),
    )
    op.create_index("ix_persons_emirates_id", "persons", ["emirates_id"])
    op.create_index("ix_persons_tenant_member", "persons", ["tenant_id", "member_id"])

    # ── policies ──────────────────────────────────────────────────────────────
    op.create_table(
        "policies",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("uuid_generate_v4()")),
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("tenants.id"), nullable=False),
        sa.Column("person_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("persons.id"), nullable=False),
        sa.Column("insurer_id", sa.String(100), nullable=False),
        sa.Column("package_name", sa.String(200), nullable=True),
        sa.Column("product_type", sa.String(20), nullable=False),
        sa.Column("start_date", sa.DateTime(timezone=False), nullable=False),
        sa.Column("expiry_date", sa.DateTime(timezone=False), nullable=False),
        sa.Column("renewal_date", sa.DateTime(timezone=False), nullable=True),
        sa.Column("gross_premium", sa.Numeric(12, 2), nullable=True),
        sa.Column("policy_holder_id", sa.String(100), nullable=True),
        sa.Column("status", sa.String(20), nullable=False, server_default="active"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.CheckConstraint("product_type IN ('basic', 'enhanced', 'vip')", name="ck_policies_product_type"),
        sa.CheckConstraint("status IN ('active', 'expired', 'cancelled')", name="ck_policies_status"),
    )

    # ── benefit_schedules ─────────────────────────────────────────────────────
    op.create_table(
        "benefit_schedules",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("uuid_generate_v4()")),
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("tenants.id"), nullable=False),
        sa.Column("insurer_id", sa.String(100), nullable=False),
        sa.Column("product_type", sa.String(20), nullable=False),
        sa.Column("activity_code", sa.String(20), nullable=False),
        sa.Column("activity_type", sa.Integer(), nullable=True),
        sa.Column("covered", sa.Boolean(), nullable=False),
        sa.Column("annual_limit_aed", sa.Numeric(12, 2), nullable=True),
        sa.Column("visit_limit", sa.Integer(), nullable=True),
        sa.Column("waiting_period_days", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("requires_preauth", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column("mandatory_tariff_rate", sa.Numeric(8, 4), nullable=True),
        sa.Column("contract_multiplier", sa.Numeric(8, 4), nullable=True),
        sa.Column("effective_date", sa.DateTime(timezone=False), nullable=False),
        sa.Column("expiry_date", sa.DateTime(timezone=False), nullable=True),
    )
    op.create_index(
        "ix_benefit_schedules_lookup",
        "benefit_schedules",
        ["tenant_id", "insurer_id", "product_type", "activity_code"],
    )

    # ── providers ─────────────────────────────────────────────────────────────
    op.create_table(
        "providers",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("uuid_generate_v4()")),
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("tenants.id"), nullable=False),
        sa.Column("facility_id", sa.String(100), nullable=False),
        sa.Column("facility_name", sa.String(300), nullable=False),
        sa.Column("facility_type", sa.String(100), nullable=True),
        sa.Column("emirate", sa.String(50), nullable=True),
        sa.Column("network_status", sa.String(30), nullable=False),
        sa.Column("jawda_certified", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column("jawda_grade", sa.String(10), nullable=True),
        sa.Column("active", sa.Boolean(), nullable=False, server_default="true"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.UniqueConstraint("tenant_id", "facility_id", name="uq_providers_tenant_facility"),
        sa.CheckConstraint("network_status IN ('in_network', 'out_of_network')", name="ck_providers_network"),
    )

    # ── clinicians ────────────────────────────────────────────────────────────
    op.create_table(
        "clinicians",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("uuid_generate_v4()")),
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("tenants.id"), nullable=False),
        sa.Column("provider_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("providers.id"), nullable=False),
        sa.Column("clinician_id", sa.String(100), nullable=False),
        sa.Column("name", sa.String(200), nullable=False),
        sa.Column("specialty_code", sa.String(20), nullable=True),
        sa.Column("specialty_name", sa.String(200), nullable=True),
        sa.Column("active", sa.Boolean(), nullable=False, server_default="true"),
        sa.UniqueConstraint("tenant_id", "clinician_id", name="uq_clinicians_tenant_clinician"),
    )

    # ── prior_requests ────────────────────────────────────────────────────────
    op.create_table(
        "prior_requests",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("uuid_generate_v4()")),
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("tenants.id"), nullable=False),
        sa.Column("shafafiya_authorization_id", sa.String(200), nullable=True, unique=True),
        sa.Column("sender_id", sa.String(100), nullable=True),
        sa.Column("receiver_id", sa.String(100), nullable=True),
        sa.Column("member_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("persons.id"), nullable=True),
        sa.Column("policy_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("policies.id"), nullable=True),
        sa.Column("provider_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("providers.id"), nullable=True),
        sa.Column("payer_id", sa.String(100), nullable=True),
        sa.Column("transaction_date", sa.DateTime(timezone=True), nullable=True),
        sa.Column("date_ordered", sa.DateTime(timezone=False), nullable=True),
        sa.Column("disposition_flag", sa.String(20), nullable=True),
        sa.Column("authorization_type", sa.String(30), nullable=False),
        sa.Column("encounter_type", sa.Integer(), nullable=True),
        sa.Column("encounter_facility_id", sa.String(100), nullable=True),
        sa.Column("status", sa.String(30), nullable=False, server_default="received"),
        sa.Column("resubmission_type", sa.String(20), nullable=True),
        sa.Column("parent_request_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("prior_requests.id"), nullable=True),
        sa.Column("source_channel", sa.String(20), nullable=False, server_default="shafafiya"),
        sa.Column("raw_xml", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.CheckConstraint(
            "status IN ('received','processing','pending_info','approved','partial','rejected','cancelled')",
            name="ck_prior_requests_status",
        ),
        sa.CheckConstraint(
            "authorization_type IN ('authorization','prescription','cancellation')",
            name="ck_prior_requests_auth_type",
        ),
        sa.CheckConstraint(
            "source_channel IN ('shafafiya','web_form','tpa_api')",
            name="ck_prior_requests_source",
        ),
    )
    op.create_index("ix_prior_requests_tenant_status", "prior_requests", ["tenant_id", "status"])
    op.create_index("ix_prior_requests_member_id", "prior_requests", ["member_id"])

    # ── diagnoses ─────────────────────────────────────────────────────────────
    op.create_table(
        "diagnoses",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("uuid_generate_v4()")),
        sa.Column("prior_request_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("prior_requests.id"), nullable=False),
        sa.Column("type", sa.String(20), nullable=False),
        sa.Column("code", sa.String(20), nullable=False),
        sa.Column("code_description", sa.String(500), nullable=True),
        sa.Column("dxinfo_type", sa.String(20), nullable=True),
        sa.Column("dxinfo_code", sa.String(50), nullable=True),
        sa.Column("present_on_admission", sa.Boolean(), nullable=True),
    )
    op.create_index("ix_diagnoses_prior_request", "diagnoses", ["prior_request_id"])

    # ── activities ────────────────────────────────────────────────────────────
    op.create_table(
        "activities",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("uuid_generate_v4()")),
        sa.Column("prior_request_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("prior_requests.id"), nullable=False),
        sa.Column("activity_line_id", sa.String(100), nullable=True),
        sa.Column("activity_type", sa.Integer(), nullable=True),
        sa.Column("code", sa.String(50), nullable=False),
        sa.Column("code_description", sa.String(500), nullable=True),
        sa.Column("start_date", sa.DateTime(timezone=False), nullable=True),
        sa.Column("quantity", sa.Numeric(10, 2), nullable=True),
        sa.Column("net_amount_aed", sa.Numeric(12, 2), nullable=True),
        sa.Column("clinician_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("clinicians.id"), nullable=True),
        sa.Column("ordering_clinician_id", sa.String(100), nullable=True),
        sa.Column("prior_authorization_id", sa.String(200), nullable=True),
        sa.Column("decision", sa.String(20), nullable=True),
        sa.Column("approved_amount_aed", sa.Numeric(12, 2), nullable=True),
        sa.Column("denial_code", sa.String(20), nullable=True),
        sa.Column("patient_share_aed", sa.Numeric(12, 2), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
    )
    op.create_index("ix_activities_prior_request", "activities", ["prior_request_id"])

    # ── observations ──────────────────────────────────────────────────────────
    op.create_table(
        "observations",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("uuid_generate_v4()")),
        sa.Column("activity_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("activities.id"), nullable=False),
        sa.Column("type", sa.String(50), nullable=True),
        sa.Column("code", sa.String(50), nullable=True),
        sa.Column("value", sa.String(500), nullable=True),
        sa.Column("value_type", sa.String(50), nullable=True),
    )

    # ── attachments ───────────────────────────────────────────────────────────
    op.create_table(
        "attachments",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("uuid_generate_v4()")),
        sa.Column("prior_request_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("prior_requests.id"), nullable=False),
        sa.Column("activity_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("activities.id"), nullable=True),
        sa.Column("file_name", sa.String(500), nullable=False),
        sa.Column("content_type", sa.String(100), nullable=True),
        sa.Column("blob_url", sa.Text(), nullable=True),
        sa.Column("file_size_bytes", sa.BigInteger(), nullable=True),
        sa.Column("extracted_text", sa.Text(), nullable=True),
        sa.Column("extraction_status", sa.String(20), nullable=False, server_default="pending"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.CheckConstraint(
            "extraction_status IN ('pending','complete','failed')",
            name="ck_attachments_extraction_status",
        ),
    )

    # ── clinical_submissions ──────────────────────────────────────────────────
    op.create_table(
        "clinical_submissions",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("uuid_generate_v4()")),
        sa.Column("prior_request_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("prior_requests.id"), nullable=False, unique=True),
        sa.Column("raw_notes_text", sa.Text(), nullable=True),
        sa.Column("chief_complaint", sa.Text(), nullable=True),
        sa.Column("symptom_duration_days", sa.Integer(), nullable=True),
        sa.Column("treatments_attempted", postgresql.JSONB(), nullable=True),
        sa.Column("relevant_comorbidities", postgresql.JSONB(), nullable=True),
        sa.Column("investigation_results", postgresql.JSONB(), nullable=True),
        sa.Column("functional_status", sa.Text(), nullable=True),
        sa.Column("contraindications_noted", postgresql.JSONB(), nullable=True),
        sa.Column("extraction_model_version", sa.String(50), nullable=True),
        sa.Column("extracted_at", sa.DateTime(timezone=True), nullable=True),
    )

    # ── clinical_criteria ─────────────────────────────────────────────────────
    op.create_table(
        "clinical_criteria",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("uuid_generate_v4()")),
        sa.Column("source_layer", sa.String(20), nullable=False),
        sa.Column("source_document", sa.String(500), nullable=True),
        sa.Column("source_section", sa.String(200), nullable=True),
        sa.Column("source_version", sa.String(50), nullable=True),
        sa.Column("effective_date", sa.DateTime(timezone=False), nullable=True),
        sa.Column("procedure_codes", postgresql.ARRAY(sa.String()), nullable=True),
        sa.Column("diagnosis_codes", postgresql.ARRAY(sa.String()), nullable=True),
        sa.Column("criterion_text", sa.Text(), nullable=False),
        sa.Column("criterion_type", sa.String(40), nullable=False),
        sa.Column("embedding", Vector(1536), nullable=True),
        sa.Column("active", sa.Boolean(), nullable=False, server_default="true"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("last_updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.CheckConstraint(
            "source_layer IN ('doh','dha','who','international')",
            name="ck_clinical_criteria_source_layer",
        ),
        sa.CheckConstraint(
            "criterion_type IN ('indication','contraindication','prerequisite','documentation_required')",
            name="ck_clinical_criteria_type",
        ),
    )
    # HNSW index for fast vector similarity search
    op.execute(
        "CREATE INDEX ix_clinical_criteria_embedding ON clinical_criteria "
        "USING hnsw (embedding vector_cosine_ops)"
    )

    # ── ai_assessments ────────────────────────────────────────────────────────
    op.create_table(
        "ai_assessments",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("uuid_generate_v4()")),
        sa.Column("prior_request_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("prior_requests.id"), nullable=False),
        sa.Column("assessment_version", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("orchestration_run_id", sa.String(200), nullable=True),
        sa.Column("code_agent_output", postgresql.JSONB(), nullable=True),
        sa.Column("documentation_agent_output", postgresql.JSONB(), nullable=True),
        sa.Column("clinical_agent_output", postgresql.JSONB(), nullable=True),
        sa.Column("coverage_agent_output", postgresql.JSONB(), nullable=True),
        sa.Column("decision_agent_output", postgresql.JSONB(), nullable=True),
        sa.Column("retrieved_criteria_ids", postgresql.ARRAY(postgresql.UUID(as_uuid=True)), nullable=True),
        sa.Column("overall_recommendation", sa.String(30), nullable=True),
        sa.Column("confidence_signal", sa.String(10), nullable=True),
        sa.Column("routing_decision", sa.String(30), nullable=True),
        sa.Column("routing_reason", sa.Text(), nullable=True),
        sa.Column("total_latency_ms", sa.Integer(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.CheckConstraint(
            "overall_recommendation IN ('full_auth','partial_auth','pending_info','rejected')",
            name="ck_ai_assessments_recommendation",
        ),
        sa.CheckConstraint(
            "confidence_signal IN ('high','medium','low')",
            name="ck_ai_assessments_confidence",
        ),
    )
    op.create_index("ix_ai_assessments_prior_request", "ai_assessments", ["prior_request_id"])

    # ── criteria_assessments ──────────────────────────────────────────────────
    op.create_table(
        "criteria_assessments",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("uuid_generate_v4()")),
        sa.Column("ai_assessment_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("ai_assessments.id"), nullable=False),
        sa.Column("criterion_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("clinical_criteria.id"), nullable=True),
        sa.Column("criterion_text", sa.Text(), nullable=False),
        sa.Column("evidence_found", sa.Boolean(), nullable=False),
        sa.Column("evidence_description", sa.Text(), nullable=True),
        sa.Column("evidence_strength", sa.String(20), nullable=True),
        sa.Column("applicable_denial_code", sa.String(20), nullable=True),
        sa.CheckConstraint(
            "evidence_strength IN ('explicit','inferred','absent')",
            name="ck_criteria_assessments_strength",
        ),
    )

    # ── reviewer_decisions ────────────────────────────────────────────────────
    op.create_table(
        "reviewer_decisions",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("uuid_generate_v4()")),
        sa.Column("prior_request_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("prior_requests.id"), nullable=False),
        sa.Column("ai_assessment_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("ai_assessments.id"), nullable=False),
        sa.Column("reviewer_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("decision", sa.String(30), nullable=False),
        sa.Column("agreed_with_ai", sa.Boolean(), nullable=False),
        sa.Column("override_reason_category", sa.String(50), nullable=True),
        sa.Column("override_note", sa.Text(), nullable=True),
        sa.Column("time_to_decision_seconds", sa.Integer(), nullable=True),
        sa.CheckConstraint(
            "decision IN ('full_auth','partial_auth','pending_info','rejected')",
            name="ck_reviewer_decisions_decision",
        ),
        sa.CheckConstraint(
            "override_reason_category IS NULL OR override_reason_category IN "
            "('insufficient_documentation','policy_interpretation','clinical_judgment','other')",
            name="ck_reviewer_decisions_override_category",
        ),
    )
    op.create_index("ix_reviewer_decisions_prior_request", "reviewer_decisions", ["prior_request_id"])

    # ── authorisation_records ─────────────────────────────────────────────────
    op.create_table(
        "authorisation_records",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("uuid_generate_v4()")),
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("tenants.id"), nullable=False),
        sa.Column("prior_request_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("prior_requests.id"), nullable=False),
        sa.Column("reviewer_decision_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("reviewer_decisions.id"), nullable=False),
        sa.Column("authorisation_number", sa.String(50), nullable=False, unique=True),
        sa.Column("authorisation_status", sa.String(20), nullable=False, server_default="active"),
        sa.Column("approved_activities", postgresql.JSONB(), nullable=True),
        sa.Column("total_approved_amount_aed", sa.Numeric(12, 2), nullable=True),
        sa.Column("patient_share_aed", sa.Numeric(12, 2), nullable=True),
        sa.Column("valid_from", sa.DateTime(timezone=True), nullable=False),
        sa.Column("valid_to", sa.DateTime(timezone=True), nullable=False),
        sa.Column("issuing_reviewer_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.CheckConstraint(
            "authorisation_status IN ('active','expired','used','cancelled')",
            name="ck_authorisation_records_status",
        ),
        sa.CheckConstraint(
            "authorisation_number LIKE 'eAuth_%'",
            name="ck_authorisation_records_number_format",
        ),
    )
    op.create_index("ix_authorisation_records_number", "authorisation_records", ["authorisation_number"])

    # ── information_requests ──────────────────────────────────────────────────
    op.create_table(
        "information_requests",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("uuid_generate_v4()")),
        sa.Column("prior_request_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("prior_requests.id"), nullable=False),
        sa.Column("ai_assessment_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("ai_assessments.id"), nullable=True),
        sa.Column("missing_elements", postgresql.JSONB(), nullable=True),
        sa.Column("denial_code", sa.String(20), nullable=False, server_default="AUTH-012"),
        sa.Column("sent_to_provider_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("response_received_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("response_prior_request_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("prior_requests.id"), nullable=True),
    )

    # ── reviewer_queue ────────────────────────────────────────────────────────
    op.create_table(
        "reviewer_queue",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("uuid_generate_v4()")),
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("tenants.id"), nullable=False),
        sa.Column("prior_request_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("prior_requests.id"), nullable=False, unique=True),
        sa.Column("ai_assessment_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("ai_assessments.id"), nullable=True),
        sa.Column("assigned_reviewer_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id"), nullable=True),
        sa.Column("priority", sa.String(20), nullable=False, server_default="standard"),
        sa.Column("queue_status", sa.String(20), nullable=False, server_default="pending"),
        sa.Column("entered_queue_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("assigned_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("sla_deadline", sa.DateTime(timezone=True), nullable=True),
        sa.Column("is_complaint", sa.Boolean(), nullable=False, server_default="false"),
        sa.CheckConstraint("priority IN ('urgent','standard','low')", name="ck_reviewer_queue_priority"),
        sa.CheckConstraint(
            "queue_status IN ('pending','in_review','completed','escalated')",
            name="ck_reviewer_queue_status",
        ),
    )
    op.create_index("ix_reviewer_queue_tenant_status", "reviewer_queue", ["tenant_id", "queue_status"])
    op.create_index("ix_reviewer_queue_sla", "reviewer_queue", ["sla_deadline"])

    # ── audit_logs ────────────────────────────────────────────────────────────
    op.create_table(
        "audit_logs",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("uuid_generate_v4()")),
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("tenants.id"), nullable=True),
        sa.Column("prior_request_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("prior_requests.id"), nullable=True),
        sa.Column("event_type", sa.String(100), nullable=False),
        sa.Column("actor_type", sa.String(20), nullable=False),
        sa.Column("actor_id", sa.String(200), nullable=True),
        sa.Column("event_data", postgresql.JSONB(), nullable=True),
        sa.Column("agent_name", sa.String(100), nullable=True),
        sa.Column("data_sources_used", postgresql.JSONB(), nullable=True),
        sa.Column("criteria_cited", postgresql.JSONB(), nullable=True),
        sa.Column("occurred_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.CheckConstraint(
            "actor_type IN ('system','ai_agent','reviewer','admin')",
            name="ck_audit_logs_actor_type",
        ),
    )
    op.create_index("ix_audit_logs_prior_request", "audit_logs", ["prior_request_id"])
    op.create_index("ix_audit_logs_occurred_at", "audit_logs", ["occurred_at"])
    op.create_index("ix_audit_logs_event_type", "audit_logs", ["event_type"])


def downgrade() -> None:
    op.drop_table("audit_logs")
    op.drop_table("reviewer_queue")
    op.drop_table("information_requests")
    op.drop_table("authorisation_records")
    op.drop_table("reviewer_decisions")
    op.drop_table("criteria_assessments")
    op.drop_table("ai_assessments")
    op.drop_table("clinical_criteria")
    op.drop_table("clinical_submissions")
    op.drop_table("attachments")
    op.drop_table("observations")
    op.drop_table("activities")
    op.drop_table("diagnoses")
    op.drop_table("prior_requests")
    op.drop_table("clinicians")
    op.drop_table("providers")
    op.drop_table("benefit_schedules")
    op.drop_table("policies")
    op.drop_table("persons")
    op.drop_table("users")
    op.drop_table("tenants")
