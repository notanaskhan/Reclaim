"""
PriorAuthorization response XML builder.

CONTRACT:
  build_prior_authorization_xml(pr, auth) takes a persisted PriorRequest row
  and the AuthorisationRecord that was issued by a reviewer. It NEVER
  invents authorisation numbers and NEVER runs before a real reviewer
  decision exists. The agent pipeline does not call this function — only
  the upload task (after the reviewer decides) does.

  The Shafafiya `Result` element is read from the linked ReviewerDecision
  (eager-loaded by the caller). The auth number is read from
  AuthorisationRecord.authorisation_number — already in eAuth_XXXXX format
  enforced by a DB CHECK constraint.

DATE FORMAT:
  Shafafiya XML uses dd/MM/yyyy HH:mm for transaction-time fields and
  dd/MM/yyyy for date-only fields. The previous ISO-8601 format
  (%Y-%m-%dT%H:%M:%S) was wrong and rejected by the validator.
"""

from datetime import datetime, timezone
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from backend.app.db.models import AuthorisationRecord, PriorRequest


# Shafafiya Result element values per standard
_RESULT_MAP = {
    "full_auth": "Auth Full",
    "partial_auth": "Auth Partial",
    "pending_info": "Pending Info",
    "rejected": "Auth Rejected",
}


def build_prior_authorization_xml(
    pr: "PriorRequest",
    auth: "AuthorisationRecord",
) -> str:
    """
    Build a Shafafiya PriorAuthorization response XML.

    Args:
        pr:   persisted PriorRequest row (must have activities loaded)
        auth: AuthorisationRecord for this request (must have
              reviewer_decision loaded so we can read the decision string)

    Returns:
        UTF-8 encoded XML string ready to be uploaded via UploadTransaction.
    """
    from lxml import etree

    if auth is None:
        raise ValueError(
            "build_prior_authorization_xml requires a real AuthorisationRecord. "
            "Do not call this function before a reviewer has decided."
        )
    if auth.reviewer_decision is None:
        raise ValueError(
            f"AuthorisationRecord {auth.id} has no linked ReviewerDecision. "
            "Caller must eager-load auth.reviewer_decision."
        )

    decision = auth.reviewer_decision.decision
    auth_number = auth.authorisation_number
    approved_activities = auth.approved_activities or []

    from backend.app.core.config import get_settings
    settings = get_settings()
    now = datetime.now(timezone.utc)

    root = etree.Element("Prior.Authorization")

    # ── Header ──────────────────────────────────────────────────────────────
    header = etree.SubElement(root, "Header")
    _add(header, "SenderID", settings.shafafiya_sender_id or "RECLAIM")
    # We are the payer responding to the provider — sender/receiver flip
    _add(header, "ReceiverID", pr.sender_id or "")
    _add(header, "TransactionDate", now.strftime("%d/%m/%Y %H:%M"))
    _add(header, "DispositionFlag", pr.disposition_flag or "TEST")

    # ── Authorization ───────────────────────────────────────────────────────
    auth_el = etree.SubElement(root, "Authorization")
    _add(auth_el, "ID", pr.shafafiya_authorization_id or str(pr.id))
    _add(auth_el, "AuthorizationNumber", auth_number)
    member_card_id = pr.member.member_id if pr.member else ""
    _add(auth_el, "MemberID", member_card_id)
    if pr.date_ordered:
        _add(auth_el, "DateOrdered", pr.date_ordered.strftime("%d/%m/%Y"))
    else:
        _add(auth_el, "DateOrdered", now.strftime("%d/%m/%Y"))
    _add(auth_el, "Result", _RESULT_MAP.get(decision, "Auth Rejected"))

    # ── Activities ──────────────────────────────────────────────────────────
    # Index approved-activity entries by activity_id for O(1) lookup
    approved_by_id: dict[str, dict] = {}
    for entry in approved_activities:
        if isinstance(entry, dict):
            aid = str(entry.get("activity_id") or "")
            if aid:
                approved_by_id[aid] = entry

    activities_el = etree.SubElement(auth_el, "Activities")
    for activity in (pr.activities or []):
        act_el = etree.SubElement(activities_el, "Activity")
        _add(act_el, "ID", activity.activity_line_id or str(activity.id))
        _add(act_el, "Code", activity.code)

        # Decision: prefer the activity's stored decision (set by the decision
        # service when the auth record was issued); fall back to looking up
        # the approved_activities JSONB entry.
        approved_entry = approved_by_id.get(str(activity.id))
        decision_val = (
            activity.decision
            or (approved_entry.get("decision") if approved_entry else None)
            or ("approved" if decision == "full_auth" else "denied")
        )
        _add(act_el, "Decision", decision_val)

        approved_amount = activity.approved_amount_aed
        if approved_amount is None and approved_entry:
            approved_amount = approved_entry.get("approved_amount_aed")
        if approved_amount is not None:
            _add(act_el, "ApprovedAmount", str(approved_amount))

        denial_code = activity.denial_code
        if not denial_code and approved_entry:
            codes = approved_entry.get("denial_codes") or []
            denial_code = codes[0] if codes else None
        if denial_code:
            _add(act_el, "DenialCode", denial_code)

    return etree.tostring(
        root,
        pretty_print=True,
        xml_declaration=True,
        encoding="UTF-8",
    ).decode("utf-8")


def _add(parent, tag: str, text: str | None) -> None:
    from lxml import etree
    el = etree.SubElement(parent, tag)
    el.text = text or ""
