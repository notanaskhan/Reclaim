"""
PriorRequestInternal — the canonical internal model.
All adapters (Shafafiya XML, web form, TPA API) produce this object.
The pipeline downstream never sees the source format.
Mirrors Shafafiya PriorRequest XML schema with additional ReClaim fields.
"""

from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field, field_validator


class ObservationInternal(BaseModel):
    type: str | None = None
    code: str | None = None
    value: str | None = None
    value_type: str | None = None


class ActivityInternal(BaseModel):
    id: str  # Shafafiya Activity.ID (unique within request)
    type: int  # 1=drug generic, 3=CPT, 4=HCPCS, 5=dental, 8=service
    code: str
    code_description: str | None = None
    start_date: datetime | None = None
    quantity: float = 1.0
    net_amount_aed: float = 0.0
    clinician_id: str | None = None  # DHA/DoH license number
    ordering_clinician_id: str | None = None
    prior_authorization_id: str | None = None  # bridge to ClaimIQ
    observations: list[ObservationInternal] = Field(default_factory=list)
    attachments_base64: list[dict[str, str]] = Field(default_factory=list)  # {filename, content_type, data}


class DiagnosisInternal(BaseModel):
    type: str  # principal | secondary | admitting
    code: str  # ICD-10-CM
    code_description: str | None = None
    dxinfo_type: str | None = None
    dxinfo_code: str | None = None
    present_on_admission: bool | None = None


class ResubmissionInternal(BaseModel):
    comment: str | None = None
    attachments_base64: list[dict[str, str]] = Field(default_factory=list)


class PriorRequestInternal(BaseModel):
    """
    Canonical internal representation of a prior authorisation request.
    Produced by all intake adapters.
    """

    # Header fields (from Shafafiya Header)
    sender_id: str | None = None
    receiver_id: str | None = None
    transaction_date: datetime | None = None
    disposition_flag: str = "TEST"  # PRODUCTION | TEST — default TEST for safety

    # Authorization fields
    authorization_id: str  # Globally unique, starts with SenderID
    authorization_type: str  # authorization | prescription | cancellation
    member_id: str  # exactly as printed on insurance card
    emirates_id: str | None = None
    payer_id: str | None = None
    date_ordered: datetime | None = None

    # Encounter
    encounter_facility_id: str | None = None
    encounter_type: int | None = None  # 1=Outpatient, 2=Inpatient, 3=Daycase, etc.

    # Clinical data
    diagnoses: list[DiagnosisInternal] = Field(default_factory=list)
    activities: list[ActivityInternal] = Field(default_factory=list)

    # Resubmission (complaint/correction)
    resubmission: ResubmissionInternal | None = None
    resubmission_type: str | None = None  # correction | complaint

    # ReClaim internal fields
    source_channel: str = "shafafiya"  # shafafiya | web_form | tpa_api
    tenant_id: str | None = None
    raw_xml: str | None = None  # preserved from Shafafiya source

    @field_validator("authorization_type")
    @classmethod
    def validate_auth_type(cls, v: str) -> str:
        valid = {"authorization", "prescription", "cancellation"}
        if v.lower() not in valid:
            raise ValueError(f"authorization_type must be one of {valid}")
        return v.lower()

    @field_validator("disposition_flag")
    @classmethod
    def validate_disposition(cls, v: str) -> str:
        return v.upper() if v else "TEST"

    @property
    def is_prescription(self) -> bool:
        return self.authorization_type == "prescription"

    @property
    def is_complaint(self) -> bool:
        return self.resubmission_type == "complaint"

    @property
    def all_procedure_codes(self) -> list[str]:
        return [a.code for a in self.activities]

    @property
    def all_diagnosis_codes(self) -> list[str]:
        return [d.code for d in self.diagnoses]
