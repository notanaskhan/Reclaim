"""
WebFormAdapter — maps structured JSON (web submission form) to PriorRequestInternal.
Used for pilot path before full Shafafiya integration.
Same canonical output as ShafafiyaXMLAdapter.
"""

from datetime import datetime, timezone
from typing import Any

from backend.app.intake.models import (
    ActivityInternal,
    DiagnosisInternal,
    PriorRequestInternal,
)


class WebFormAdapter:
    def adapt(self, data: dict[str, Any], tenant_id: str) -> PriorRequestInternal:
        return PriorRequestInternal(
            sender_id=data.get("sender_id"),
            receiver_id=data.get("receiver_id"),
            transaction_date=datetime.now(timezone.utc),
            disposition_flag="TEST",  # web form submissions always TEST until production
            authorization_id=self._generate_web_form_id(data),
            authorization_type=data.get("authorization_type", "authorization"),
            member_id=data["member_id"],
            emirates_id=data.get("emirates_id"),
            payer_id=data.get("payer_id"),
            date_ordered=self._parse_date(data.get("date_ordered")),
            encounter_facility_id=data.get("encounter_facility_id"),
            encounter_type=data.get("encounter_type"),
            diagnoses=[self._map_diagnosis(d) for d in data.get("diagnoses", [])],
            activities=[self._map_activity(a) for a in data.get("activities", [])],
            source_channel="web_form",
            tenant_id=tenant_id,
            raw_xml=None,
        )

    def _map_diagnosis(self, d: dict[str, Any]) -> DiagnosisInternal:
        return DiagnosisInternal(
            type=d.get("type", "principal"),
            code=d["code"],
            code_description=d.get("description") or d.get("code_description"),
        )

    def _map_activity(self, a: dict[str, Any]) -> ActivityInternal:
        return ActivityInternal(
            id=a.get("id", a["code"]),
            type=int(a.get("type", a.get("activity_type", 3))),
            code=a["code"],
            code_description=a.get("description") or a.get("code_description"),
            start_date=self._parse_date(a.get("start_date")),
            quantity=float(a.get("quantity", 1)),
            net_amount_aed=float(a.get("net", a.get("net_amount_aed", 0))),
            clinician_id=a.get("clinician_id"),
        )

    @staticmethod
    def _generate_web_form_id(data: dict[str, Any]) -> str:
        import uuid
        return data.get("authorization_id") or f"WEB-{uuid.uuid4().hex[:12].upper()}"

    @staticmethod
    def _parse_date(value: str | None) -> datetime | None:
        if not value:
            return None
        for fmt in ("%Y-%m-%d", "%Y-%m-%dT%H:%M:%S", "%d/%m/%Y"):
            try:
                return datetime.strptime(value, fmt)
            except ValueError:
                continue
        return None
