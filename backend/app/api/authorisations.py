import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.core.auth import TokenPayload, require_reviewer
from backend.app.core.database import get_db
from backend.app.db.models import AuthorisationRecord

router = APIRouter(prefix="/authorisations", tags=["authorisations"])


def _serialise(r: AuthorisationRecord) -> dict:
    return {
        "id": str(r.id),
        "authorisation_number": r.authorisation_number,
        "prior_request_id": str(r.prior_request_id),
        "authorisation_status": r.authorisation_status,
        "total_approved_amount_aed": float(r.total_approved_amount_aed) if r.total_approved_amount_aed else None,
        "patient_share_aed": float(r.patient_share_aed) if r.patient_share_aed else None,
        "valid_from": r.valid_from,
        "valid_to": r.valid_to,
        "approved_activities": r.approved_activities,
        "created_at": r.created_at,
    }


@router.get("/{auth_number}")
async def get_authorisation(
    auth_number: str,
    current_user: Annotated[TokenPayload, Depends(require_reviewer)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> dict:
    # Validate eAuth_ format
    if not auth_number.startswith("eAuth_"):
        raise HTTPException(status_code=400, detail="Invalid authorisation number format. Must start with 'eAuth_'")

    result = await db.execute(
        select(AuthorisationRecord).where(
            AuthorisationRecord.authorisation_number == auth_number,
            AuthorisationRecord.tenant_id == uuid.UUID(current_user.tenant_id),
        )
    )
    record = result.scalar_one_or_none()
    if not record:
        raise HTTPException(status_code=404, detail="Authorisation not found")

    return _serialise(record)


@router.get("")
async def list_authorisations(
    current_user: Annotated[TokenPayload, Depends(require_reviewer)],
    db: Annotated[AsyncSession, Depends(get_db)],
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    status_filter: str | None = Query(None, alias="status"),
) -> list[dict]:
    q = select(AuthorisationRecord).where(
        AuthorisationRecord.tenant_id == uuid.UUID(current_user.tenant_id)
    )
    if status_filter:
        q = q.where(AuthorisationRecord.authorisation_status == status_filter)

    q = q.order_by(AuthorisationRecord.created_at.desc()).offset((page - 1) * page_size).limit(page_size)
    result = await db.execute(q)
    return [_serialise(r) for r in result.scalars().all()]
