"""
Tests for the eligibility rules engine.
Uses in-memory SQLite via SQLAlchemy for isolation.
"""

import pytest
from datetime import datetime, timedelta, timezone

from backend.app.eligibility.engine import EligibilityEngine, EMIRATES_ID_PATTERN
from backend.app.intake.models import ActivityInternal, DiagnosisInternal, PriorRequestInternal


# ── Emirates ID format tests ──────────────────────────────────────────────────

def test_emirates_id_valid():
    assert EMIRATES_ID_PATTERN.match("784-1990-1234567-1")


def test_emirates_id_invalid_format():
    assert not EMIRATES_ID_PATTERN.match("784-199-1234567-1")  # wrong year format
    assert not EMIRATES_ID_PATTERN.match("784-1990-123456-1")  # wrong id length
    assert not EMIRATES_ID_PATTERN.match("1234567890")  # completely wrong


def test_emirates_id_missing():
    engine = EligibilityEngine.__new__(EligibilityEngine)
    result = engine._check_emirates_id_format(None)
    assert not result.passed
    assert result.denial_code == "ELIG-001"


def test_emirates_id_valid_format():
    engine = EligibilityEngine.__new__(EligibilityEngine)
    result = engine._check_emirates_id_format("784-1990-1234567-1")
    assert result.passed
    assert result.denial_code is None


# ── PriorRequestInternal validation ──────────────────────────────────────────

def test_prescription_type_rejected():
    """
    V1 invariant (PRODUCT_BRIEF.md §1): prescription pre-auth is out of scope.
    Rejection happens at the intake-adapter layer, not the model layer —
    the model itself accepts `prescription` because it is a valid value in
    the Shafafiya standard. The Shafafiya adapter must raise
    PrescriptionRejectedError on a prescription-type PriorRequest XML.
    """
    from backend.app.intake.shafafiya_adapter import (
        PrescriptionRejectedError,
        ShafafiyaXMLAdapter,
    )

    xml = b"""<?xml version="1.0" encoding="UTF-8"?>
<Prior.Request>
  <Header>
    <SenderID>PROV-001</SenderID>
    <ReceiverID>TPA-001</ReceiverID>
    <DispositionFlag>TEST</DispositionFlag>
  </Header>
  <Authorization>
    <Type>Prescription</Type>
    <ID>TEST-RX-001</ID>
    <MemberID>MEM000001</MemberID>
  </Authorization>
</Prior.Request>"""

    adapter = ShafafiyaXMLAdapter()
    with pytest.raises(PrescriptionRejectedError):
        adapter.adapt(xml, tenant_id="00000000-0000-0000-0000-000000000001")


def test_valid_authorization_type():
    req = PriorRequestInternal(
        authorization_id="TEST-001",
        authorization_type="authorization",
        member_id="MEM000001",
    )
    assert req.authorization_type == "authorization"
    assert not req.is_prescription


def test_complaint_detection():
    req = PriorRequestInternal(
        authorization_id="TEST-002",
        authorization_type="authorization",
        member_id="MEM000002",
        resubmission_type="complaint",
    )
    assert req.is_complaint


def test_procedure_codes_extraction():
    req = PriorRequestInternal(
        authorization_id="TEST-003",
        authorization_type="authorization",
        member_id="MEM000003",
        activities=[
            ActivityInternal(id="A1", type=3, code="27447", quantity=1.0, net_amount_aed=35000.0),
            ActivityInternal(id="A2", type=3, code="70553", quantity=1.0, net_amount_aed=1200.0),
        ],
    )
    assert "27447" in req.all_procedure_codes
    assert "70553" in req.all_procedure_codes


# ── Duplicate detection: must be member-scoped (FIX 5) ────────────────────────

class _StubPerson:
    def __init__(self, person_id: str, member_id: str):
        self.id = person_id
        self.member_id = member_id


class _StubExecutionResult:
    def __init__(self, value):
        self._value = value

    def scalar_one_or_none(self):
        return self._value


def _is_persons_lookup(stmt) -> bool:
    sql = str(stmt).lower()
    return (
        "from persons" in sql
        and "from activities" not in sql
        and "from prior_requests" not in sql
    )


def _is_duplicate_query(stmt) -> bool:
    """
    The duplicate-detection query selects FROM activities and JOINs through
    prior_requests and persons.
    """
    sql = str(stmt).lower()
    return (
        "from activities" in sql
        and "join prior_requests" in sql
        and "join persons" in sql
    )


def _stmt_param_values(stmt) -> list:
    return list(stmt.compile().params.values())


def _stmt_carries_value(stmt, expected_value) -> bool:
    expected_str = str(expected_value)
    return any(str(v) == expected_str for v in _stmt_param_values(stmt))


class _MemberScopedDB:
    """
    Minimal AsyncSession stand-in that inspects each statement and returns
    scripted results based on the SQL it would compile to. Lets us assert
    the duplicate query is per-member without spinning up a real DB.
    """

    def __init__(self, member_to_person: dict[str, _StubPerson], duplicate_for_person: dict[str, bool]):
        self.member_to_person = member_to_person
        self.duplicate_for_person = duplicate_for_person
        self.executed_statements: list = []

    async def execute(self, stmt):
        self.executed_statements.append(stmt)

        # Person lookup by member_id
        if _is_persons_lookup(stmt):
            for member_id, person in self.member_to_person.items():
                if _stmt_carries_value(stmt, member_id):
                    return _StubExecutionResult(person)
            return _StubExecutionResult(None)

        # Duplicate lookup: must JOIN persons (per FIX 5 spec)
        if _is_duplicate_query(stmt):
            assert "join persons" in str(stmt).lower(), (
                "Check 8 query is missing the JOIN to persons — duplicate "
                "detection would produce false positives across members."
            )
            for person in self.member_to_person.values():
                if (
                    self.duplicate_for_person.get(person.id, False)
                    and _stmt_carries_value(stmt, person.id)
                ):
                    return _StubExecutionResult(object())
            return _StubExecutionResult(None)

        return _StubExecutionResult(None)


@pytest.mark.asyncio
async def test_duplicate_detection_is_member_scoped():
    """
    Two different members request the same CPT in the same window. The
    second member must NOT trip a duplicate match. Verifies the query
    includes a per-member filter (FIX 5).
    """
    member_a = _StubPerson("11111111-1111-1111-1111-111111111111", "MEM000001")
    member_b = _StubPerson("22222222-2222-2222-2222-222222222222", "MEM000002")

    db = _MemberScopedDB(
        member_to_person={member_a.member_id: member_a, member_b.member_id: member_b},
        duplicate_for_person={member_a.id: True, member_b.id: False},
    )

    engine = EligibilityEngine(db)  # type: ignore[arg-type]

    request_a = PriorRequestInternal(
        authorization_id="DUP-A",
        authorization_type="authorization",
        member_id=member_a.member_id,
        activities=[ActivityInternal(id="A1", type=3, code="27447", quantity=1.0, net_amount_aed=35000.0)],
    )
    request_b = PriorRequestInternal(
        authorization_id="DUP-B",
        authorization_type="authorization",
        member_id=member_b.member_id,
        activities=[ActivityInternal(id="A1", type=3, code="27447", quantity=1.0, net_amount_aed=35000.0)],
    )

    service_date = datetime.now(timezone.utc)

    # Member A: real duplicate — must fail with DUPL-001
    result_a = await engine._check_duplicate(request_a, service_date)
    assert result_a.passed is False
    assert result_a.denial_code == "DUPL-001"

    # Member B: same code but different member — must NOT be flagged
    result_b = await engine._check_duplicate(request_b, service_date)
    assert result_b.passed is True, (
        f"False positive: member B was flagged as duplicate when only member A "
        f"had a prior submission. Reason: {result_b.reason}"
    )
    assert result_b.denial_code is None
