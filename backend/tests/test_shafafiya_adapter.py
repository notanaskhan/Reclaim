"""Tests for ShafafiyaXMLAdapter."""

import pytest
from backend.app.intake.shafafiya_adapter import ShafafiyaXMLAdapter, PrescriptionRejectedError


SAMPLE_PRIOR_REQUEST_XML = """<?xml version="1.0" encoding="UTF-8"?>
<Prior.Request>
  <Header>
    <SenderID>DHA-CLINIC-001</SenderID>
    <ReceiverID>DAMAN-001</ReceiverID>
    <TransactionDate>2025-05-01T10:00:00</TransactionDate>
    <RecordCount>1</RecordCount>
    <DispositionFlag>TEST</DispositionFlag>
  </Header>
  <Authorization>
    <Type>Authorization</Type>
    <ID>DHA-CLINIC-001-AUTH-00001</ID>
    <MemberID>MEM000001</MemberID>
    <PayerID>DAMAN</PayerID>
    <DateOrdered>2025-05-01</DateOrdered>
    <Encounter>
      <FacilityID>DHA-CLINIC-001</FacilityID>
      <Type>2</Type>
    </Encounter>
    <Diagnosis>
      <Type>Principal</Type>
      <Code>M17.11</Code>
    </Diagnosis>
    <Activity>
      <ID>ACT-1</ID>
      <Start>2025-05-10</Start>
      <Type>3</Type>
      <Code>27447</Code>
      <Quantity>1</Quantity>
      <Net>35000</Net>
      <Clinician>DOH-10000</Clinician>
    </Activity>
  </Authorization>
</Prior.Request>"""

PRESCRIPTION_XML = """<?xml version="1.0" encoding="UTF-8"?>
<Prior.Request>
  <Header>
    <SenderID>DHA-CLINIC-001</SenderID>
    <ReceiverID>DAMAN-001</ReceiverID>
    <TransactionDate>2025-05-01T10:00:00</TransactionDate>
    <DispositionFlag>TEST</DispositionFlag>
  </Header>
  <Authorization>
    <Type>Prescription</Type>
    <ID>DHA-CLINIC-001-PRESC-00001</ID>
    <MemberID>MEM000001</MemberID>
    <PayerID>DAMAN</PayerID>
  </Authorization>
</Prior.Request>"""


def test_parse_valid_prior_request():
    adapter = ShafafiyaXMLAdapter()
    result = adapter.adapt(SAMPLE_PRIOR_REQUEST_XML, tenant_id="00000000-0000-0000-0000-000000000001")

    assert result.authorization_id == "DHA-CLINIC-001-AUTH-00001"
    assert result.authorization_type == "authorization"
    assert result.member_id == "MEM000001"
    assert result.payer_id == "DAMAN"
    assert result.sender_id == "DHA-CLINIC-001"
    assert result.encounter_type == 2
    assert len(result.diagnoses) == 1
    assert result.diagnoses[0].code == "M17.11"
    assert result.diagnoses[0].type == "principal"
    assert len(result.activities) == 1
    assert result.activities[0].code == "27447"
    assert result.activities[0].net_amount_aed == 35000.0
    assert result.source_channel == "shafafiya"
    assert result.disposition_flag == "TEST"


def test_prescription_rejected():
    adapter = ShafafiyaXMLAdapter()
    with pytest.raises(PrescriptionRejectedError):
        adapter.adapt(PRESCRIPTION_XML, tenant_id="00000000-0000-0000-0000-000000000001")


def test_missing_authorization_element():
    from backend.app.intake.shafafiya_adapter import ShafafiyaAdapterError
    bad_xml = "<Prior.Request><Header><SenderID>X</SenderID></Header></Prior.Request>"
    adapter = ShafafiyaXMLAdapter()
    with pytest.raises(ShafafiyaAdapterError):
        adapter.adapt(bad_xml, tenant_id="00000000-0000-0000-0000-000000000001")
