"""
Development seed script — populates the database with synthetic data for local testing.
30 members, 3 policy types, 20 prior auth scenarios.
Run: python -m backend.app.services.seed
"""

import asyncio
import uuid
from datetime import datetime, timedelta

from faker import Faker

from backend.app.core.auth import hash_password
from backend.app.core.database import AsyncSessionLocal
from backend.app.core.logging import configure_logging, get_logger

configure_logging()
logger = get_logger(__name__)

fake = Faker(["en_US", "ar_AA"])


async def seed_all() -> None:
    async with AsyncSessionLocal() as db:
        tenant = await _seed_tenant(db)
        users = await _seed_users(db, tenant.id)
        providers = await _seed_providers(db, tenant.id)
        clinicians = await _seed_clinicians(db, tenant.id, providers)
        persons = await _seed_persons(db, tenant.id)
        policies = await _seed_policies(db, tenant.id, persons)
        await _seed_benefit_schedules(db, tenant.id, "DAMAN")
        requests = await _seed_prior_requests(db, tenant.id, persons, policies, providers, clinicians)
        await db.commit()

    logger.info(
        "Seed complete",
        tenant=str(tenant.id),
        users=len(users),
        providers=len(providers),
        persons=len(persons),
        requests=len(requests),
    )


async def _seed_tenant(db):
    from sqlalchemy import select
    from backend.app.db.models import Tenant

    existing = await db.execute(select(Tenant).where(Tenant.license_id == "DAMAN-001"))
    t = existing.scalar_one_or_none()
    if t:
        return t

    tenant = Tenant(
        id=uuid.UUID("00000000-0000-0000-0000-000000000001"),
        name="ReClaim Dev TPA",
        license_id="DAMAN-001",
        type="TPA",
        emirate="abu_dhabi",
        active=True,
    )
    db.add(tenant)
    await db.flush()
    return tenant


async def _seed_users(db, tenant_id: uuid.UUID) -> list:
    from backend.app.db.models import User
    from sqlalchemy import select

    existing = await db.execute(select(User).where(User.tenant_id == tenant_id))
    if existing.scalars().all():
        return []

    users = [
        User(
            tenant_id=tenant_id,
            email="reviewer@reclaim.dev",
            name="Dr. Sarah Al-Mansouri",
            hashed_password=hash_password("reviewer123"),
            role="reviewer",
            medical_license_number="DOH-12345",
            active=True,
        ),
        User(
            tenant_id=tenant_id,
            email="admin@reclaim.dev",
            name="Ahmed Hassan",
            hashed_password=hash_password("admin123"),
            role="admin",
            active=True,
        ),
    ]
    for u in users:
        db.add(u)
    await db.flush()
    return users


async def _seed_providers(db, tenant_id: uuid.UUID) -> list:
    from backend.app.db.models import Provider

    providers_data = [
        {"facility_id": "DHA-CLINIC-001", "facility_name": "Al Noor Hospital Abu Dhabi", "facility_type": "Hospital", "emirate": "abu_dhabi", "network_status": "in_network", "jawda_certified": True},
        {"facility_id": "DHA-CLINIC-002", "facility_name": "Mediclinic City Hospital", "facility_type": "Hospital", "emirate": "dubai", "network_status": "in_network", "jawda_certified": True},
        {"facility_id": "DHA-CLINIC-003", "facility_name": "NMC Specialty Hospital", "facility_type": "Specialty Clinic", "emirate": "abu_dhabi", "network_status": "in_network", "jawda_certified": False},
        {"facility_id": "DHA-CLINIC-004", "facility_name": "Burjeel Hospital", "facility_type": "Hospital", "emirate": "abu_dhabi", "network_status": "out_of_network", "jawda_certified": False},
    ]

    providers = []
    for p in providers_data:
        provider = Provider(tenant_id=tenant_id, active=True, **p)
        db.add(provider)
        providers.append(provider)
    await db.flush()
    return providers


async def _seed_clinicians(db, tenant_id: uuid.UUID, providers: list) -> list:
    from backend.app.db.models import Clinician

    clinicians = []
    provider = providers[0]
    for i in range(5):
        c = Clinician(
            tenant_id=tenant_id,
            provider_id=provider.id,
            clinician_id=f"DOH-{10000 + i}",
            name=f"Dr. {fake.last_name()} {fake.first_name()}",
            specialty_code=["INT", "CARD", "ORTHO", "NEURO", "DERM"][i],
            specialty_name=["Internal Medicine", "Cardiology", "Orthopaedics", "Neurology", "Dermatology"][i],
            active=True,
        )
        db.add(c)
        clinicians.append(c)
    await db.flush()
    return clinicians


async def _seed_persons(db, tenant_id: uuid.UUID) -> list:
    from backend.app.db.models import Person

    persons = []
    for i in range(30):
        year = 1970 + (i % 40)
        person = Person(
            tenant_id=tenant_id,
            member_id=f"MEM{100000 + i:06d}",
            emirates_id=f"784-{year}-{1000000 + i:07d}-{i % 10}",
            first_name=fake.first_name(),
            last_name=fake.last_name(),
            birth_date=datetime(year, (i % 12) + 1, (i % 28) + 1),
            gender="M" if i % 2 == 0 else "F",
            nationality="UAE" if i < 10 else "EXP",
        )
        db.add(person)
        persons.append(person)
    await db.flush()
    return persons


async def _seed_policies(db, tenant_id: uuid.UUID, persons: list) -> list:
    from backend.app.db.models import Policy

    product_types = ["basic", "enhanced", "vip"]
    policies = []
    for i, person in enumerate(persons):
        policy = Policy(
            tenant_id=tenant_id,
            person_id=person.id,
            insurer_id="DAMAN",
            package_name=f"Plan {product_types[i % 3].title()}",
            product_type=product_types[i % 3],
            start_date=datetime(2025, 1, 1),
            expiry_date=datetime(2025, 12, 31),
            status="active",
        )
        db.add(policy)
        policies.append(policy)
    await db.flush()
    return policies


async def _seed_benefit_schedules(db, tenant_id: uuid.UUID, insurer_id: str) -> None:
    from backend.app.db.models import BenefitSchedule

    activities = [
        ("70553", 3, True, True),   # MRI Brain
        ("27447", 3, True, True),   # Total Knee Replacement
        ("93458", 3, True, True),   # Coronary Angiography
        ("45378", 3, True, True),   # Colonoscopy
        ("97110", 8, True, False),  # Physiotherapy
        ("99213", 8, True, False),  # Office Visit — no preauth
        ("J0135", 1, False, True),  # Biologic injection — enhanced/vip only
    ]

    for product_type in ["basic", "enhanced", "vip"]:
        for code, act_type, covered, requires_preauth in activities:
            # Biologic only covered for enhanced/vip
            if code == "J0135" and product_type == "basic":
                covered = False

            db.add(BenefitSchedule(
                tenant_id=tenant_id,
                insurer_id=insurer_id,
                product_type=product_type,
                activity_code=code,
                activity_type=act_type,
                covered=covered,
                annual_limit_aed=50000.0 if product_type == "basic" else (100000.0 if product_type == "enhanced" else None),
                visit_limit=20 if code == "97110" else None,
                waiting_period_days=180 if code == "27447" else 0,
                requires_preauth=requires_preauth,
                mandatory_tariff_rate=None,
                effective_date=datetime(2025, 1, 1),
            ))


async def _seed_prior_requests(db, tenant_id, persons, policies, providers, clinicians) -> list:
    from backend.app.db.models import PriorRequest, Diagnosis, Activity, ReviewerQueue
    from backend.app.services.audit import append_audit_log
    from datetime import timezone

    scenarios = [
        {"dx": "M17.11", "code": "27447", "act_type": 3, "amount": 35000.0, "enc": 2, "status": "received"},
        {"dx": "G35", "code": "70553", "act_type": 3, "amount": 1200.0, "enc": 1, "status": "received"},
        {"dx": "I20", "code": "93458", "act_type": 3, "amount": 8000.0, "enc": 2, "status": "processing"},
        {"dx": "K92.1", "code": "45378", "act_type": 3, "amount": 3500.0, "enc": 3, "status": "received"},
        {"dx": "M54.5", "code": "97110", "act_type": 8, "amount": 450.0, "enc": 1, "status": "received"},
        {"dx": "L40.0", "code": "J0135", "act_type": 1, "amount": 12000.0, "enc": 1, "status": "pending_info"},
    ]

    requests = []
    for i, scenario in enumerate(scenarios):
        person = persons[i % len(persons)]
        policy = policies[i % len(policies)]
        provider = providers[i % len(providers)]
        clinician = clinicians[i % len(clinicians)]

        pr = PriorRequest(
            tenant_id=tenant_id,
            shafafiya_authorization_id=f"{provider.facility_id}-AUTH-{100 + i:05d}",
            sender_id=provider.facility_id,
            receiver_id="DAMAN-001",
            member_id=person.id,
            policy_id=policy.id,
            provider_id=provider.id,
            payer_id="DAMAN",
            transaction_date=datetime.now(timezone.utc) - timedelta(hours=i * 3),
            authorization_type="authorization",
            encounter_type=scenario["enc"],
            status=scenario["status"],
            source_channel="shafafiya",
            disposition_flag="TEST",
        )
        db.add(pr)
        await db.flush()

        db.add(Diagnosis(prior_request_id=pr.id, type="principal", code=scenario["dx"]))
        db.add(Activity(
            prior_request_id=pr.id,
            activity_line_id=f"ACT-{i+1}",
            activity_type=scenario["act_type"],
            code=scenario["code"],
            quantity=1.0,
            net_amount_aed=scenario["amount"],
            ordering_clinician_id=clinician.clinician_id,
        ))

        # Add to reviewer queue for 'received' and 'processing' items
        if scenario["status"] in ("received", "processing", "pending_info"):
            db.add(ReviewerQueue(
                tenant_id=tenant_id,
                prior_request_id=pr.id,
                priority="urgent" if scenario["enc"] == 2 else "standard",
                queue_status="pending",
                sla_deadline=datetime.now(timezone.utc) + timedelta(hours=24 if scenario["enc"] != 2 else 4),
                is_complaint=False,
            ))

        await append_audit_log(
            db=db,
            tenant_id=tenant_id,
            prior_request_id=pr.id,
            event_type="request_received",
            actor_type="system",
            event_data={"source": "seed_data", "scenario": i},
        )

        requests.append(pr)

    return requests


if __name__ == "__main__":
    asyncio.run(seed_all())
