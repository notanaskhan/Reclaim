"""
Decision service — processes reviewer decisions, creates authorisation records,
updates prior_request status, writes to audit_log.
Append-only on reviewer_decisions and audit_logs.
"""

import uuid
from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.db.models import (
    AIAssessment,
    Activity,
    AuthorisationRecord,
    PriorRequest,
    ReviewerDecision,
    ReviewerQueue,
)
from backend.app.services.audit import append_audit_log


def _generate_auth_number() -> str:
    """Generate eAuth_XXXXX format authorisation number."""
    import random
    import string
    suffix = "".join(random.choices(string.ascii_uppercase + string.digits, k=8))
    return f"eAuth_{suffix}"


async def process_reviewer_decision(
    db: AsyncSession,
    prior_request: PriorRequest,
    ai_assessment_id: uuid.UUID,
    reviewer_id: uuid.UUID,
    decision: str,
    agreed_with_ai: bool,
    override_reason_category: str | None,
    override_note: str | None,
    activity_decisions: list[dict] | None = None,
    validity_days: int = 60,
    internal_note: str | None = None,
    denial_code: str | None = None,
    clinical_rationale: str | None = None,
    time_to_decision_seconds: int | None = None,
) -> str | None:
    """
    Record a reviewer decision. Returns authorisation_number if decision is
    full_auth or partial_auth, else None.

    Reviewer-supplied per-activity decisions (when provided) take precedence
    over the AI-suggested activity_decisions for the resulting
    AuthorisationRecord and Activity row updates. validity_days controls the
    auth record's valid_to. denial_code + clinical_rationale capture the
    reviewer's reasoning when decision == "rejected".
    """
    now = datetime.now(timezone.utc)

    # Combine reviewer-supplied notes/rejection-rationale into override_note
    # (we keep the schema small; richer fields can be added with a migration
    # later if reporting needs them).
    extra_note_parts: list[str] = []
    if internal_note and internal_note.strip():
        extra_note_parts.append(f"[internal] {internal_note.strip()}")
    if clinical_rationale and clinical_rationale.strip():
        extra_note_parts.append(f"[clinical] {clinical_rationale.strip()}")
    if denial_code:
        extra_note_parts.append(f"[denial_code] {denial_code}")
    combined_note = override_note or ""
    if extra_note_parts:
        combined_note = (combined_note + "\n" if combined_note else "") + "\n".join(extra_note_parts)
    combined_note = combined_note or None

    # 1. Compute time_to_decision from assigned_at (server-side, authoritative).
    #    Fall back to frontend-provided value if assigned_at was never set.
    queue_for_timing = await db.execute(
        select(ReviewerQueue).where(ReviewerQueue.prior_request_id == prior_request.id)
    )
    queue_timing = queue_for_timing.scalar_one_or_none()
    computed_ttd: int | None = None
    if queue_timing and queue_timing.assigned_at:
        computed_ttd = max(int((now - queue_timing.assigned_at).total_seconds()), 1)
    effective_ttd = computed_ttd or time_to_decision_seconds

    # 2. Record reviewer decision (append-only)
    decision_record = ReviewerDecision(
        prior_request_id=prior_request.id,
        ai_assessment_id=ai_assessment_id,
        reviewer_id=reviewer_id,
        reviewed_at=now,
        decision=decision,
        agreed_with_ai=agreed_with_ai,
        override_reason_category=override_reason_category,
        override_note=combined_note,
        time_to_decision_seconds=effective_ttd,
    )
    db.add(decision_record)
    await db.flush()

    # 3. Map decision to prior_request status
    status_map = {
        "full_auth": "approved",
        "partial_auth": "partial",
        "pending_info": "pending_info",
        "rejected": "rejected",
    }
    prior_request.status = status_map[decision]

    # 4. Update reviewer queue (reuse the entry fetched for timing)
    if queue_timing:
        queue_timing.queue_status = "completed"
        queue_timing.completed_at = now

    authorisation_number = None

    # 5. Issue authorisation record for approved decisions
    if decision in ("full_auth", "partial_auth"):
        approved_activities: list[dict] = []
        denied_activities: list[dict] = []
        total_approved = 0.0

        # Reviewer-supplied per-line decisions take precedence.
        if activity_decisions:
            for line in activity_decisions:
                if line.get("decision") == "approved":
                    amt = float(line.get("approved_amount_aed") or 0)
                    approved_activities.append({
                        "activity_id": line["activity_id"],
                        "approved_amount_aed": amt,
                        "line_note": line.get("line_note"),
                    })
                    total_approved += amt
                else:
                    denied_activities.append({
                        "activity_id": line["activity_id"],
                        "denial_code": line.get("denial_code"),
                        "line_note": line.get("line_note"),
                    })
        else:
            # full_auth without explicit per-line input: approve all activities
            # at requested amounts.
            acts_result = await db.execute(
                select(Activity).where(Activity.prior_request_id == prior_request.id)
            )
            for act in acts_result.scalars().all():
                amt = float(act.net_amount_aed or 0)
                approved_activities.append({
                    "activity_id": str(act.id),
                    "approved_amount_aed": amt,
                })
                total_approved += amt

        authorisation_number = _generate_auth_number()
        auth_record = AuthorisationRecord(
            tenant_id=prior_request.tenant_id,
            prior_request_id=prior_request.id,
            reviewer_decision_id=decision_record.id,
            authorisation_number=authorisation_number,
            authorisation_status="active",
            approved_activities=approved_activities,
            total_approved_amount_aed=total_approved,
            patient_share_aed=0.0,
            valid_from=now,
            valid_to=now + timedelta(days=validity_days),
            issuing_reviewer_id=reviewer_id,
        )
        db.add(auth_record)

        # Update Activity rows from the resolved decisions
        acts_result = await db.execute(
            select(Activity).where(Activity.prior_request_id == prior_request.id)
        )
        act_map = {str(a.id): a for a in acts_result.scalars().all()}
        for line in approved_activities:
            act = act_map.get(line.get("activity_id", ""))
            if act:
                act.decision = "approved"
                act.approved_amount_aed = line.get("approved_amount_aed")
                act.prior_authorization_id = authorisation_number
        for line in denied_activities:
            act = act_map.get(line.get("activity_id", ""))
            if act:
                act.decision = "denied"
                act.approved_amount_aed = 0
                act.denial_code = line.get("denial_code")

    # 6. Write audit log (append-only)
    await append_audit_log(
        db=db,
        tenant_id=prior_request.tenant_id,
        prior_request_id=prior_request.id,
        event_type="reviewer_decided",
        actor_type="reviewer",
        actor_id=str(reviewer_id),
        event_data={
            "decision": decision,
            "agreed_with_ai": agreed_with_ai,
            "override_reason_category": override_reason_category,
            "authorisation_number": authorisation_number,
        },
    )

    if not agreed_with_ai and override_reason_category:
        await append_audit_log(
            db=db,
            tenant_id=prior_request.tenant_id,
            prior_request_id=prior_request.id,
            event_type="override_recorded",
            actor_type="reviewer",
            actor_id=str(reviewer_id),
            event_data={
                "override_reason_category": override_reason_category,
                "override_note": override_note,
                "ai_recommendation": None,  # populated at call site
                "reviewer_decision": decision,
            },
        )

    await db.commit()

    # 7. Enqueue Shafafiya upload (async, non-blocking)
    # Decision is read from the linked ReviewerDecision at build time —
    # do not pass it as an argument here.
    try:
        from backend.app.tasks.processing import upload_shafafiya_response
        upload_shafafiya_response.delay(str(prior_request.id))
    except Exception:
        pass  # Don't block the reviewer workflow if Celery is unavailable

    return authorisation_number
