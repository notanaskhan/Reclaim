import uuid
from datetime import datetime, timedelta, timezone
from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy import case, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.core.auth import TokenPayload, require_reviewer
from backend.app.core.database import get_db
from backend.app.db.models import (
    AIAssessment,
    PriorRequest,
    ReviewerDecision,
    ReviewerQueue,
)

router = APIRouter(prefix="/analytics", tags=["analytics"])


@router.get("/dashboard")
async def dashboard_stats(
    current_user: Annotated[TokenPayload, Depends(require_reviewer)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> dict:
    tenant_id = uuid.UUID(current_user.tenant_id)
    now = datetime.now(timezone.utc)
    today_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
    seven_days_ago = now - timedelta(days=7)
    thirty_days_ago = now - timedelta(days=30)

    # ── Today's outcome distribution (includes partial) ──────────────────────
    today_result = await db.execute(
        select(
            func.count().label("total"),
            func.sum(case((PriorRequest.status == "approved", 1), else_=0)).label("approved"),
            func.sum(case((PriorRequest.status == "partial", 1), else_=0)).label("partial"),
            func.sum(case((PriorRequest.status == "rejected", 1), else_=0)).label("rejected"),
            func.sum(case((PriorRequest.status == "pending_info", 1), else_=0)).label("pending_info"),
        ).where(
            PriorRequest.tenant_id == tenant_id,
            PriorRequest.created_at >= today_start,
        )
    )
    today = today_result.one()

    # ── 7-day average daily volume ───────────────────────────────────────────
    week_result = await db.execute(
        select(func.count()).where(
            PriorRequest.tenant_id == tenant_id,
            PriorRequest.created_at >= seven_days_ago,
        )
    )
    week_total = week_result.scalar() or 0
    seven_day_avg = round(week_total / 7, 1)

    # ── Queue depth (pending + in_review) ────────────────────────────────────
    queue_result = await db.execute(
        select(func.count()).where(
            ReviewerQueue.tenant_id == tenant_id,
            ReviewerQueue.queue_status.in_(["pending", "in_review"]),
        )
    )
    queue_depth = queue_result.scalar() or 0

    # ── Pending review (pending only — not yet picked up) ────────────────────
    pending_result = await db.execute(
        select(func.count()).where(
            ReviewerQueue.tenant_id == tenant_id,
            ReviewerQueue.queue_status == "pending",
        )
    )
    pending_review = pending_result.scalar() or 0

    # ── SLA: breached count + compliance rate ────────────────────────────────
    sla_result = await db.execute(
        select(
            func.count().label("total_active"),
            func.sum(case((ReviewerQueue.sla_deadline < now, 1), else_=0)).label("breached"),
        ).where(
            ReviewerQueue.tenant_id == tenant_id,
            ReviewerQueue.queue_status.in_(["pending", "in_review"]),
        )
    )
    sla = sla_result.one()
    sla_total = sla.total_active or 0
    sla_breached = sla.breached or 0
    sla_compliance = round((sla_total - sla_breached) / sla_total, 3) if sla_total else 1.0

    # ── Avg turnaround time (received → reviewer decision, last 30 days) ─────
    tat_result = await db.execute(
        select(
            func.avg(
                func.extract("epoch", ReviewerDecision.reviewed_at)
                - func.extract("epoch", PriorRequest.created_at)
            ).label("avg_tat_seconds")
        )
        .join(PriorRequest, ReviewerDecision.prior_request_id == PriorRequest.id)
        .where(
            PriorRequest.tenant_id == tenant_id,
            ReviewerDecision.reviewed_at >= thirty_days_ago,
            ReviewerDecision.reviewed_at.is_not(None),
        )
    )
    avg_tat_seconds = tat_result.scalar() or 0
    avg_tat_minutes = round(avg_tat_seconds / 60, 1) if avg_tat_seconds else 0.0

    # ── AI agreement rate (last 30 days, decimal 0-1) ────────────────────────
    agreement_result = await db.execute(
        select(
            func.count().label("total"),
            func.sum(case((ReviewerDecision.agreed_with_ai == True, 1), else_=0)).label("agreed"),  # noqa: E712
        )
        .join(PriorRequest, ReviewerDecision.prior_request_id == PriorRequest.id)
        .where(
            PriorRequest.tenant_id == tenant_id,
            ReviewerDecision.reviewed_at >= thirty_days_ago,
        )
    )
    agreement = agreement_result.one()
    agreement_rate = round(agreement.agreed / agreement.total, 3) if agreement.total else 0.0

    # ── Avg AI processing latency ────────────────────────────────────────────
    latency_result = await db.execute(
        select(func.avg(AIAssessment.total_latency_ms))
        .join(PriorRequest, AIAssessment.prior_request_id == PriorRequest.id)
        .where(
            PriorRequest.tenant_id == tenant_id,
            AIAssessment.created_at >= thirty_days_ago,
            AIAssessment.total_latency_ms.is_not(None),
        )
    )
    avg_latency = latency_result.scalar() or 0

    return {
        # Operational pulse
        "queue_depth": queue_depth,
        "pending_review": pending_review,
        "avg_tat_minutes": avg_tat_minutes,
        "sla_breached_count": sla_breached,
        "sla_compliance": sla_compliance,  # decimal 0-1
        # Volume
        "requests_today": today.total or 0,
        "seven_day_avg": seven_day_avg,
        # Outcome distribution (today)
        "approved_today": today.approved or 0,
        "partial_today": today.partial or 0,
        "rejected_today": today.rejected or 0,
        "pending_info_today": today.pending_info or 0,
        # AI
        "ai_agreement_rate": agreement_rate,  # decimal 0-1
        "avg_processing_time_ms": int(avg_latency),
    }


@router.get("/denial-patterns")
async def denial_patterns(
    current_user: Annotated[TokenPayload, Depends(require_reviewer)],
    db: Annotated[AsyncSession, Depends(get_db)],
    days: int = Query(30, ge=1, le=365),
) -> list[dict]:
    from backend.app.db.models import Activity

    since = datetime.now(timezone.utc) - timedelta(days=days)
    result = await db.execute(
        select(
            Activity.denial_code,
            func.count().label("count"),
        )
        .join(PriorRequest, Activity.prior_request_id == PriorRequest.id)
        .where(
            PriorRequest.tenant_id == uuid.UUID(current_user.tenant_id),
            Activity.denial_code.is_not(None),
            Activity.created_at >= since,
        )
        .group_by(Activity.denial_code)
        .order_by(func.count().desc())
        .limit(20)
    )
    rows = result.all()
    total = sum(r.count for r in rows)

    return [
        {
            "denial_code": r.denial_code,
            "category": r.denial_code.split("-")[0] if r.denial_code and "-" in r.denial_code else "OTHER",
            "count": r.count,
            "percentage": round(r.count / total, 3) if total else 0.0,  # decimal 0-1
        }
        for r in rows
    ]


@router.get("/ai-accuracy")
async def ai_accuracy(
    current_user: Annotated[TokenPayload, Depends(require_reviewer)],
    db: Annotated[AsyncSession, Depends(get_db)],
    days: int = Query(30, ge=1, le=365),
) -> dict:
    since = datetime.now(timezone.utc) - timedelta(days=days)

    result = await db.execute(
        select(
            func.count().label("total"),
            func.sum(case((ReviewerDecision.agreed_with_ai == True, 1), else_=0)).label("agreed"),  # noqa: E712
            func.avg(ReviewerDecision.time_to_decision_seconds).label("avg_time"),
        )
        .join(PriorRequest, ReviewerDecision.prior_request_id == PriorRequest.id)
        .where(
            PriorRequest.tenant_id == uuid.UUID(current_user.tenant_id),
            ReviewerDecision.reviewed_at >= since,
        )
    )
    row = result.one()

    # Override categories breakdown
    category_result = await db.execute(
        select(
            ReviewerDecision.override_reason_category,
            func.count().label("count"),
        )
        .join(PriorRequest, ReviewerDecision.prior_request_id == PriorRequest.id)
        .where(
            PriorRequest.tenant_id == uuid.UUID(current_user.tenant_id),
            ReviewerDecision.reviewed_at >= since,
            ReviewerDecision.agreed_with_ai == False,  # noqa: E712
            ReviewerDecision.override_reason_category.is_not(None),
        )
        .group_by(ReviewerDecision.override_reason_category)
    )
    override_by_category = {r.override_reason_category: r.count for r in category_result.all()}

    total = row.total or 0
    agreed = row.agreed or 0

    return {
        "total_reviewed": total,
        "agreed_with_ai": agreed,
        "agreement_rate": round(agreed / total, 3) if total else 0.0,  # decimal 0-1
        "override_by_category": override_by_category,
        "avg_time_to_decision_seconds": round(row.avg_time or 0, 1),
    }


@router.get("/trends")
async def trends(
    current_user: Annotated[TokenPayload, Depends(require_reviewer)],
    db: Annotated[AsyncSession, Depends(get_db)],
    days: int = Query(7, ge=1, le=90),
) -> list[dict]:
    tenant_id = uuid.UUID(current_user.tenant_id)
    since = datetime.now(timezone.utc) - timedelta(days=days)

    result = await db.execute(
        select(
            func.date_trunc("day", PriorRequest.created_at).label("date"),
            func.count().label("total"),
            func.sum(case((PriorRequest.status == "approved", 1), else_=0)).label("approved"),
            func.sum(case((PriorRequest.status == "partial", 1), else_=0)).label("partial"),
            func.sum(case((PriorRequest.status == "rejected", 1), else_=0)).label("rejected"),
            func.sum(case((PriorRequest.status == "pending_info", 1), else_=0)).label("pending_info"),
        )
        .where(PriorRequest.tenant_id == tenant_id, PriorRequest.created_at >= since)
        .group_by(func.date_trunc("day", PriorRequest.created_at))
        .order_by(func.date_trunc("day", PriorRequest.created_at))
    )
    rows = result.all()

    return [
        {
            "date": row.date.strftime("%Y-%m-%d") if row.date else None,
            "total_requests": row.total,
            "approved": row.approved or 0,
            "partial": row.partial or 0,
            "rejected": row.rejected or 0,
            "pending_info": row.pending_info or 0,
            "approval_rate": round(row.approved / row.total, 3) if row.total else 0.0,  # decimal 0-1
            "denial_rate": round(row.rejected / row.total, 3) if row.total else 0.0,
            "pending_info_rate": round(row.pending_info / row.total, 3) if row.total else 0.0,
        }
        for row in rows
    ]
