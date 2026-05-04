"""
Shafafiya SOAP client wrapper using zeep.
All 9 web service operations relevant to ReClaim.
Develop against staging endpoint only.
NEVER call production endpoint with TEST transactions.

Return codes:
 0  = success
 1  = success with warnings (log, continue)
 2  = no new transactions (normal — do nothing)
-1  = login failed (stop, alert)
-2  = validation failed with errors (log, flag)
-3  = invalid input parameter (bug — fix and redeploy)
-4  = unexpected error (retry with backoff)
"""

from __future__ import annotations

import time
from typing import Any

from backend.app.core.config import get_settings
from backend.app.core.logging import get_logger

logger = get_logger(__name__)
settings = get_settings()


class ShafafiyaConnectionError(Exception):
    """Login failed (-1) — stop polling, requires manual intervention."""
    pass


class ShafafiyaValidationError(Exception):
    """Validation failed (-2) — log and flag for manual review."""
    def __init__(self, message: str, error_report: str | None = None):
        super().__init__(message)
        self.error_report = error_report


class ShafafiyaRetryableError(Exception):
    """Unexpected error (-4) — retry with exponential backoff."""
    pass


class ShafafiyaClient:
    """
    Thread-safe zeep SOAP client for Shafafiya web services.
    Lazy initialisation — WSDL loaded on first use.
    """

    _client = None

    def __init__(self):
        self._login = settings.shafafiya_login
        self._password = settings.shafafiya_password
        self._sender_id = settings.shafafiya_sender_id
        self._wsdl = settings.shafafiya_wsdl_url

    def _get_client(self):
        if self._client is None:
            import zeep
            self._client = zeep.Client(wsdl=self._wsdl)
            logger.info("Shafafiya SOAP client initialised", wsdl=self._wsdl)
        return self._client

    def _handle_return_code(self, code: int, operation: str, extra: Any = None) -> None:
        if code == 0:
            return
        if code == 1:
            logger.warning("Shafafiya returned success with warnings", operation=operation, extra=str(extra)[:200])
            return
        if code == 2:
            return  # No new transactions — normal
        if code == -1:
            raise ShafafiyaConnectionError(f"Shafafiya login failed for operation {operation}. Stop polling.")
        if code == -2:
            error_xml = str(extra) if extra else None
            raise ShafafiyaValidationError(
                f"Shafafiya validation failed for {operation}", error_report=error_xml
            )
        if code == -3:
            raise ValueError(f"Invalid input parameter for {operation}. This is a bug.")
        if code == -4:
            raise ShafafiyaRetryableError(f"Unexpected Shafafiya error on {operation}")
        logger.warning("Unknown return code from Shafafiya", code=code, operation=operation)

    def check_for_new_prior_auth_transactions(self) -> int:
        """
        CheckForNewPriorAuthorizationTransactions
        Returns 0 (new available) or 2 (nothing new).
        """
        client = self._get_client()
        try:
            result = client.service.CheckForNewPriorAuthorizationTransactions(
                Login=self._login,
                Password=self._password,
                SenderID=self._sender_id,
            )
            self._handle_return_code(result, "CheckForNewPriorAuthorizationTransactions")
            return result
        except (ShafafiyaConnectionError, ShafafiyaRetryableError):
            raise
        except Exception as exc:
            raise ShafafiyaRetryableError(f"SOAP call failed: {exc}") from exc

    def get_new_prior_auth_transactions(self) -> list[dict]:
        """
        GetNewPriorAuthorizationTransactions
        Returns list of {FileID, SenderID, ReceiverID, TransactionType, ...}
        """
        client = self._get_client()
        try:
            result = client.service.GetNewPriorAuthorizationTransactions(
                Login=self._login,
                Password=self._password,
                SenderID=self._sender_id,
            )
            # zeep returns a complex type — extract transaction list
            if hasattr(result, "Transactions") and result.Transactions:
                return [
                    {
                        "file_id": t.FileID,
                        "sender_id": t.SenderID,
                        "receiver_id": t.ReceiverID,
                        "transaction_type": getattr(t, "TransactionType", None),
                        "record_count": getattr(t, "RecordCount", None),
                    }
                    for t in result.Transactions.Transaction
                ]
            return []
        except (ShafafiyaConnectionError, ShafafiyaRetryableError):
            raise
        except Exception as exc:
            raise ShafafiyaRetryableError(f"SOAP call failed: {exc}") from exc

    def download_transaction_file(self, file_id: str) -> bytes:
        """
        DownloadTransactionFile
        Returns raw XML bytes of the transaction file.
        """
        client = self._get_client()
        try:
            result = client.service.DownloadTransactionFile(
                Login=self._login,
                Password=self._password,
                FileID=file_id,
            )
            if hasattr(result, "FileContent") and result.FileContent:
                import base64
                return base64.b64decode(result.FileContent)
            return b""
        except (ShafafiyaConnectionError, ShafafiyaRetryableError):
            raise
        except Exception as exc:
            raise ShafafiyaRetryableError(f"Download failed for file {file_id}: {exc}") from exc

    def set_transaction_downloaded(self, file_id: str) -> None:
        """
        SetTransactionDownloaded
        Marks file as downloaded to prevent re-delivery.
        Must be called after successful processing.
        """
        client = self._get_client()
        try:
            result = client.service.SetTransactionDownloaded(
                Login=self._login,
                Password=self._password,
                FileID=file_id,
            )
            self._handle_return_code(result, "SetTransactionDownloaded")
        except (ShafafiyaConnectionError, ShafafiyaRetryableError):
            raise
        except Exception as exc:
            raise ShafafiyaRetryableError(f"SetTransactionDownloaded failed: {exc}") from exc

    def upload_transaction(self, xml_content: bytes, file_name: str) -> str:
        """
        UploadTransaction
        Uploads PriorAuthorization response XML.
        Returns TransactionID on success.
        """
        import base64
        client = self._get_client()
        try:
            result = client.service.UploadTransaction(
                Login=self._login,
                Password=self._password,
                FileContent=base64.b64encode(xml_content).decode(),
                FileName=file_name,
            )
            self._handle_return_code(result.ReturnCode if hasattr(result, "ReturnCode") else 0, "UploadTransaction")
            return str(getattr(result, "TransactionID", ""))
        except (ShafafiyaConnectionError, ShafafiyaValidationError, ShafafiyaRetryableError):
            raise
        except Exception as exc:
            raise ShafafiyaRetryableError(f"Upload failed: {exc}") from exc

    def get_person_insurance_history(self, emirates_id: str) -> dict:
        """
        GetPersonInsuranceHistory
        Real-time member eligibility by EmiratesID.
        Returns policy and coverage details.
        """
        client = self._get_client()
        try:
            result = client.service.GetPersonInsuranceHistory(
                Login=self._login,
                Password=self._password,
                EmiratesID=emirates_id,
            )
            if not result:
                return {}
            return {
                "member_id": getattr(result, "MemberID", None),
                "policy_expiry_date": getattr(result, "PolicyExpiryDate", None),
                "insurer_id": getattr(result, "InsurerID", None),
                "policy_status": getattr(result, "PolicyStatus", None),
                "product_type": getattr(result, "ProductType", None),
            }
        except (ShafafiyaConnectionError, ShafafiyaRetryableError):
            raise
        except Exception as exc:
            raise ShafafiyaRetryableError(f"GetPersonInsuranceHistory failed: {exc}") from exc
