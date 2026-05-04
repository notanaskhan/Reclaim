"""
Shafafiya polling loops — Celery Beat periodic tasks.

ASYNC PATTERN:
  Each Celery task body is sync (Celery's prefork pool requirement) and
  delegates all real work to a single `async def _main(...)` invoked once
  via `asyncio.run(...)`. There is no sync↔async bridge, no thread pool
  trampoline, and no nested event-loop detection. One task, one event loop.

TENANT RESOLUTION:
  Every transaction must resolve to a real Tenant by ReceiverID
  (Shafafiya's name for the receiving payer's license). Unknown tenants
  are audit-logged, the transaction is marked downloaded to break the
  redelivery loop, and the file is dropped — never assigned a default
  tenant.

Flow per poll:
  CheckForNew -> if new: GetNew -> for each:
    Download -> Resolve tenant -> Parse -> Persist -> Queue AI -> SetDownloaded
  Errors are audit-logged; the transaction is left undownloaded only when
  the failure is retryable (so we re-attempt next cycle).
"""

import asyncio
import uuid
from datetime import datetime, timezone

from sqlalchemy import select

from backend.app.core.logging import get_logger
from backend.app.shafafiya.client import (
    ShafafiyaClient,
    ShafafiyaConnectionError,
    ShafafiyaRetryableError,
    ShafafiyaValidationError,
)
from backend.app.tasks.celery_app import celery_app

logger = get_logger(__name__)

# Global client instance (reused across poll cycles).
_shafafiya_client: ShafafiyaClient | None = None


def _get_client() -> ShafafiyaClient:
    global _shafafiya_client
    if _shafafiya_client is None:
        _shafafiya_client = ShafafiyaClient()
    return _shafafiya_client


# ── Celery task entry ─────────────────────────────────────────────────────────

@celery_app.task(
    name="backend.app.shafafiya.polling.poll_authorization_requests",
    bind=True,
    max_retries=0,  # Beat handles scheduling; don't retry individual poll cycles
)
def poll_authorization_requests(self, transaction_type: str = "authorization") -> dict:
    """
    Main Shafafiya polling loop. Sync Celery wrapper around a single
    async _main(). All DB work happens in one event loop.
    """
    logger.debug("Shafafiya poll cycle starting", transaction_type=transaction_type)

    async def _main() -> dict:
        client = _get_client()

        # Step 1: Check for new transactions
        try:
            check_result = client.check_for_new_prior_auth_transactions()
        except ShafafiyaConnectionError as exc:
            logger.error("Shafafiya login failed — stopping polling", error=str(exc))
            await _write_system_audit_standalone("shafafiya_login_failed", {"error": str(exc)})
            return {"status": "login_failed", "error": str(exc)}
        except ShafafiyaRetryableError as exc:
            logger.warning("Shafafiya check failed — will retry next cycle", error=str(exc))
            return {"status": "retry_next_cycle", "error": str(exc)}

        if check_result == 2:
            logger.debug("No new Shafafiya transactions")
            return {"status": "no_new_transactions"}

        if check_result != 0:
            logger.warning("Unexpected check result code", code=check_result)
            return {"status": "unexpected_code", "code": check_result}

        # Step 2: Get list of new transactions
        try:
            transactions = client.get_new_prior_auth_transactions()
        except ShafafiyaRetryableError as exc:
            logger.warning("GetNew failed", error=str(exc))
            return {"status": "get_new_failed", "error": str(exc)}

        if not transactions:
            return {"status": "empty_list"}

        logger.info("New Shafafiya transactions received", count=len(transactions))
        processed = 0
        errors = 0

        for txn in transactions:
            file_id = txn.get("file_id")
            if not file_id:
                continue
            success = await _process_single_transaction(client, file_id, txn)
            if success:
                processed += 1
            else:
                errors += 1

        return {
            "status": "complete",
            "processed": processed,
            "errors": errors,
            "total": len(transactions),
        }

    try:
        return asyncio.run(_main())
    except Exception as exc:  # noqa: BLE001
        logger.exception("Unhandled error in polling loop", error=str(exc))
        return {"status": "unhandled_error", "error": str(exc)}


# ── Per-transaction processing ────────────────────────────────────────────────

async def _process_single_transaction(client: ShafafiyaClient, file_id: str, txn_meta: dict) -> bool:
    """
    Process a single Shafafiya transaction file. All DB work happens in one
    AsyncSession. Returns True on success, False on any error. Never raises.

    Tenant invariant: if the receiver_id cannot be matched to a Tenant row,
    the file is marked downloaded (to break the redelivery loop), audit-
    logged, and the function returns False. We do not assign a default
    tenant.
    """
    from backend.app.core.database import AsyncSessionLocal
    from backend.app.intake.shafafiya_adapter import (
        PrescriptionRejectedError,
        ShafafiyaAdapterError,
        ShafafiyaXMLAdapter,
    )
    from backend.app.tasks.processing import process_prior_auth_request

    try:
        xml_bytes = client.download_transaction_file(file_id)
        if not xml_bytes:
            logger.error("Downloaded empty file", file_id=file_id)
            return False

        async with AsyncSessionLocal() as db:
            tenant_id = await _resolve_tenant_id(db, txn_meta.get("receiver_id"))
            if tenant_id is None:
                # Unknown tenant: audit, mark downloaded to stop redelivery,
                # and abandon. Production must never silently default.
                await _write_system_audit(
                    db,
                    "unknown_tenant",
                    {
                        "file_id": file_id,
                        "receiver_id": txn_meta.get("receiver_id"),
                    },
                )
                await db.commit()
                client.set_transaction_downloaded(file_id)
                return False

            adapter = ShafafiyaXMLAdapter()
            try:
                internal = adapter.adapt(xml_bytes, tenant_id=tenant_id)
            except PrescriptionRejectedError as exc:
                logger.info("Prescription request rejected (V1 out of scope)", file_id=file_id)
                await _write_system_audit(
                    db,
                    "prescription_rejected_v1",
                    {"file_id": file_id, "reason": str(exc)},
                )
                await db.commit()
                client.set_transaction_downloaded(file_id)
                return True
            except ShafafiyaAdapterError as exc:
                logger.error("XML parse failed", file_id=file_id, error=str(exc))
                await _write_system_audit(
                    db,
                    "xml_parse_failed",
                    {"file_id": file_id, "error": str(exc)},
                )
                await db.commit()
                return False

            prior_request_id = await _persist_from_internal(db, internal)
            if not prior_request_id:
                # Persist already wrote its own audit entry.
                await db.commit()
                return False

            await db.commit()

        # Outside the session: mark downloaded BEFORE enqueuing AI processing,
        # so we never re-deliver even if Celery enqueue fails.
        client.set_transaction_downloaded(file_id)
        process_prior_auth_request.delay(prior_request_id)

        logger.info(
            "Shafafiya transaction processed",
            file_id=file_id,
            prior_request_id=prior_request_id,
        )
        return True

    except ShafafiyaRetryableError as exc:
        logger.warning("Retryable error processing transaction", file_id=file_id, error=str(exc))
        await _write_system_audit_standalone(
            "transaction_retryable_error", {"file_id": file_id, "error": str(exc)}
        )
        return False
    except Exception as exc:  # noqa: BLE001
        logger.exception("Unexpected error processing transaction", file_id=file_id, error=str(exc))
        await _write_system_audit_standalone(
            "transaction_unexpected_error", {"file_id": file_id, "error": str(exc)}
        )
        return False


# ── Persistence ───────────────────────────────────────────────────────────────

async def _persist_from_internal(db, internal) -> str | None:
    """
    Persist PriorRequestInternal to database. Returns prior_request_id, or
    None if the request cannot be safely persisted (e.g. missing tenant_id).

    HARD INVARIANT: tenant_id is required. If `internal.tenant_id` is missing
    we audit and return None — never fall back to a default. The caller
    decides what to do with the unprocessable file.
    """
    import base64

    from backend.app.db.models import (
        Activity,
        Attachment,
        Diagnosis,
        Observation,
        Person,
        PriorRequest,
    )
    from backend.app.services.audit import append_audit_log

    if not internal.tenant_id:
        await _write_system_audit(
            db,
            "persist_missing_tenant",
            {
                "authorization_id": internal.authorization_id,
                "receiver_id": internal.receiver_id,
            },
        )
        return None

    person_result = await db.execute(
        select(Person).where(Person.member_id == internal.member_id)
    )
    person = person_result.scalar_one_or_none()

    pr = PriorRequest(
        tenant_id=uuid.UUID(internal.tenant_id),
        shafafiya_authorization_id=internal.authorization_id,
        sender_id=internal.sender_id,
        receiver_id=internal.receiver_id,
        member_id=person.id if person else None,
        payer_id=internal.payer_id,
        transaction_date=internal.transaction_date,
        date_ordered=internal.date_ordered,
        disposition_flag=internal.disposition_flag,
        authorization_type=internal.authorization_type,
        encounter_type=internal.encounter_type,
        encounter_facility_id=internal.encounter_facility_id,
        status="received",
        resubmission_type=internal.resubmission_type,
        source_channel="shafafiya",
        raw_xml=internal.raw_xml,
    )
    db.add(pr)
    await db.flush()

    for dx in internal.diagnoses:
        db.add(Diagnosis(
            prior_request_id=pr.id,
            type=dx.type,
            code=dx.code,
            code_description=dx.code_description,
            dxinfo_type=dx.dxinfo_type,
            dxinfo_code=dx.dxinfo_code,
            present_on_admission=dx.present_on_admission,
        ))

    for act in internal.activities:
        activity_record = Activity(
            prior_request_id=pr.id,
            activity_line_id=act.id,
            activity_type=act.type,
            code=act.code,
            code_description=act.code_description,
            start_date=act.start_date,
            quantity=act.quantity,
            net_amount_aed=act.net_amount_aed,
            ordering_clinician_id=act.clinician_id,
            prior_authorization_id=act.prior_authorization_id,
        )
        db.add(activity_record)
        await db.flush()

        for obs in act.observations:
            db.add(Observation(
                activity_id=activity_record.id,
                type=obs.type,
                code=obs.code,
                value=obs.value,
                value_type=obs.value_type,
            ))

        for att in act.attachments_base64:
            attachment = Attachment(
                prior_request_id=pr.id,
                activity_id=activity_record.id,
                file_name=att.get("filename", "attachment.pdf"),
                content_type=att.get("content_type", "application/pdf"),
                extraction_status="pending",
            )
            db.add(attachment)
            await db.flush()
            from backend.app.tasks.processing import extract_document_text
            extract_document_text.delay(str(attachment.id))

    await append_audit_log(
        db=db,
        tenant_id=pr.tenant_id,
        prior_request_id=pr.id,
        event_type="request_received",
        actor_type="system",
        event_data={
            "source": "shafafiya",
            "authorization_id": internal.authorization_id,
            "authorization_type": internal.authorization_type,
        },
    )

    return str(pr.id)


# ── Tenant resolution ─────────────────────────────────────────────────────────

async def _resolve_tenant_id(db, receiver_id: str | None) -> str | None:
    """
    Resolve a Shafafiya ReceiverID to a tenant UUID via the tenants table.
    Returns the tenant id as a string, or None if no match.

    Production rule: NO default fallback. If a transaction arrives addressed
    to a license we don't recognise, that's a configuration or onboarding
    problem and the operator must intervene. Returning None here triggers
    an audit log entry and a `set_transaction_downloaded` call upstream so
    the file does not loop indefinitely.
    """
    if not receiver_id:
        return None

    from backend.app.db.models import Tenant

    result = await db.execute(
        select(Tenant).where(Tenant.license_id == receiver_id, Tenant.active.is_(True))
    )
    tenant = result.scalar_one_or_none()
    if tenant is None:
        return None
    return str(tenant.id)


# ── System audit helpers ──────────────────────────────────────────────────────

async def _write_system_audit(db, event_type: str, event_data: dict) -> None:
    """Write a system audit event using the caller's existing async session."""
    from backend.app.services.audit import append_audit_log

    try:
        await append_audit_log(
            db=db,
            event_type=event_type,
            actor_type="system",
            event_data=event_data,
        )
    except Exception as exc:  # noqa: BLE001
        logger.warning("System audit write failed", event_type=event_type, error=str(exc))


async def _write_system_audit_standalone(event_type: str, event_data: dict) -> None:
    """Open a fresh AsyncSession just to write a system audit event."""
    from backend.app.core.database import AsyncSessionLocal

    try:
        async with AsyncSessionLocal() as db:
            await _write_system_audit(db, event_type, event_data)
            await db.commit()
    except Exception as exc:  # noqa: BLE001
        logger.warning("Standalone system audit write failed", event_type=event_type, error=str(exc))
