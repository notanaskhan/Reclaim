"""
ShafafiyaXMLAdapter — parses PriorRequest XML from Shafafiya Post Office
and produces PriorRequestInternal.

XML structure mirrors the canonical PriorRequest schema from Shafafiya standard.
Uses lxml for XML parsing.
"""

from datetime import datetime

from lxml import etree

from backend.app.core.config import get_settings
from backend.app.core.logging import get_logger
from backend.app.intake.models import (
    ActivityInternal,
    DiagnosisInternal,
    ObservationInternal,
    PriorRequestInternal,
    ResubmissionInternal,
)

logger = get_logger(__name__)
settings = get_settings()

# Shafafiya XML namespaces
NS = {}  # Shafafiya XML typically has no namespace prefix


class ShafafiyaAdapterError(Exception):
    pass


class PrescriptionRejectedError(ShafafiyaAdapterError):
    """V1: Prescription pre-auth is out of scope. Raise to produce structured rejection."""
    pass


class ShafafiyaXMLAdapter:
    """
    Parses PriorRequest XML into PriorRequestInternal.
    Reject prescription-type requests (V1 out of scope).
    Enforce TEST vs PRODUCTION separation.
    """

    def adapt(self, xml_content: str | bytes, tenant_id: str) -> PriorRequestInternal:
        try:
            root = etree.fromstring(xml_content if isinstance(xml_content, bytes) else xml_content.encode())
        except etree.XMLSyntaxError as e:
            raise ShafafiyaAdapterError(f"Invalid XML: {e}") from e

        header = root.find("Header")
        if header is None:
            raise ShafafiyaAdapterError("Missing <Header> element in PriorRequest XML")

        authorization = root.find("Authorization")
        if authorization is None:
            raise ShafafiyaAdapterError("Missing <Authorization> element in PriorRequest XML")

        disposition_flag = self._text(header, "DispositionFlag", "TEST")
        auth_type = self._text(authorization, "Type", "authorization")

        # V1: Reject prescription type
        if auth_type.lower() == "prescription":
            raise PrescriptionRejectedError(
                "Prescription pre-auth is out of scope for V1. "
                "Please submit authorization or cancellation type requests only."
            )

        # Safety: never mix TEST and PRODUCTION
        if settings.is_production and disposition_flag.upper() != "PRODUCTION":
            raise ShafafiyaAdapterError(
                "TEST transaction received on production endpoint. Rejecting."
            )
        if settings.is_development and disposition_flag.upper() == "PRODUCTION":
            logger.warning("PRODUCTION transaction received in development environment — treating as TEST")
            disposition_flag = "TEST"

        # Parse diagnoses
        diagnoses = [
            self._parse_diagnosis(dx)
            for dx in authorization.findall("Diagnosis")
        ]

        # Parse activities
        activities = []
        for act_el in authorization.findall("Activity"):
            activities.append(self._parse_activity(act_el))

        # Parse resubmission
        resubmission = None
        resubmission_type = None
        resub_el = authorization.find("Resubmission")
        if resub_el is not None:
            resubmission = self._parse_resubmission(resub_el)
            comment = self._text(resub_el, "Comment", "")
            resubmission_type = "complaint" if comment.lower().startswith("complaint") else "correction"

        encounter = authorization.find("Encounter")

        return PriorRequestInternal(
            sender_id=self._text(header, "SenderID"),
            receiver_id=self._text(header, "ReceiverID"),
            transaction_date=self._parse_datetime(self._text(header, "TransactionDate")),
            disposition_flag=disposition_flag,
            authorization_id=self._text(authorization, "ID", ""),
            authorization_type=auth_type.lower(),
            member_id=self._text(authorization, "MemberID", ""),
            payer_id=self._text(authorization, "PayerID"),
            date_ordered=self._parse_datetime(self._text(authorization, "DateOrdered")),
            encounter_facility_id=self._text(encounter, "FacilityID") if encounter is not None else None,
            encounter_type=self._int(encounter, "Type") if encounter is not None else None,
            diagnoses=diagnoses,
            activities=activities,
            resubmission=resubmission,
            resubmission_type=resubmission_type,
            source_channel="shafafiya",
            tenant_id=tenant_id,
            raw_xml=xml_content if isinstance(xml_content, str) else xml_content.decode("utf-8", errors="replace"),
        )

    def _parse_diagnosis(self, el: etree._Element) -> DiagnosisInternal:
        return DiagnosisInternal(
            type=self._text(el, "Type", "principal").lower(),
            code=self._text(el, "Code", ""),
            code_description=self._text(el, "Description"),
        )

    def _parse_activity(self, el: etree._Element) -> ActivityInternal:
        observations = [
            ObservationInternal(
                type=self._text(obs, "Type"),
                code=self._text(obs, "Code"),
                value=self._text(obs, "Value"),
                value_type=self._text(obs, "ValueType"),
            )
            for obs in el.findall("Observation")
        ]

        # Base64 attachments on Activity
        attachments = []
        for att in el.findall("Attachment"):
            att_data = att.text or ""
            if att_data:
                attachments.append({
                    "filename": att.get("filename", "attachment.pdf"),
                    "content_type": att.get("contentType", "application/pdf"),
                    "data": att_data,
                })

        return ActivityInternal(
            id=self._text(el, "ID", ""),
            type=int(self._text(el, "Type", "8")),
            code=self._text(el, "Code", ""),
            code_description=self._text(el, "Description"),
            start_date=self._parse_datetime(self._text(el, "Start")),
            quantity=float(self._text(el, "Quantity", "1") or "1"),
            net_amount_aed=float(self._text(el, "Net", "0") or "0"),
            clinician_id=self._text(el, "Clinician"),
            observations=observations,
            attachments_base64=attachments,
        )

    def _parse_resubmission(self, el: etree._Element) -> ResubmissionInternal:
        attachments = []
        att_el = el.find("Attachment")
        if att_el is not None and att_el.text:
            attachments.append({
                "filename": "resubmission_attachment.pdf",
                "content_type": "application/pdf",
                "data": att_el.text,
            })
        return ResubmissionInternal(
            comment=self._text(el, "Comment"),
            attachments_base64=attachments,
        )

    @staticmethod
    def _text(el: etree._Element | None, tag: str, default: str | None = None) -> str | None:
        if el is None:
            return default
        child = el.find(tag)
        if child is not None and child.text:
            return child.text.strip()
        return default

    @staticmethod
    def _int(el: etree._Element | None, tag: str, default: int | None = None) -> int | None:
        if el is None:
            return default
        child = el.find(tag)
        if child is not None and child.text:
            try:
                return int(child.text.strip())
            except ValueError:
                return default
        return default

    @staticmethod
    def _parse_datetime(value: str | None) -> datetime | None:
        if not value:
            return None
        for fmt in ("%Y-%m-%dT%H:%M:%S", "%Y-%m-%d", "%Y-%m-%dT%H:%M:%SZ", "%Y-%m-%dT%H:%M:%S.%f"):
            try:
                return datetime.strptime(value, fmt)
            except ValueError:
                continue
        logger.warning("Could not parse datetime", value=value)
        return None
