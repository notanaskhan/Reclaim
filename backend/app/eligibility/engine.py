"""
Eligibility Rules Engine — fully deterministic, no LLM.
8 checks executed in order, fail-fast on any failure.
All checks return EligibilityCheckResult.
Results written to audit_logs before AI layer is invoked.

DATE COMPARISONS:
  All comparisons against Policy.start_date / Policy.expiry_date /
  BenefitSchedule.waiting_period_days are done at calendar-day granularity
  using `.date()` objects on both sides. Mixing tz-aware and tz-naive
  datetimes was the source of subtle bugs — it is no longer permitted in
  this module.
"""

import re
import uuid
from dataclasses import dataclass
from datetime import date, datetime, timezone

from sqlalchemy import and_, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.core.logging import get_logger
from backend.app.db.models import BenefitSchedule, Person, Policy, PriorRequest, Provider
from backend.app.intake.models import PriorRequestInternal


def _to_date(value: datetime | date | None) -> date | None:
    """Reduce a datetime (tz-aware or naive) to a calendar date for comparison."""
    if value is None:
        return None
    if isinstance(value, datetime):
        return value.date()
    return value

logger = get_logger(__name__)

EMIRATES_ID_PATTERN = re.compile(r"^784-\d{4}-\d{7}-\d$")


@dataclass
class EligibilityCheckResult:
    check_name: str
    passed: bool
    denial_code: str | None
    reason: str


@dataclass
class EligibilityResult:
    passed: bool
    failed_check: str | None
    denial_code: str | None
    checks: list[EligibilityCheckResult]

    @property
    def summary(self) -> dict:
        return {
            "passed": self.passed,
            "failed_check": self.failed_check,
            "denial_code": self.denial_code,
            "checks": [
                {
                    "check_name": c.check_name,
                    "passed": c.passed,
                    "denial_code": c.denial_code,
                    "reason": c.reason,
                }
                for c in self.checks
            ],
        }


class EligibilityEngine:
    """
    Runs all 8 eligibility checks against a PriorRequestInternal.
    Calls Shafafiya GetPersonInsuranceHistory for member active check.
    Stubbed in development — uses local DB.
    """

    def __init__(self, db: AsyncSession):
        self.db = db

    async def run(
        self,
        request: PriorRequestInternal,
        service_date: datetime | None = None,
        exclude_prior_request_id: uuid.UUID | None = None,
    ) -> EligibilityResult:
        """
        exclude_prior_request_id: when re-running eligibility for an existing
        DB record (e.g. inside a Celery task that already persisted the
        request as 'processing'), pass the row's UUID so the duplicate check
        does not match the request against itself.
        """
        if service_date is None:
            service_date = datetime.now(timezone.utc)
        self._exclude_prior_request_id = exclude_prior_request_id

        checks: list[EligibilityCheckResult] = []

        # Check 1: EmiratesID format
        check1 = self._check_emirates_id_format(request.emirates_id)
        checks.append(check1)
        if not check1.passed:
            return EligibilityResult(passed=False, failed_check=check1.check_name, denial_code=check1.denial_code, checks=checks)

        # Check 2: Member active on policy
        check2 = await self._check_member_active(request, service_date)
        checks.append(check2)
        if not check2.passed:
            return EligibilityResult(passed=False, failed_check=check2.check_name, denial_code=check2.denial_code, checks=checks)

        # Check 3–6 require the policy record — fetch it
        policy = await self._get_active_policy(request, service_date)

        # Check 3: Policy coverage per activity code
        check3 = await self._check_policy_coverage(request, policy)
        checks.append(check3)
        if not check3.passed:
            return EligibilityResult(passed=False, failed_check=check3.check_name, denial_code=check3.denial_code, checks=checks)

        # Check 4: Procedure requires pre-auth (confirm it does, not that it doesn't)
        check4 = await self._check_requires_preauth(request, policy)
        checks.append(check4)
        if not check4.passed:
            return EligibilityResult(passed=False, failed_check=check4.check_name, denial_code=check4.denial_code, checks=checks)

        # Check 5: Waiting period
        check5 = await self._check_waiting_period(request, policy, service_date)
        checks.append(check5)
        if not check5.passed:
            return EligibilityResult(passed=False, failed_check=check5.check_name, denial_code=check5.denial_code, checks=checks)

        # Check 6: Benefit limits
        check6 = await self._check_benefit_limits(request, policy)
        checks.append(check6)
        if not check6.passed:
            return EligibilityResult(passed=False, failed_check=check6.check_name, denial_code=check6.denial_code, checks=checks)

        # Check 7: Provider network
        check7 = await self._check_provider_network(request)
        checks.append(check7)
        if not check7.passed:
            return EligibilityResult(passed=False, failed_check=check7.check_name, denial_code=check7.denial_code, checks=checks)

        # Check 8: Duplicate detection
        check8 = await self._check_duplicate(request, service_date)
        checks.append(check8)
        if not check8.passed:
            return EligibilityResult(passed=False, failed_check=check8.check_name, denial_code=check8.denial_code, checks=checks)

        return EligibilityResult(passed=True, failed_check=None, denial_code=None, checks=checks)

    # ── Check 1: EmiratesID format ─────────────────────────────────────────

    def _check_emirates_id_format(self, emirates_id: str | None) -> EligibilityCheckResult:
        if not emirates_id:
            return EligibilityCheckResult(
                check_name="emirates_id_format",
                passed=False,
                denial_code="ELIG-001",
                reason="EmiratesID is required for all requests from 2013 onwards",
            )
        if not EMIRATES_ID_PATTERN.match(emirates_id):
            return EligibilityCheckResult(
                check_name="emirates_id_format",
                passed=False,
                denial_code="ELIG-001",
                reason=f"Invalid EmiratesID format '{emirates_id}'. Expected: 784-YYYY-NNNNNNN-C",
            )
        return EligibilityCheckResult(
            check_name="emirates_id_format",
            passed=True,
            denial_code=None,
            reason="EmiratesID format valid",
        )

    # ── Check 2: Member active ─────────────────────────────────────────────

    async def _check_member_active(
        self, request: PriorRequestInternal, service_date: datetime
    ) -> EligibilityCheckResult:
        # In development: check local DB. In production: call Shafafiya GetPersonInsuranceHistory.
        person_result = await self.db.execute(
            select(Person).where(
                Person.emirates_id == request.emirates_id,
                Person.tenant_id == uuid.UUID(request.tenant_id) if request.tenant_id else Person.emirates_id == request.emirates_id,
            )
        )
        person = person_result.scalar_one_or_none()

        if not person:
            # Try by member_id if emirates_id lookup fails
            person_result2 = await self.db.execute(
                select(Person).where(Person.member_id == request.member_id)
            )
            person = person_result2.scalar_one_or_none()

        if not person:
            return EligibilityCheckResult(
                check_name="member_active",
                passed=False,
                denial_code="ELIG-005",
                reason=f"Member not found: member_id={request.member_id}",
            )

        # Check active policy covering service date (date-level comparison —
        # we never compare tz-aware datetimes against the DB columns directly)
        service_d = _to_date(service_date)
        policy_result = await self.db.execute(
            select(Policy).where(
                Policy.person_id == person.id,
                Policy.status == "active",
                func.date(Policy.start_date) <= service_d,
                func.date(Policy.expiry_date) >= service_d,
            )
        )
        policy = policy_result.scalar_one_or_none()

        if not policy:
            return EligibilityCheckResult(
                check_name="member_active",
                passed=False,
                denial_code="ELIG-006",
                reason=f"No active policy for member on service date {service_d}",
            )

        return EligibilityCheckResult(
            check_name="member_active",
            passed=True,
            denial_code=None,
            reason="Member has active policy on requested service date",
        )

    # ── Check 3: Policy coverage ───────────────────────────────────────────

    async def _check_policy_coverage(
        self, request: PriorRequestInternal, policy: Policy | None
    ) -> EligibilityCheckResult:
        if not policy:
            return EligibilityCheckResult(
                check_name="policy_coverage",
                passed=False,
                denial_code="NCOV-001",
                reason="No policy found to check coverage against",
            )

        for activity in request.activities:
            result = await self.db.execute(
                select(BenefitSchedule).where(
                    BenefitSchedule.tenant_id == policy.tenant_id,
                    BenefitSchedule.insurer_id == policy.insurer_id,
                    BenefitSchedule.product_type == policy.product_type,
                    BenefitSchedule.activity_code == activity.code,
                    BenefitSchedule.covered == True,  # noqa: E712
                )
            )
            schedule = result.scalar_one_or_none()
            if not schedule:
                return EligibilityCheckResult(
                    check_name="policy_coverage",
                    passed=False,
                    denial_code="NCOV-001",
                    reason=f"Activity code {activity.code} not covered under {policy.product_type} plan",
                )

        return EligibilityCheckResult(
            check_name="policy_coverage",
            passed=True,
            denial_code=None,
            reason="All requested activity codes covered under policy",
        )

    # ── Check 4: Requires pre-auth ─────────────────────────────────────────

    async def _check_requires_preauth(
        self, request: PriorRequestInternal, policy: Policy | None
    ) -> EligibilityCheckResult:
        """
        Check 4 is INFORMATIONAL ONLY. A request for a procedure that does
        not require pre-auth is not a denial reason — the provider may have
        submitted it for documentation. We log the anomaly for ops visibility
        but always pass the check. Never returns a denial code here.
        """
        if not policy:
            return EligibilityCheckResult(
                check_name="requires_preauth",
                passed=True,
                denial_code=None,
                reason="No policy to check preauth requirement",
            )

        not_required_codes: list[str] = []
        for activity in request.activities:
            result = await self.db.execute(
                select(BenefitSchedule).where(
                    BenefitSchedule.tenant_id == policy.tenant_id,
                    BenefitSchedule.insurer_id == policy.insurer_id,
                    BenefitSchedule.product_type == policy.product_type,
                    BenefitSchedule.activity_code == activity.code,
                )
            )
            schedule = result.scalar_one_or_none()
            if schedule and not schedule.requires_preauth:
                not_required_codes.append(activity.code)
                logger.warning(
                    "preauth_not_required",
                    activity_code=activity.code,
                    member_id=request.member_id,
                    product_type=policy.product_type,
                )

        if not_required_codes:
            return EligibilityCheckResult(
                check_name="requires_preauth",
                passed=True,
                denial_code=None,
                reason=(
                    f"Activity {', '.join(not_required_codes)} does not require prior authorisation "
                    f"— submitted for informational purposes"
                ),
            )

        return EligibilityCheckResult(
            check_name="requires_preauth",
            passed=True,
            denial_code=None,
            reason="Pre-authorisation required and confirmed for all activities",
        )

    # ── Check 5: Waiting period ────────────────────────────────────────────

    async def _check_waiting_period(
        self, request: PriorRequestInternal, policy: Policy | None, service_date: datetime
    ) -> EligibilityCheckResult:
        if not policy:
            return EligibilityCheckResult(
                check_name="waiting_period",
                passed=True,
                denial_code=None,
                reason="No policy found",
            )

        from datetime import timedelta
        service_d = _to_date(service_date)
        policy_start_d = _to_date(policy.start_date)

        for activity in request.activities:
            result = await self.db.execute(
                select(BenefitSchedule).where(
                    BenefitSchedule.tenant_id == policy.tenant_id,
                    BenefitSchedule.insurer_id == policy.insurer_id,
                    BenefitSchedule.product_type == policy.product_type,
                    BenefitSchedule.activity_code == activity.code,
                )
            )
            schedule = result.scalar_one_or_none()
            if schedule and schedule.waiting_period_days and schedule.waiting_period_days > 0:
                if policy_start_d is None:
                    continue
                earliest_d = policy_start_d + timedelta(days=schedule.waiting_period_days)
                if service_d is not None and service_d < earliest_d:
                    return EligibilityCheckResult(
                        check_name="waiting_period",
                        passed=False,
                        denial_code="NCOV-025",
                        reason=(
                            f"Activity {activity.code} has {schedule.waiting_period_days}-day waiting period. "
                            f"Eligible from {earliest_d}"
                        ),
                    )

        return EligibilityCheckResult(
            check_name="waiting_period",
            passed=True,
            denial_code=None,
            reason="Waiting period satisfied for all activities",
        )

    # ── Check 6: Benefit limits ────────────────────────────────────────────

    async def _check_benefit_limits(
        self, request: PriorRequestInternal, policy: Policy | None
    ) -> EligibilityCheckResult:
        if not policy:
            return EligibilityCheckResult(
                check_name="benefit_limits",
                passed=True,
                denial_code=None,
                reason="No policy found",
            )

        for activity in request.activities:
            result = await self.db.execute(
                select(BenefitSchedule).where(
                    BenefitSchedule.tenant_id == policy.tenant_id,
                    BenefitSchedule.insurer_id == policy.insurer_id,
                    BenefitSchedule.product_type == policy.product_type,
                    BenefitSchedule.activity_code == activity.code,
                )
            )
            schedule = result.scalar_one_or_none()
            if not schedule:
                continue

            if schedule.annual_limit_aed is not None:
                # Calculate YTD usage for this activity code
                from sqlalchemy import extract, func
                from backend.app.db.models import Activity as ActivityModel
                ytd_result = await self.db.execute(
                    select(func.sum(ActivityModel.approved_amount_aed)).where(
                        ActivityModel.code == activity.code,
                        ActivityModel.decision == "approved",
                        extract("year", ActivityModel.created_at) == datetime.now().year,
                    )
                )
                ytd_used = float(ytd_result.scalar() or 0)
                if ytd_used + activity.net_amount_aed > float(schedule.annual_limit_aed):
                    return EligibilityCheckResult(
                        check_name="benefit_limits",
                        passed=False,
                        denial_code="BENX-002",
                        reason=(
                            f"Annual limit of AED {schedule.annual_limit_aed} would be exceeded. "
                            f"YTD used: AED {ytd_used:.2f}, Requested: AED {activity.net_amount_aed:.2f}"
                        ),
                    )

        return EligibilityCheckResult(
            check_name="benefit_limits",
            passed=True,
            denial_code=None,
            reason="Benefit limits not exceeded",
        )

    # ── Check 7: Provider network ──────────────────────────────────────────

    async def _check_provider_network(self, request: PriorRequestInternal) -> EligibilityCheckResult:
        if not request.encounter_facility_id:
            return EligibilityCheckResult(
                check_name="provider_network",
                passed=True,
                denial_code=None,
                reason="No facility ID provided — skipping network check",
            )

        result = await self.db.execute(
            select(Provider).where(Provider.facility_id == request.encounter_facility_id)
        )
        provider = result.scalar_one_or_none()

        if not provider:
            return EligibilityCheckResult(
                check_name="provider_network",
                passed=False,
                denial_code="ELIG-007",
                reason=f"Provider {request.encounter_facility_id} not found in network",
            )

        if provider.network_status == "out_of_network":
            return EligibilityCheckResult(
                check_name="provider_network",
                passed=False,
                denial_code="ELIG-007",
                reason=f"Provider {provider.facility_name} is out-of-network",
            )

        return EligibilityCheckResult(
            check_name="provider_network",
            passed=True,
            denial_code=None,
            reason=f"Provider {provider.facility_name} is in-network",
        )

    # ── Check 8: Duplicate detection ──────────────────────────────────────

    async def _check_duplicate(
        self, request: PriorRequestInternal, service_date: datetime
    ) -> EligibilityCheckResult:
        """
        Duplicate detection MUST be scoped to a single member. Two different
        members requesting the same CPT in the same 30-day window are NOT
        duplicates.

        Logic (FIX 5):
          Step 1 — resolve Person from request.member_id. If unknown, skip.
          Step 2 — query Activity → PriorRequest → Person, scoped to
                   Person.id == resolved_person.id.
          Step 3 — flag DUPL-001 only when a row exists for that same person.
        """
        from datetime import timedelta
        from backend.app.db.models import Activity as ActivityModel

        window_start = service_date - timedelta(days=30)

        # Step 1 — resolve Person
        person_result = await self.db.execute(
            select(Person).where(Person.member_id == request.member_id)
        )
        person = person_result.scalar_one_or_none()
        if not person:
            return EligibilityCheckResult(
                check_name="duplicate_detection",
                passed=True,
                denial_code=None,
                reason="Member not found — duplicate check skipped",
            )

        # Step 2 — query activities for the same person via explicit
        # Activity → PriorRequest → Person join chain
        exclude_id = getattr(self, "_exclude_prior_request_id", None)
        for activity in request.activities:
            conditions = [
                Person.id == person.id,
                PriorRequest.status.in_(["approved", "processing", "received"]),
                ActivityModel.code == activity.code,
                ActivityModel.created_at >= window_start,
            ]
            if exclude_id is not None:
                conditions.append(PriorRequest.id != exclude_id)
            result = await self.db.execute(
                select(ActivityModel)
                .join(PriorRequest, ActivityModel.prior_request_id == PriorRequest.id)
                .join(Person, PriorRequest.member_id == Person.id)
                .where(and_(*conditions))
                .limit(1)
            )
            existing = result.scalar_one_or_none()
            # Step 3 — only flag when match is for the same person
            if existing:
                return EligibilityCheckResult(
                    check_name="duplicate_detection",
                    passed=False,
                    denial_code="DUPL-001",
                    reason=(
                        f"Possible duplicate: activity {activity.code} was recently submitted or "
                        f"approved for member {request.member_id}"
                    ),
                )

        return EligibilityCheckResult(
            check_name="duplicate_detection",
            passed=True,
            denial_code=None,
            reason="No duplicate requests detected for this member",
        )

    # ── Helper ─────────────────────────────────────────────────────────────

    async def _get_active_policy(
        self, request: PriorRequestInternal, service_date: datetime
    ) -> Policy | None:
        person_result = await self.db.execute(
            select(Person).where(Person.member_id == request.member_id)
        )
        person = person_result.scalar_one_or_none()
        if not person:
            return None

        service_d = _to_date(service_date)
        policy_result = await self.db.execute(
            select(Policy).where(
                Policy.person_id == person.id,
                Policy.status == "active",
                func.date(Policy.start_date) <= service_d,
                func.date(Policy.expiry_date) >= service_d,
            )
        )
        return policy_result.scalar_one_or_none()
