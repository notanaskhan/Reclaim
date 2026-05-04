"""
Audit log service — append-only writes only.
Never called with UPDATE or DELETE. CBUAE 2025 compliance.
"""

import uuid
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.db.models import AuditLog


async def append_audit_log(
    db: AsyncSession,
    event_type: str,
    actor_type: str,
    tenant_id: uuid.UUID | None = None,
    prior_request_id: uuid.UUID | None = None,
    actor_id: str | None = None,
    event_data: dict[str, Any] | None = None,
    agent_name: str | None = None,
    data_sources_used: list | None = None,
    criteria_cited: list | None = None,
) -> AuditLog:
    log = AuditLog(
        tenant_id=tenant_id,
        prior_request_id=prior_request_id,
        event_type=event_type,
        actor_type=actor_type,
        actor_id=actor_id,
        event_data=event_data,
        agent_name=agent_name,
        data_sources_used=data_sources_used,
        criteria_cited=criteria_cited,
    )
    db.add(log)
    # Caller must await db.commit() or db.flush() as appropriate
    return log
