"""
Shafafiya upload service.
Called after reviewer decision to upload PriorAuthorization response XML.
"""

from backend.app.core.config import get_settings
from backend.app.core.logging import get_logger
from backend.app.shafafiya.client import (
    ShafafiyaClient,
    ShafafiyaConnectionError,
    ShafafiyaRetryableError,
    ShafafiyaValidationError,
)

logger = get_logger(__name__)
settings = get_settings()


async def upload_prior_authorization_response(
    response_xml: str,
    original_authorization_id: str,
) -> dict:
    """
    Upload PriorAuthorization response XML to Shafafiya.
    Logs TransactionID to audit_logs on success.
    Returns dict with status and transaction_id.
    """
    import asyncio

    if not settings.shafafiya_login:
        logger.info("Shafafiya not configured — skipping upload (development mode)")
        return {"status": "skipped", "reason": "shafafiya_not_configured"}

    # File name format per Shafafiya standard
    from datetime import datetime, timezone
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S")
    file_name = f"PriorAuth_{original_authorization_id}_{timestamp}.xml"

    def _upload_sync() -> dict:
        client = ShafafiyaClient()
        try:
            xml_bytes = response_xml.encode("utf-8")
            transaction_id = client.upload_transaction(xml_bytes, file_name)
            logger.info(
                "Shafafiya upload successful",
                transaction_id=transaction_id,
                file_name=file_name,
                authorization_id=original_authorization_id,
            )
            return {"status": "uploaded", "transaction_id": transaction_id, "file_name": file_name}

        except ShafafiyaConnectionError as exc:
            logger.error("Shafafiya login failed during upload", error=str(exc))
            return {"status": "login_failed", "error": str(exc)}

        except ShafafiyaValidationError as exc:
            logger.error(
                "Shafafiya upload validation failed",
                error=str(exc),
                error_report=exc.error_report,
            )
            return {"status": "validation_failed", "error": str(exc), "error_report": exc.error_report}

        except ShafafiyaRetryableError as exc:
            logger.warning("Shafafiya upload failed — will retry via Celery", error=str(exc))
            raise  # Let Celery handle retry

    loop = asyncio.get_event_loop()
    return await loop.run_in_executor(None, _upload_sync)
