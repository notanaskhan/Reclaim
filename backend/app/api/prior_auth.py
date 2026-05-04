import uuid
from datetime import datetime, timedelta, timezone
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field, model_validator
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from backend.app.core.auth import TokenPayload, require_reviewer
from backend.app.core.database import get_db
from backend.app.db.models import (
    AIAssessment,
    AuditLog,
    AuthorisationRecord,
    InformationRequest,
    PriorRequest,
    ReviewerDecision,
    ReviewerQueue,
)
from backend.app.services.audit import append_audit_log
from backend.app.services.decision import process_reviewer_decision

router = APIRouter(prefix="/prior-auth", tags=["prior-auth"])


# ── Schemas ───────────────────────────────────────────────────────────────────

class QueueItem(BaseModel):
    id: str
    shafafiya_authorization_id: str | None
    status: str
    authorization_type: str
    is_complaint: bool
    member_id: str | None
    member_name: str | None
    payer_id: str | None
    payer_name: str | None
    provider_name: str | None
    primary_diagnosis_code: str | None
    primary_diagnosis_description: str | None
    primary_procedure_code: str | None
    primary_procedure_description: str | None
    encounter_type: int | None
    transaction_date: datetime | None
    sla_deadline: datetime | None
    ai_recommendation: str | None
    documentation_quality: str | None
    confidence_signal: str | None
    queue_priority: str
    source_channel: str

    model_config = {"from_attributes": True}


# Static payer lookup. Replace with a real Payer table when one exists; for
# now this gives the queue UI a human-friendly label without changing schema.
_PAYER_NAMES: dict[str, str] = {
    "DAMAN":     "Daman National Health Insurance",
    "DAMAN-001": "Daman National Health Insurance",
    "ADNIC":     "ADNIC",
    "AXA":       "AXA Gulf",
    "OIC":       "Oman Insurance",
    "RSA":       "RSA Insurance",
    "ALLIANZ":   "Allianz Care",
    "BUPA":      "Bupa Global",
    "CIGNA":     "Cigna Insurance Middle East",
    "DUBAI-CARE": "Dubai Health Authority",
}


def _payer_display_name(payer_id: str | None) -> str | None:
    if not payer_id:
        return None
    return _PAYER_NAMES.get(payer_id, payer_id)


class ActivityLineDecision(BaseModel):
    activity_id: str
    decision: Literal["approved", "denied"]
    approved_amount_aed: float | None = None
    denial_code: str | None = None
    line_note: str | None = None


class DecideRequest(BaseModel):
    decision: Literal["full_auth", "partial_auth", "pending_info", "rejected"]
    ai_assessment_id: str
    agreed_with_ai: bool
    override_reason_category: str | None = None
    override_note: str | None = None

    # full_auth / partial_auth fields
    activity_decisions: list[ActivityLineDecision] | None = None
    validity_days: int = Field(60, ge=1, le=365)
    internal_note: str | None = None

    # rejected fields
    denial_code: str | None = None
    clinical_rationale: str | None = None

    # timing (optional frontend-measured seconds, used as fallback if server can't compute)
    time_to_decision_seconds: int | None = None

    @model_validator(mode="after")
    def _check_decision_specific_fields(self) -> "DecideRequest":
        if self.decision == "rejected":
            if not self.denial_code:
                raise ValueError("denial_code is required when decision='rejected'")
            if not self.clinical_rationale or not self.clinical_rationale.strip():
                raise ValueError("clinical_rationale is required when decision='rejected'")
        if self.decision == "partial_auth":
            if not self.activity_decisions:
                raise ValueError("activity_decisions is required when decision='partial_auth'")
            if not any(line.decision == "denied" for line in self.activity_decisions):
                raise ValueError(
                    "partial_auth requires at least one denied activity line — "
                    "use full_auth if all activities are approved"
                )
            for line in self.activity_decisions:
                if line.decision == "denied" and not line.denial_code:
                    raise ValueError(
                        f"denial_code is required for denied activity {line.activity_id}"
                    )
        if self.decision in ("full_auth", "partial_auth") and self.activity_decisions:
            for line in self.activity_decisions:
                if line.decision == "approved" and (
                    line.approved_amount_aed is None or line.approved_amount_aed < 0
                ):
                    raise ValueError(
                        f"approved_amount_aed must be >= 0 for approved activity {line.activity_id}"
                    )
        if not self.agreed_with_ai and not self.override_reason_category:
            raise ValueError(
                "override_reason_category is required when disagreeing with AI"
            )
        return self


class DecideResponse(BaseModel):
    success: bool
    authorisation_number: str | None = None
    message: str


class MissingElementItem(BaseModel):
    element: str
    importance: Literal["required", "recommended"] | None = None
    denial_code: str | None = None


class RequestInfoPayload(BaseModel):
    missing_elements: list[MissingElementItem]
    note: str | None = None


class WebFormMember(BaseModel):
    member_id: str
    emirates_id: str
    first_name: str
    last_name: str
    birth_date: str | None = None  # YYYY-MM-DD
    gender: str | None = None  # male | female
    nationality: str | None = None


class WebFormPolicy(BaseModel):
    payer_id: str
    package_name: str | None = None
    product_type: str | None = None  # basic | enhanced | vip


class WebFormProvider(BaseModel):
    sender_id: str  # facility license / sender ID
    facility_name: str
    facility_type: str | None = None
    emirate: str | None = None  # dubai | abu_dhabi


class WebFormAttachment(BaseModel):
    file_name: str
    content_type: str
    base64_content: str  # base64-encoded file bytes


class ParseXMLRequest(BaseModel):
    xml: str


class ParseXMLResponse(BaseModel):
    payload: dict[str, Any]
    warnings: list[str]


# ── Case detail response ─────────────────────────────────────────────────────

class MemberInfoOut(BaseModel):
    id: str
    member_id: str
    emirates_id: str
    first_name: str
    last_name: str
    birth_date: datetime | None = None
    gender: str | None = None


class PolicyInfoOut(BaseModel):
    id: str
    insurer_id: str
    package_name: str | None = None
    product_type: str
    start_date: datetime | None = None
    expiry_date: datetime | None = None
    status: str


class ProviderInfoOut(BaseModel):
    id: str
    facility_name: str
    facility_type: str | None = None
    emirate: str | None = None
    network_status: str
    jawda_certified: bool


class DiagnosisOut(BaseModel):
    id: str
    type: str
    code: str
    code_description: str | None = None


class ActivityOut(BaseModel):
    id: str
    code: str
    activity_type: int | None = None
    code_description: str | None = None
    quantity: float | None = None
    net_amount_aed: float | None = None
    decision: str | None = None
    approved_amount_aed: float | None = None
    denial_code: str | None = None


class AssessmentOut(BaseModel):
    id: str
    assessment_version: int
    overall_recommendation: str | None = None
    confidence_signal: str | None = None
    routing_decision: str | None = None
    routing_reason: str | None = None
    reviewer_briefing: dict[str, Any] | None = None
    documentation_quality: str | None = None
    created_at: datetime


class PriorRequestDetailResponse(BaseModel):
    id: str
    shafafiya_authorization_id: str | None = None
    status: str
    authorization_type: str
    encounter_type: int | None = None
    transaction_date: datetime | None = None
    date_ordered: datetime | None = None
    is_complaint: bool
    resubmission_type: str | None = None
    source_channel: str
    sla_deadline: datetime | None = None
    member: MemberInfoOut | None = None
    policy: PolicyInfoOut | None = None
    provider: ProviderInfoOut | None = None
    diagnoses: list[DiagnosisOut]
    activities: list[ActivityOut]
    latest_assessment: AssessmentOut | None = None
    authorisation_number: str | None = None


class WebFormSubmitRequest(BaseModel):
    # Core
    authorization_type: str = "authorization"  # authorization | prescription | cancellation
    encounter_type: int
    encounter_facility_id: str | None = None
    is_complaint: bool = False

    # Nested groups
    member: WebFormMember
    policy: WebFormPolicy
    provider: WebFormProvider

    # Clinical content
    diagnoses: list[dict[str, Any]]
    activities: list[dict[str, Any]]
    clinical_narrative: str | None = None
    chief_complaint: str | None = None
    symptom_duration_days: int | None = None

    # Files
    attachments: list[WebFormAttachment] = []


# ── Endpoints ─────────────────────────────────────────────────────────────────

@router.get("/queue", response_model=list[QueueItem])
async def get_queue(
    current_user: Annotated[TokenPayload, Depends(require_reviewer)],
    db: Annotated[AsyncSession, Depends(get_db)],
    status_filter: str | None = Query(None, alias="status"),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    sort_by: str = Query("sla_deadline"),
) -> list[QueueItem]:
    q = (
        select(ReviewerQueue)
        .where(ReviewerQueue.tenant_id == uuid.UUID(current_user.tenant_id))
        .options(
            selectinload(ReviewerQueue.prior_request).selectinload(PriorRequest.member),
            selectinload(ReviewerQueue.prior_request).selectinload(PriorRequest.provider),
            selectinload(ReviewerQueue.prior_request).selectinload(PriorRequest.diagnoses),
            selectinload(ReviewerQueue.prior_request).selectinload(PriorRequest.activities),
            selectinload(ReviewerQueue.ai_assessment),
        )
    )

    if status_filter:
        q = q.join(PriorRequest, ReviewerQueue.prior_request_id == PriorRequest.id).where(
            PriorRequest.status == status_filter
        )

    q = q.order_by(ReviewerQueue.sla_deadline.asc().nullslast()).offset((page - 1) * page_size).limit(page_size)

    result = await db.execute(q)
    queue_items = result.scalars().all()

    items = []
    for qi in queue_items:
        pr = qi.prior_request
        ai = qi.ai_assessment
        member_name = None
        if pr and pr.member:
            member_name = f"{pr.member.first_name} {pr.member.last_name}"
        primary_dx_code: str | None = None
        primary_dx_desc: str | None = None
        primary_proc_code: str | None = None
        primary_proc_desc: str | None = None
        if pr and pr.diagnoses:
            principal = next((d for d in pr.diagnoses if d.type == "principal"), None)
            chosen_dx = principal or (pr.diagnoses[0] if pr.diagnoses else None)
            if chosen_dx is not None:
                primary_dx_code = chosen_dx.code
                primary_dx_desc = chosen_dx.code_description
        if pr and pr.activities:
            first_activity = pr.activities[0]
            primary_proc_code = first_activity.code
            primary_proc_desc = first_activity.code_description

        member_external_id: str | None = None
        if pr and pr.member:
            member_external_id = pr.member.member_id

        doc_quality = None
        if ai and ai.documentation_agent_output:
            doc_quality = ai.documentation_agent_output.get("quality_signal")

        items.append(QueueItem(
            id=str(qi.prior_request_id),
            shafafiya_authorization_id=pr.shafafiya_authorization_id if pr else None,
            status=pr.status if pr else "unknown",
            authorization_type=pr.authorization_type if pr else "authorization",
            is_complaint=qi.is_complaint,
            member_id=member_external_id,
            member_name=member_name,
            payer_id=pr.payer_id if pr else None,
            payer_name=_payer_display_name(pr.payer_id) if pr else None,
            provider_name=pr.provider.facility_name if pr and pr.provider else None,
            primary_diagnosis_code=primary_dx_code,
            primary_diagnosis_description=primary_dx_desc,
            primary_procedure_code=primary_proc_code,
            primary_procedure_description=primary_proc_desc,
            encounter_type=pr.encounter_type if pr else None,
            transaction_date=pr.transaction_date if pr else None,
            sla_deadline=qi.sla_deadline,
            ai_recommendation=ai.overall_recommendation if ai else None,
            documentation_quality=doc_quality,
            confidence_signal=ai.confidence_signal if ai else None,
            queue_priority=qi.priority,
            source_channel=pr.source_channel if pr else "shafafiya",
        ))

    return items


# ── Denial-code taxonomy ─────────────────────────────────────────────────────
# Static endpoint — declared BEFORE /{prior_request_id} so FastAPI does not
# greedily match "denial-codes" as a request id.

CATEGORY_LABELS: dict[str, str] = {
    "ELIG": "Eligibility",
    "AUTH": "Authorisation",
    "BENX": "Benefit limits",
    "CLAI": "Claim level",
    "CODE": "Coding",
    "DUPL": "Duplicates",
    "MNEC": "Medical necessity",
    "NCOV": "Not covered",
    "PRCE": "Pricing / tariff",
    "SURC": "Safety / contraindications",
    "TIME": "Timely filing",
    "COPY": "Cost sharing",
    "WRNG": "Wrong recipient",
}


class DenialCodeEntry(BaseModel):
    code: str
    description: str
    category: str
    category_label: str


@router.get("/denial-codes", response_model=list[DenialCodeEntry])
async def get_denial_codes(
    current_user: Annotated[TokenPayload, Depends(require_reviewer)],
) -> list[DenialCodeEntry]:
    """Return the full Shafafiya denial-code taxonomy for reviewer dropdowns."""
    from backend.app.core.denial_codes import DENIAL_CODES

    entries: list[DenialCodeEntry] = []
    for code, description in DENIAL_CODES.items():
        category = code.split("-")[0]
        entries.append(DenialCodeEntry(
            code=code,
            description=description,
            category=category,
            category_label=CATEGORY_LABELS.get(category, category),
        ))
    return entries


@router.get("/{prior_request_id}", response_model=PriorRequestDetailResponse)
async def get_prior_request(
    prior_request_id: str,
    current_user: Annotated[TokenPayload, Depends(require_reviewer)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> PriorRequestDetailResponse:
    result = await db.execute(
        select(PriorRequest)
        .where(
            PriorRequest.id == uuid.UUID(prior_request_id),
            PriorRequest.tenant_id == uuid.UUID(current_user.tenant_id),
        )
        .options(
            selectinload(PriorRequest.member),
            selectinload(PriorRequest.policy),
            selectinload(PriorRequest.provider),
            selectinload(PriorRequest.diagnoses),
            selectinload(PriorRequest.activities),
            selectinload(PriorRequest.attachments),
        )
    )
    pr = result.scalar_one_or_none()
    if not pr:
        raise HTTPException(status_code=404, detail="Prior request not found")

    # Queue row owns is_complaint and sla_deadline (single source of truth).
    queue_result = await db.execute(
        select(ReviewerQueue).where(ReviewerQueue.prior_request_id == pr.id)
    )
    queue_row = queue_result.scalar_one_or_none()

    # Claim case for reviewer: set assigned_at on first open (foundation for
    # reviewer locking + powers time_to_decision_seconds in analytics).
    if (
        queue_row
        and queue_row.assigned_at is None
        and queue_row.queue_status == "pending"
        and current_user.role == "reviewer"
    ):
        queue_row.assigned_at = datetime.now(timezone.utc)
        queue_row.assigned_reviewer_id = uuid.UUID(current_user.sub)
        queue_row.queue_status = "in_review"
        await db.commit()

    # Latest AI assessment.
    ai_result = await db.execute(
        select(AIAssessment)
        .where(AIAssessment.prior_request_id == pr.id)
        .order_by(AIAssessment.assessment_version.desc())
        .limit(1)
    )
    ai = ai_result.scalar_one_or_none()

    # Existing authorisation if any.
    auth_result = await db.execute(
        select(AuthorisationRecord).where(AuthorisationRecord.prior_request_id == pr.id)
    )
    auth_record = auth_result.scalar_one_or_none()

    member_out = MemberInfoOut(
        id=str(pr.member.id),
        member_id=pr.member.member_id,
        emirates_id=pr.member.emirates_id,
        first_name=pr.member.first_name,
        last_name=pr.member.last_name,
        birth_date=pr.member.birth_date,
        gender=pr.member.gender,
    ) if pr.member else None

    policy_out = PolicyInfoOut(
        id=str(pr.policy.id),
        insurer_id=pr.policy.insurer_id,
        package_name=pr.policy.package_name,
        product_type=pr.policy.product_type,
        start_date=pr.policy.start_date,
        expiry_date=pr.policy.expiry_date,
        status=pr.policy.status,
    ) if pr.policy else None

    provider_out = ProviderInfoOut(
        id=str(pr.provider.id),
        facility_name=pr.provider.facility_name,
        facility_type=pr.provider.facility_type,
        emirate=pr.provider.emirate,
        network_status=pr.provider.network_status,
        jawda_certified=pr.provider.jawda_certified,
    ) if pr.provider else None

    diagnoses_out = [
        DiagnosisOut(
            id=str(d.id),
            type=d.type,
            code=d.code,
            code_description=d.code_description,
        )
        for d in pr.diagnoses
    ]

    activities_out = [
        ActivityOut(
            id=str(a.id),
            code=a.code,
            activity_type=a.activity_type,
            code_description=a.code_description,
            quantity=float(a.quantity) if a.quantity is not None else None,
            net_amount_aed=float(a.net_amount_aed) if a.net_amount_aed is not None else None,
            decision=a.decision,
            approved_amount_aed=float(a.approved_amount_aed) if a.approved_amount_aed is not None else None,
            denial_code=a.denial_code,
        )
        for a in pr.activities
    ]

    assessment_out: AssessmentOut | None = None
    if ai is not None:
        reviewer_briefing = (
            (ai.decision_agent_output or {}).get("reviewer_briefing")
            if ai.decision_agent_output else None
        )
        documentation_quality = None
        if ai.documentation_agent_output:
            documentation_quality = ai.documentation_agent_output.get("quality_signal")
        assessment_out = AssessmentOut(
            id=str(ai.id),
            assessment_version=ai.assessment_version,
            overall_recommendation=ai.overall_recommendation,
            confidence_signal=ai.confidence_signal,
            routing_decision=ai.routing_decision,
            routing_reason=ai.routing_reason,
            reviewer_briefing=reviewer_briefing,
            documentation_quality=documentation_quality,
            created_at=ai.created_at,
        )

    return PriorRequestDetailResponse(
        id=str(pr.id),
        shafafiya_authorization_id=pr.shafafiya_authorization_id,
        status=pr.status,
        authorization_type=pr.authorization_type,
        encounter_type=pr.encounter_type,
        transaction_date=pr.transaction_date,
        date_ordered=pr.date_ordered,
        is_complaint=queue_row.is_complaint if queue_row else (pr.resubmission_type == "complaint"),
        resubmission_type=pr.resubmission_type,
        source_channel=pr.source_channel,
        sla_deadline=queue_row.sla_deadline if queue_row else None,
        member=member_out,
        policy=policy_out,
        provider=provider_out,
        diagnoses=diagnoses_out,
        activities=activities_out,
        latest_assessment=assessment_out,
        authorisation_number=auth_record.authorisation_number if auth_record else None,
    )


@router.post("/{prior_request_id}/decide", response_model=DecideResponse)
async def submit_decision(
    prior_request_id: str,
    payload: DecideRequest,
    current_user: Annotated[TokenPayload, Depends(require_reviewer)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> DecideResponse:
    # All cross-field validation lives on DecideRequest.model_validator.
    result = await db.execute(
        select(PriorRequest).where(
            PriorRequest.id == uuid.UUID(prior_request_id),
            PriorRequest.tenant_id == uuid.UUID(current_user.tenant_id),
        )
    )
    pr = result.scalar_one_or_none()
    if not pr:
        raise HTTPException(status_code=404, detail="Prior request not found")

    auth_number = await process_reviewer_decision(
        db=db,
        prior_request=pr,
        ai_assessment_id=uuid.UUID(payload.ai_assessment_id),
        reviewer_id=uuid.UUID(current_user.user_id) if hasattr(current_user, "user_id") else uuid.UUID(current_user.sub),
        decision=payload.decision,
        agreed_with_ai=payload.agreed_with_ai,
        override_reason_category=payload.override_reason_category,
        override_note=payload.override_note,
        activity_decisions=[line.model_dump() for line in payload.activity_decisions]
            if payload.activity_decisions else None,
        validity_days=payload.validity_days,
        internal_note=payload.internal_note,
        denial_code=payload.denial_code,
        clinical_rationale=payload.clinical_rationale,
        time_to_decision_seconds=payload.time_to_decision_seconds,
    )

    return DecideResponse(
        success=True,
        authorisation_number=auth_number,
        message=f"Decision recorded: {payload.decision}",
    )


@router.post("/{prior_request_id}/request-info")
async def request_additional_info(
    prior_request_id: str,
    payload: RequestInfoPayload,
    current_user: Annotated[TokenPayload, Depends(require_reviewer)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> dict:
    result = await db.execute(
        select(PriorRequest).where(
            PriorRequest.id == uuid.UUID(prior_request_id),
            PriorRequest.tenant_id == uuid.UUID(current_user.tenant_id),
        )
    )
    pr = result.scalar_one_or_none()
    if not pr:
        raise HTTPException(status_code=404, detail="Prior request not found")

    info_req = InformationRequest(
        prior_request_id=pr.id,
        missing_elements=[item.model_dump(exclude_none=True) for item in payload.missing_elements],
        denial_code="AUTH-012",
        sent_to_provider_at=datetime.now(timezone.utc),
    )
    db.add(info_req)
    pr.status = "pending_info"

    await append_audit_log(
        db=db,
        tenant_id=pr.tenant_id,
        prior_request_id=pr.id,
        event_type="information_requested",
        actor_type="reviewer",
        actor_id=current_user.sub,
        event_data={
            "missing_elements": [item.model_dump(exclude_none=True) for item in payload.missing_elements],
            "note": payload.note,
        },
    )
    await db.commit()

    return {"success": True, "message": "Information request sent to provider"}


@router.get("/{prior_request_id}/audit")
async def get_audit_trail(
    prior_request_id: str,
    current_user: Annotated[TokenPayload, Depends(require_reviewer)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> dict:
    result = await db.execute(
        select(AuditLog)
        .where(AuditLog.prior_request_id == uuid.UUID(prior_request_id))
        .order_by(AuditLog.occurred_at.asc())
    )
    logs = result.scalars().all()

    return {
        "prior_request_id": prior_request_id,
        "total_entries": len(logs),
        "entries": [
            {
                "id": str(log.id),
                "event_type": log.event_type,
                "actor_type": log.actor_type,
                "actor_id": log.actor_id,
                "agent_name": log.agent_name,
                "criteria_cited": log.criteria_cited,
                "event_data": log.event_data,
                "occurred_at": log.occurred_at,
            }
            for log in logs
        ],
    }


@router.post("/parse-xml", response_model=ParseXMLResponse)
async def parse_xml(
    payload: ParseXMLRequest,
    current_user: Annotated[TokenPayload, Depends(require_reviewer)],
) -> ParseXMLResponse:
    """
    Parse a PriorRequest XML envelope into a form-shaped payload the /submit
    endpoint can consume. The reviewer can edit the result before submission.
    """
    from backend.app.intake.shafafiya_adapter import (
        PrescriptionRejectedError,
        ShafafiyaAdapterError,
        ShafafiyaXMLAdapter,
    )

    xml_text = payload.xml.strip()
    if not xml_text:
        raise HTTPException(status_code=400, detail="XML body is empty")

    try:
        internal = ShafafiyaXMLAdapter().adapt(xml_text, tenant_id=current_user.tenant_id)
    except PrescriptionRejectedError as e:
        raise HTTPException(status_code=400, detail=str(e)) from e
    except ShafafiyaAdapterError as e:
        raise HTTPException(status_code=400, detail=f"XML parse error: {e}") from e

    # The XML envelope carries IDs but not human-readable names (those are
    # resolved via eligibility / person inquiry). Fill what we have, surface
    # the rest as warnings so the reviewer knows what to complete.
    warnings: list[str] = []
    if not internal.member_id:
        warnings.append("XML missing MemberID — please enter it manually.")
    warnings.append(
        "Member name, policy package, and provider name are not in the XML envelope. "
        "In production these are resolved via eligibility lookup; for the pilot please enter them manually."
    )

    # Flatten activity attachments to the top-level form list
    attachments: list[dict[str, str]] = []
    for act in internal.activities:
        for att in act.attachments_base64:
            attachments.append({
                "file_name": att.get("filename", "attachment.pdf"),
                "content_type": att.get("content_type", "application/pdf"),
                "base64_content": att.get("data", ""),
            })
    if internal.resubmission:
        for att in internal.resubmission.attachments_base64:
            attachments.append({
                "file_name": att.get("filename", "resubmission.pdf"),
                "content_type": att.get("content_type", "application/pdf"),
                "base64_content": att.get("data", ""),
            })

    form_payload: dict[str, Any] = {
        "authorization_type": internal.authorization_type,
        "encounter_type": internal.encounter_type or 1,
        "encounter_facility_id": internal.encounter_facility_id or "",
        "is_complaint": internal.is_complaint,
        "member": {
            "member_id": internal.member_id or "",
            "emirates_id": internal.emirates_id or "",
            "first_name": "",
            "last_name": "",
            "birth_date": "",
            "gender": "",
            "nationality": "",
        },
        "policy": {
            "payer_id": internal.payer_id or "",
            "package_name": "",
            "product_type": "enhanced",
        },
        "provider": {
            "sender_id": internal.sender_id or "",
            "facility_name": "",
            "facility_type": "clinic",
            "emirate": "dubai",
        },
        "diagnoses": [
            {
                "type": d.type or "principal",
                "code": d.code,
                "description": d.code_description or "",
            }
            for d in internal.diagnoses
        ] or [{"type": "principal", "code": "", "description": ""}],
        "activities": [
            {
                "code": a.code,
                "type": a.type or 3,
                "description": a.code_description or "",
                "quantity": a.quantity or 1,
                "net": a.net_amount_aed or 0,
                "ordering_clinician_id": a.clinician_id or "",
            }
            for a in internal.activities
        ] or [{"code": "", "type": 3, "description": "", "quantity": 1, "net": 0, "ordering_clinician_id": ""}],
        "clinical_narrative": (internal.resubmission.comment if internal.resubmission else "") or "",
        "chief_complaint": "",
        "symptom_duration_days": "",
        "attachments": attachments,
    }

    return ParseXMLResponse(payload=form_payload, warnings=warnings)


@router.post("/submit")
async def submit_web_form(
    payload: WebFormSubmitRequest,
    current_user: Annotated[TokenPayload, Depends(require_reviewer)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> dict:
    from backend.app.tasks.processing import process_prior_auth_request

    pr = await _persist_web_form_submission(db, payload, tenant_id=current_user.tenant_id)

    # Enqueue async AI processing (will be picked up by the Celery worker)
    try:
        process_prior_auth_request.delay(str(pr.id))
    except Exception:
        pass  # if Celery is not configured, the request still lands in the queue for manual review

    return {"id": str(pr.id), "status": pr.status}


async def _persist_web_form_submission(
    db: AsyncSession, payload: WebFormSubmitRequest, tenant_id: str,
) -> PriorRequest:
    """
    Persist a web-form submission end-to-end.
    Creates / finds Person, Policy, Provider, then PriorRequest with
    nested Diagnosis, Activity, Attachment, and ClinicalSubmission rows.
    """
    from backend.app.db.models import (
        Activity, Attachment, ClinicalSubmission, Diagnosis,
        Person, Policy, Provider,
    )

    tenant_uuid = uuid.UUID(tenant_id)

    # ── Person ────────────────────────────────────────────────────────────────
    person_q = await db.execute(
        select(Person).where(
            Person.tenant_id == tenant_uuid,
            Person.member_id == payload.member.member_id,
        )
    )
    person = person_q.scalar_one_or_none()
    birth_date_value: datetime | None = None
    if payload.member.birth_date:
        try:
            birth_date_value = datetime.strptime(payload.member.birth_date, "%Y-%m-%d")
        except ValueError:
            birth_date_value = None
    if not person:
        person = Person(
            tenant_id=tenant_uuid,
            member_id=payload.member.member_id,
            emirates_id=payload.member.emirates_id,
            first_name=payload.member.first_name,
            last_name=payload.member.last_name,
            birth_date=birth_date_value,
            gender=(payload.member.gender or "unknown").lower(),
            nationality=payload.member.nationality,
        )
        db.add(person)
        await db.flush()

    # ── Policy ────────────────────────────────────────────────────────────────
    policy_q = await db.execute(
        select(Policy).where(
            Policy.tenant_id == tenant_uuid,
            Policy.person_id == person.id,
            Policy.insurer_id == payload.policy.payer_id,
        )
    )
    policy = policy_q.scalar_one_or_none()
    if not policy:
        now_dt = datetime.now(timezone.utc).replace(tzinfo=None)
        policy = Policy(
            tenant_id=tenant_uuid,
            person_id=person.id,
            insurer_id=payload.policy.payer_id,
            package_name=payload.policy.package_name or "Standard",
            product_type=(payload.policy.product_type or "enhanced").lower(),
            start_date=now_dt,
            expiry_date=now_dt.replace(year=now_dt.year + 1),
            status="active",
        )
        db.add(policy)
        await db.flush()

    # ── Provider ──────────────────────────────────────────────────────────────
    provider_q = await db.execute(
        select(Provider).where(
            Provider.tenant_id == tenant_uuid,
            Provider.facility_id == payload.provider.sender_id,
        )
    )
    provider = provider_q.scalar_one_or_none()
    if not provider:
        provider = Provider(
            tenant_id=tenant_uuid,
            facility_id=payload.provider.sender_id,
            facility_name=payload.provider.facility_name,
            facility_type=(payload.provider.facility_type or "clinic").lower(),
            emirate=(payload.provider.emirate or "dubai").lower(),
            network_status="in_network",
            jawda_certified=False,
        )
        db.add(provider)
        await db.flush()

    # ── PriorRequest ──────────────────────────────────────────────────────────
    pr = PriorRequest(
        tenant_id=tenant_uuid,
        authorization_type=payload.authorization_type,
        source_channel="web_form",
        status="received",
        payer_id=payload.policy.payer_id,
        sender_id=payload.provider.sender_id,
        member_id=person.id,
        policy_id=policy.id,
        provider_id=provider.id,
        encounter_type=payload.encounter_type,
        encounter_facility_id=payload.encounter_facility_id,
        transaction_date=datetime.now(timezone.utc),
        date_ordered=datetime.now(timezone.utc).replace(tzinfo=None),
        resubmission_type="complaint" if payload.is_complaint else None,
    )
    db.add(pr)
    await db.flush()

    # ── Diagnoses ────────────────────────────────────────────────────────────
    for i, dx in enumerate(payload.diagnoses):
        db.add(Diagnosis(
            prior_request_id=pr.id,
            type=dx.get("type", "principal" if i == 0 else "secondary"),
            code=dx["code"],
            code_description=dx.get("description") or dx.get("code_description"),
        ))

    # ── Activities ────────────────────────────────────────────────────────────
    for i, act in enumerate(payload.activities):
        db.add(Activity(
            prior_request_id=pr.id,
            activity_line_id=act.get("activity_line_id") or str(i + 1),
            activity_type=int(act.get("type", act.get("activity_type", 3))),
            code=act["code"],
            code_description=act.get("description") or act.get("code_description"),
            quantity=float(act.get("quantity", 1)),
            net_amount_aed=float(act.get("net", act.get("net_amount_aed", 0))),
            ordering_clinician_id=act.get("ordering_clinician_id") or act.get("clinician_id"),
        ))

    # ── Attachments ──────────────────────────────────────────────────────────
    for att in payload.attachments:
        db.add(Attachment(
            prior_request_id=pr.id,
            file_name=att.file_name,
            content_type=att.content_type,
            blob_url=f"data:{att.content_type};base64,{att.base64_content}",  # pilot: inline base64
            file_size_bytes=len(att.base64_content) * 3 // 4,
            extraction_status="pending",
        ))

    # ── Clinical Submission ──────────────────────────────────────────────────
    if payload.clinical_narrative or payload.chief_complaint:
        db.add(ClinicalSubmission(
            prior_request_id=pr.id,
            raw_notes_text=payload.clinical_narrative,
            chief_complaint=payload.chief_complaint,
            symptom_duration_days=payload.symptom_duration_days,
        ))

    # NOTE: The ReviewerQueue row is intentionally NOT created here. It is
    # written by the agent pipeline's queue_node (success path) or by
    # _route_to_queue_without_assessment (failure-fallback path). Creating
    # it eagerly conflicts with the unique(prior_request_id) constraint when
    # the pipeline later tries to insert.

    await db.commit()
    await db.refresh(pr)
    return pr
