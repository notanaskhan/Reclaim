"""
Celery tasks for async processing.

ASYNC PATTERN:
  Each Celery task body is sync (Celery's prefork pool requirement) and
  delegates to a single `async def _main(...)` invoked once via
  `asyncio.run(...)`. There is no sync↔async bridge, no thread-pool
  trampoline, and no event-loop reuse. Each task gets a fresh loop.

Tasks:
  - process_prior_auth_request: runs eligibility check then agent pipeline
  - extract_document_text:      OCR pipeline for attachments
  - generate_criterion_embedding: embed clinical criteria via Azure OpenAI
  - upload_shafafiya_response:  upload PriorAuthorization XML to Shafafiya
"""

import asyncio
import uuid
from datetime import datetime, timezone

from backend.app.tasks.celery_app import celery_app
from backend.app.core.logging import get_logger

logger = get_logger(__name__)


@celery_app.task(
    name="backend.app.tasks.processing.process_prior_auth_request",
    bind=True,
    max_retries=3,
    default_retry_delay=30,
)
def process_prior_auth_request(self, prior_request_id: str) -> dict:
    """
    Main processing pipeline:
    1. Load prior request from DB
    2. Run eligibility engine (8 deterministic checks)
    3. If ineligible: update status, write audit log, stop
    4. If eligible: run LangGraph agent pipeline
    5. Write AI assessment to DB, place in reviewer queue
    """
    logger.info("Processing prior auth request", prior_request_id=prior_request_id)

    async def _process():
        from sqlalchemy import select
        from backend.app.core.database import task_db_session
        from backend.app.db.models import PriorRequest, ReviewerQueue
        from backend.app.eligibility.engine import EligibilityEngine
        from backend.app.services.audit import append_audit_log
        from backend.app.agents.graph import run_agent_pipeline

        async with task_db_session() as db:
            result = await db.execute(
                select(PriorRequest).where(PriorRequest.id == uuid.UUID(prior_request_id))
            )
            pr = result.scalar_one_or_none()
            if not pr:
                logger.error("Prior request not found", prior_request_id=prior_request_id)
                return {"error": "not_found"}

            # Mark as processing
            pr.status = "processing"
            await db.commit()

            # Reconstruct PriorRequestInternal from DB
            from backend.app.intake.models import PriorRequestInternal, DiagnosisInternal, ActivityInternal
            from sqlalchemy.orm import selectinload

            pr_result = await db.execute(
                select(PriorRequest)
                .where(PriorRequest.id == pr.id)
                .options(
                    selectinload(PriorRequest.member),
                    selectinload(PriorRequest.diagnoses),
                    selectinload(PriorRequest.activities),
                )
            )
            pr = pr_result.scalar_one()

            internal = PriorRequestInternal(
                authorization_id=pr.shafafiya_authorization_id or str(pr.id),
                authorization_type=pr.authorization_type,
                member_id=pr.member.member_id if pr.member else "",
                emirates_id=pr.member.emirates_id if pr.member else None,
                payer_id=pr.payer_id,
                sender_id=pr.sender_id,
                encounter_type=pr.encounter_type,
                encounter_facility_id=pr.encounter_facility_id,
                transaction_date=pr.transaction_date,
                disposition_flag=pr.disposition_flag or "TEST",
                source_channel=pr.source_channel,
                tenant_id=str(pr.tenant_id),
                diagnoses=[
                    DiagnosisInternal(type=d.type, code=d.code, code_description=d.code_description)
                    for d in pr.diagnoses
                ],
                activities=[
                    ActivityInternal(
                        id=a.activity_line_id or str(a.id),
                        type=a.activity_type or 3,
                        code=a.code,
                        quantity=float(a.quantity or 1),
                        net_amount_aed=float(a.net_amount_aed or 0),
                    )
                    for a in pr.activities
                ],
            )

            # Run eligibility checks (exclude this request from its own dup check)
            engine = EligibilityEngine(db)
            eligibility = await engine.run(internal, exclude_prior_request_id=pr.id)

            await append_audit_log(
                db=db,
                tenant_id=pr.tenant_id,
                prior_request_id=pr.id,
                event_type="eligibility_checked",
                actor_type="system",
                event_data=eligibility.summary,
            )

            if not eligibility.passed:
                pr.status = "rejected"
                await append_audit_log(
                    db=db,
                    tenant_id=pr.tenant_id,
                    prior_request_id=pr.id,
                    event_type="eligibility_failed",
                    actor_type="system",
                    event_data={
                        "denial_code": eligibility.denial_code,
                        "failed_check": eligibility.failed_check,
                    },
                )

                # Place the case in the reviewer queue with rejected status so
                # it remains visible in the UI. There is no AI assessment to
                # link, but reviewers still need to see eligibility-rejected
                # cases (to challenge or correct the rejection).
                # queue_status is a workflow field (pending/in_review/completed/
                # escalated) — the rejection is captured on PriorRequest.status.
                # Use "completed" because no reviewer action is required.
                from datetime import timedelta
                queue_entry = ReviewerQueue(
                    tenant_id=pr.tenant_id,
                    prior_request_id=pr.id,
                    priority="standard",
                    queue_status="completed",
                    sla_deadline=datetime.now(timezone.utc) + timedelta(hours=24),
                    is_complaint=pr.resubmission_type == "complaint",
                )
                db.add(queue_entry)
                await append_audit_log(
                    db=db,
                    tenant_id=pr.tenant_id,
                    prior_request_id=pr.id,
                    event_type="queued",
                    actor_type="system",
                    event_data={
                        "queue_status": "rejected",
                        "reason": "eligibility_failed",
                        "denial_code": eligibility.denial_code,
                    },
                )
                await db.commit()
                return {"status": "ineligible", "denial_code": eligibility.denial_code}

            # Run agent pipeline
            try:
                ai_assessment = await run_agent_pipeline(db=db, request=internal, prior_request_db=pr)
                return {"status": "complete", "assessment_id": str(ai_assessment.id)}
            except Exception as exc:
                logger.exception("Agent pipeline failed", error=str(exc))
                # Graceful degradation: route to human review with partial briefing
                await _route_to_queue_without_assessment(db, pr)
                return {"status": "escalated", "error": str(exc)}

    try:
        return asyncio.run(_process())
    except Exception as exc:
        logger.exception("Task failed", prior_request_id=prior_request_id, error=str(exc))
        raise self.retry(exc=exc)


async def _route_to_queue_without_assessment(db, pr) -> None:
    """Fallback: put in reviewer queue even if AI pipeline failed."""
    from backend.app.db.models import ReviewerQueue
    from datetime import timedelta
    queue_entry = ReviewerQueue(
        tenant_id=pr.tenant_id,
        prior_request_id=pr.id,
        priority="urgent",
        queue_status="pending",
        sla_deadline=datetime.now(timezone.utc) + timedelta(hours=4),
        is_complaint=pr.resubmission_type == "complaint",
    )
    pr.status = "received"
    db.add(queue_entry)
    await db.commit()


@celery_app.task(
    name="backend.app.tasks.processing.extract_document_text",
    bind=True,
    max_retries=2,
)
def extract_document_text(self, attachment_id: str) -> dict:
    """
    Extract text from a PDF attachment.
    Uses pdfplumber for text-based PDFs.
    Stubs Azure Document Intelligence for scanned PDFs (requires Azure credentials).
    """
    logger.info("Extracting document text", attachment_id=attachment_id)

    async def _extract():
        from sqlalchemy import select
        from backend.app.core.database import task_db_session
        from backend.app.db.models import Attachment

        async with task_db_session() as db:
            result = await db.execute(select(Attachment).where(Attachment.id == uuid.UUID(attachment_id)))
            attachment = result.scalar_one_or_none()
            if not attachment or not attachment.blob_url:
                return {"error": "attachment_not_found"}

            extracted_text = None

            try:
                import httpx
                import pdfplumber
                import io

                async with httpx.AsyncClient() as client:
                    response = await client.get(attachment.blob_url, timeout=30)
                    response.raise_for_status()
                    pdf_bytes = response.content

                with pdfplumber.open(io.BytesIO(pdf_bytes)) as pdf:
                    pages = [page.extract_text() or "" for page in pdf.pages]
                    extracted_text = "\n".join(pages).strip()

            except Exception as exc:
                logger.warning("pdfplumber extraction failed", error=str(exc))
                attachment.extraction_status = "failed"
                await db.commit()
                return {"error": str(exc)}

            attachment.extracted_text = extracted_text
            attachment.extraction_status = "complete"
            await db.commit()

            # Trigger re-assessment if prior request is already in queue
            if extracted_text:
                from backend.app.tasks.processing import process_prior_auth_request
                process_prior_auth_request.delay(str(attachment.prior_request_id))

            return {"extracted_chars": len(extracted_text or "")}

    try:
        return asyncio.run(_extract())
    except Exception as exc:
        raise self.retry(exc=exc)


@celery_app.task(
    name="backend.app.tasks.processing.generate_criterion_embedding",
    bind=True,
    max_retries=3,
    default_retry_delay=60,
)
def generate_criterion_embedding(self, criterion_id: str) -> dict:
    """Embed a clinical criterion via Azure OpenAI text-embedding-3-small."""
    logger.info("Generating embedding", criterion_id=criterion_id)

    async def _embed():
        from sqlalchemy import select
        from backend.app.core.database import task_db_session
        from backend.app.db.models import ClinicalCriteria
        from backend.app.criteria.retrieval import get_embedding

        async with task_db_session() as db:
            result = await db.execute(
                select(ClinicalCriteria).where(ClinicalCriteria.id == uuid.UUID(criterion_id))
            )
            criterion = result.scalar_one_or_none()
            if not criterion:
                return {"error": "criterion_not_found"}

            embedding = await get_embedding(criterion.criterion_text)
            criterion.embedding = embedding
            await db.commit()
            return {"criterion_id": criterion_id, "embedding_dims": len(embedding)}

    try:
        return asyncio.run(_embed())
    except Exception as exc:
        raise self.retry(exc=exc)


@celery_app.task(
    name="backend.app.tasks.processing.upload_shafafiya_response",
    bind=True,
    max_retries=3,
    default_retry_delay=60,
)
def upload_shafafiya_response(self, prior_request_id: str) -> dict:
    """
    Upload PriorAuthorization response XML to Shafafiya.

    Reads the AuthorisationRecord linked to this PriorRequest and rebuilds
    the response XML from (pr, auth). The decision string is read from
    auth.reviewer_decision, never passed in. If no AuthorisationRecord
    exists (reviewer chose pending_info or rejected without issuing one),
    the upload is skipped and audit-logged.
    """
    logger.info("Uploading Shafafiya response", prior_request_id=prior_request_id)

    async def _upload():
        from sqlalchemy import select
        from sqlalchemy.orm import selectinload
        from backend.app.core.database import task_db_session
        from backend.app.db.models import AuthorisationRecord, PriorRequest
        from backend.app.services.audit import append_audit_log
        from backend.app.shafafiya.upload import upload_prior_authorization_response
        from backend.app.shafafiya.xml_builder import build_prior_authorization_xml

        async with task_db_session() as db:
            pr_result = await db.execute(
                select(PriorRequest)
                .where(PriorRequest.id == uuid.UUID(prior_request_id))
                .options(
                    selectinload(PriorRequest.activities),
                    selectinload(PriorRequest.member),
                )
            )
            pr = pr_result.scalar_one_or_none()
            if not pr:
                return {"skipped": "prior_request_not_found"}
            if pr.source_channel != "shafafiya":
                return {"skipped": "not_shafafiya_source"}

            auth_result = await db.execute(
                select(AuthorisationRecord)
                .where(AuthorisationRecord.prior_request_id == pr.id)
                .options(selectinload(AuthorisationRecord.reviewer_decision))
                .order_by(AuthorisationRecord.created_at.desc())
                .limit(1)
            )
            auth = auth_result.scalar_one_or_none()

            if auth is None:
                # No auth record exists — reviewer rejected or asked for info.
                # We still owe Shafafiya a response, but XML construction for
                # that path is not handled by this task. Audit-skip cleanly.
                await append_audit_log(
                    db=db,
                    tenant_id=pr.tenant_id,
                    prior_request_id=pr.id,
                    event_type="shafafiya_upload_skipped",
                    actor_type="system",
                    event_data={"reason": "no_authorisation_record"},
                )
                await db.commit()
                logger.info("Skipped Shafafiya upload — no AuthorisationRecord", prior_request_id=prior_request_id)
                return {"skipped": "no_authorisation_record"}

            response_xml = build_prior_authorization_xml(pr, auth)
            return await upload_prior_authorization_response(
                response_xml,
                pr.shafafiya_authorization_id or str(pr.id),
            )

    try:
        return asyncio.run(_upload())
    except Exception as exc:
        raise self.retry(exc=exc)
