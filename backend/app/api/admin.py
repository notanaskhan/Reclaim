import uuid
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.core.auth import TokenPayload, require_admin
from backend.app.core.config import get_settings
from backend.app.core.database import get_db
from backend.app.db.models import BenefitSchedule, ClinicalCriteria, Tenant, User
from backend.app.core.auth import hash_password

router = APIRouter(prefix="/admin", tags=["admin"])
settings = get_settings()


class OnboardTenantRequest(BaseModel):
    name: str
    license_id: str
    type: str  # TPA | insurer
    emirate: str  # dubai | abu_dhabi
    admin_email: str
    admin_name: str
    admin_password: str


class BenefitScheduleUpsert(BaseModel):
    insurer_id: str
    product_type: str
    schedules: list[dict[str, Any]]


class CriteriaUpsert(BaseModel):
    source_layer: str
    source_document: str | None = None
    source_section: str | None = None
    source_version: str | None = None
    procedure_codes: list[str] | None = None
    diagnosis_codes: list[str] | None = None
    criterion_text: str
    criterion_type: str


@router.post("/tenants")
async def onboard_tenant(
    payload: OnboardTenantRequest,
    current_user: Annotated[TokenPayload, Depends(require_admin)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> dict:
    # Check license_id uniqueness
    existing = await db.execute(select(Tenant).where(Tenant.license_id == payload.license_id))
    if existing.scalar_one_or_none():
        raise HTTPException(status_code=409, detail="Tenant with this license_id already exists")

    tenant = Tenant(
        name=payload.name,
        license_id=payload.license_id,
        type=payload.type,
        emirate=payload.emirate,
        active=True,
    )
    db.add(tenant)
    await db.flush()

    admin_user = User(
        tenant_id=tenant.id,
        email=payload.admin_email,
        name=payload.admin_name,
        hashed_password=hash_password(payload.admin_password),
        role="admin",
        active=True,
    )
    db.add(admin_user)
    await db.commit()

    return {"tenant_id": str(tenant.id), "admin_user_id": str(admin_user.id)}


@router.put("/benefit-schedules")
async def update_benefit_schedules(
    payload: BenefitScheduleUpsert,
    current_user: Annotated[TokenPayload, Depends(require_admin)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> dict:
    from datetime import datetime
    count = 0
    for sched in payload.schedules:
        bs = BenefitSchedule(
            tenant_id=uuid.UUID(current_user.tenant_id),
            insurer_id=payload.insurer_id,
            product_type=payload.product_type,
            activity_code=sched["activity_code"],
            activity_type=sched.get("activity_type"),
            covered=sched.get("covered", True),
            annual_limit_aed=sched.get("annual_limit_aed"),
            visit_limit=sched.get("visit_limit"),
            waiting_period_days=sched.get("waiting_period_days", 0),
            requires_preauth=sched.get("requires_preauth", False),
            mandatory_tariff_rate=sched.get("mandatory_tariff_rate"),
            contract_multiplier=sched.get("contract_multiplier"),
            effective_date=datetime.fromisoformat(sched["effective_date"]),
            expiry_date=datetime.fromisoformat(sched["expiry_date"]) if sched.get("expiry_date") else None,
        )
        db.add(bs)
        count += 1

    await db.commit()
    return {"message": f"Upserted {count} benefit schedule entries"}


@router.post("/criteria")
async def add_criteria(
    payload: CriteriaUpsert,
    current_user: Annotated[TokenPayload, Depends(require_admin)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> dict:
    criterion = ClinicalCriteria(
        source_layer=payload.source_layer,
        source_document=payload.source_document,
        source_section=payload.source_section,
        source_version=payload.source_version,
        procedure_codes=payload.procedure_codes,
        diagnosis_codes=payload.diagnosis_codes,
        criterion_text=payload.criterion_text,
        criterion_type=payload.criterion_type,
        active=True,
    )
    db.add(criterion)
    await db.flush()

    # Enqueue embedding generation
    from backend.app.tasks.processing import generate_criterion_embedding
    generate_criterion_embedding.delay(str(criterion.id))

    await db.commit()
    return {"criterion_id": str(criterion.id), "status": "embedding_queued"}


@router.get("/shafafiya/status")
async def shafafiya_status(
    current_user: Annotated[TokenPayload, Depends(require_admin)],
) -> dict:
    return {
        "connector": "disconnected",
        "staging_url": settings.shafafiya_base_url,
        "sender_id": settings.shafafiya_sender_id or "not configured",
        "poll_interval_auth_seconds": settings.shafafiya_poll_interval_auth,
        "note": "Connect to Shafafiya staging endpoint after vendor registration with DoH",
    }
