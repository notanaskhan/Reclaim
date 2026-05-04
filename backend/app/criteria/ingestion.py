"""
Clinical criteria ingestion script.

⚠️  SYNTHETIC CRITERIA WARNING ⚠️
================================================================================
The criteria defined in `SYNTHETIC_CRITERIA` below are PLACEHOLDERS for local
development and integration testing only. They are written in plausible
clinical language but are NOT real DoH/DHA published guidelines.

DO NOT:
  - Demo to a TPA, insurer, or medical reviewer using only synthetic criteria.
    A trained reviewer will recognise fabricated wording in seconds.
  - Run a single real prior authorisation request through this system in
    production without first replacing every synthetic criterion with the
    actual DoH/DHA published guideline text.
  - Embed synthetic criteria into the production pgvector table — they will
    poison RAG retrieval results.

BEFORE PRODUCTION:
  1. Obtain the latest DoH and DHA clinical guideline PDFs (procurement / DoH portal).
  2. Use `ingest_document()` below to chunk and embed each real guideline.
  3. Mark synthetic criteria inactive: UPDATE clinical_criteria SET active=false
     WHERE source_document LIKE 'DoH Clinical Guidelines%V202%' (or use
     `mark_synthetic_inactive()` helper).
  4. Confirm via SELECT count(*) FROM clinical_criteria WHERE active=true that
     real guideline coverage is comprehensive for the procedure codes you accept.

The function `seed_synthetic_criteria()` will REFUSE to run in production
(APP_ENV=production) and will print a loud warning in any other environment.
================================================================================

Usage:
  python -m backend.app.criteria.ingestion          # seed synthetic (dev only)
  python -m backend.app.criteria.ingestion --real   # ingest real DoH PDFs
"""

import asyncio
import uuid
from datetime import datetime

from backend.app.core.logging import configure_logging, get_logger

configure_logging()
logger = get_logger(__name__)

# ── Synthetic seed criteria for local dev ─────────────────────────────────────
# Covers top UAE TPA procedure categories per HAAD/DoH encounter patterns

SYNTHETIC_CRITERIA: list[dict] = [
    # MRI / Imaging
    {
        "source_layer": "doh",
        "source_document": "DoH Clinical Guidelines — Diagnostic Imaging V2025.1",
        "source_section": "Section 3.1 — MRI Brain",
        "source_version": "V2025.1",
        "procedure_codes": ["70553", "70552", "70551"],
        "diagnosis_codes": ["G35", "G40", "R51", "G43"],
        "criterion_text": (
            "MRI brain with contrast is indicated for: (1) new or worsening neurological deficits, "
            "(2) suspected demyelinating disease (MS), (3) intractable headache unresponsive to 3+ "
            "months of conservative treatment with normal CT, (4) seizure disorder requiring "
            "treatment modification, (5) suspected brain tumour. Documentation required: "
            "neurological examination findings, prior imaging results, clinical history."
        ),
        "criterion_type": "indication",
    },
    {
        "source_layer": "doh",
        "source_document": "DoH Clinical Guidelines — Diagnostic Imaging V2025.1",
        "source_section": "Section 3.1 — MRI Contraindications",
        "source_version": "V2025.1",
        "procedure_codes": ["70553", "70552", "70551", "73721", "73722"],
        "diagnosis_codes": [],
        "criterion_text": (
            "MRI is contraindicated in patients with: (1) implanted cardiac pacemakers or "
            "defibrillators unless MRI-conditional devices, (2) cochlear implants, (3) certain "
            "metallic foreign bodies in critical locations, (4) ferromagnetic aneurysm clips. "
            "CT scan should be used as alternative imaging modality."
        ),
        "criterion_type": "contraindication",
    },
    # Orthopaedic Surgery
    {
        "source_layer": "doh",
        "source_document": "DoH Clinical Guidelines — Orthopaedic Surgery V2024.3",
        "source_section": "Section 2.4 — Total Knee Replacement",
        "source_version": "V2024.3",
        "procedure_codes": ["27447", "27446"],
        "diagnosis_codes": ["M17.11", "M17.12", "M17.31", "M17.32"],
        "criterion_text": (
            "Total knee arthroplasty (TKA) is indicated when ALL of the following are met: "
            "(1) Radiographic evidence of severe osteoarthritis (Kellgren-Lawrence Grade 3 or 4), "
            "(2) Persistent moderate-to-severe pain despite ≥6 months of conservative treatment "
            "including physiotherapy, NSAIDs, and weight management, (3) Significant functional "
            "impairment (KOOS or Oxford Knee Score documenting severe limitation), "
            "(4) BMI ≤40 or documented surgical risk assessment for BMI >40. "
            "Pre-operative documentation must include: X-ray (standing AP), lateral and skyline "
            "views, anaesthesia assessment, physiotherapy records."
        ),
        "criterion_type": "indication",
    },
    {
        "source_layer": "doh",
        "source_document": "DoH Clinical Guidelines — Orthopaedic Surgery V2024.3",
        "source_section": "Section 2.4 — TKA Prerequisites",
        "source_version": "V2024.3",
        "procedure_codes": ["27447", "27446"],
        "diagnosis_codes": ["M17.11", "M17.12"],
        "criterion_text": (
            "Prior to total knee arthroplasty, the following must be documented: "
            "(1) Failed conservative management for minimum 6 months (physiotherapy sessions, "
            "anti-inflammatory medications, intra-articular injections if appropriate), "
            "(2) Patient counselling regarding surgical risks, rehabilitation requirements, "
            "and expected outcomes, (3) Smoking cessation counselling for current smokers, "
            "(4) Diabetes controlled (HbA1c <8.0% within 3 months), "
            "(5) Cardiac clearance if indicated by ACC/AHA guidelines."
        ),
        "criterion_type": "prerequisite",
    },
    # Cardiac
    {
        "source_layer": "doh",
        "source_document": "DoH Clinical Guidelines — Cardiology V2025.1",
        "source_section": "Section 5.2 — Coronary Angiography",
        "source_version": "V2025.1",
        "procedure_codes": ["93454", "93455", "93456", "93457", "93458", "93459", "93460", "93461"],
        "diagnosis_codes": ["I20", "I21", "I22", "I25", "R00.1", "R07.4"],
        "criterion_text": (
            "Coronary angiography is indicated for: (1) Acute coronary syndrome (NSTEMI/STEMI) — "
            "emergent/urgent without prior authorisation required, (2) Stable angina with positive "
            "or equivocal non-invasive stress test, (3) Pre-operative assessment for high-risk "
            "non-cardiac surgery in patients with known CAD or multiple risk factors, "
            "(4) Unexplained heart failure with reduced ejection fraction <40%. "
            "Documentation required: ECG, cardiac biomarkers, stress test results, echocardiogram."
        ),
        "criterion_type": "indication",
    },
    # Physiotherapy
    {
        "source_layer": "doh",
        "source_document": "DoH Clinical Guidelines — Rehabilitation V2024.2",
        "source_section": "Section 1.1 — Physiotherapy",
        "source_version": "V2024.2",
        "procedure_codes": ["97110", "97112", "97116", "97530", "97140"],
        "diagnosis_codes": ["M54.5", "M54.4", "M54.3", "S93.4", "M25.5"],
        "criterion_text": (
            "Physiotherapy sessions are covered for: acute musculoskeletal injuries "
            "(up to 12 sessions per episode), post-surgical rehabilitation (as per surgical "
            "protocol, typically 20-30 sessions), chronic conditions with documented functional "
            "improvement. Pre-authorisation required for >12 sessions per episode. "
            "Documentation required: physiotherapy assessment, treatment plan, functional goals, "
            "progress notes demonstrating improvement."
        ),
        "criterion_type": "indication",
    },
    # Colonoscopy
    {
        "source_layer": "doh",
        "source_document": "DoH Clinical Guidelines — Gastroenterology V2024.1",
        "source_section": "Section 4.3 — Colonoscopy",
        "source_version": "V2024.1",
        "procedure_codes": ["45378", "45380", "45385"],
        "diagnosis_codes": ["K92.1", "K57", "Z12.11", "D12", "K63.5"],
        "criterion_text": (
            "Diagnostic colonoscopy is indicated for: (1) Colorectal cancer screening — "
            "age ≥45 or earlier with family history, (2) Evaluation of rectal bleeding or "
            "positive FOBT/FIT, (3) Evaluation of unexplained iron-deficiency anaemia, "
            "(4) Surveillance of prior adenomatous polyps (interval per risk stratification), "
            "(5) Inflammatory bowel disease evaluation and surveillance. "
            "Bowel preparation compliance and informed consent documentation required."
        ),
        "criterion_type": "indication",
    },
    # Dermatology — Biologic therapy
    {
        "source_layer": "doh",
        "source_document": "DoH Clinical Guidelines — Dermatology V2024.3",
        "source_section": "Section 6.2 — Biologic Therapy for Psoriasis",
        "source_version": "V2024.3",
        "procedure_codes": ["J0135", "J0717", "J3490"],
        "diagnosis_codes": ["L40.0", "L40.1", "L40.5"],
        "criterion_text": (
            "Biologic therapy (IL-17, IL-23, TNF inhibitors) for moderate-to-severe psoriasis "
            "requires ALL: (1) PASI score ≥10 or DLQI >10 at initiation, (2) Failure of "
            "minimum 2 conventional systemic therapies (methotrexate, ciclosporin, acitretin) "
            "OR documented contraindications to conventional therapy, (3) Negative TB screening "
            "(IGRA or Mantoux), (4) Hepatitis B and C serology negative or appropriately managed, "
            "(5) Dermatologist or rheumatologist prescription. "
            "Re-authorisation every 6 months with documented clinical response (PASI 75 or PASI 50 + DLQI <5)."
        ),
        "criterion_type": "indication",
    },
    # Diabetes — Continuous Glucose Monitoring
    {
        "source_layer": "doh",
        "source_document": "DoH Clinical Guidelines — Endocrinology V2025.1",
        "source_section": "Section 2.1 — CGM",
        "source_version": "V2025.1",
        "procedure_codes": ["95250", "95251"],
        "diagnosis_codes": ["E10", "E11", "E13"],
        "criterion_text": (
            "Continuous glucose monitoring (CGM) is covered for: (1) Type 1 diabetes mellitus — "
            "any patient on basal-bolus insulin or insulin pump, (2) Type 2 diabetes — "
            "patients on intensive insulin therapy (≥4 injections/day) with HbA1c >8% despite "
            "compliance, (3) Documented hypoglycaemia unawareness or recurrent severe hypoglycaemia. "
            "Documentation required: HbA1c within 3 months, current insulin regimen, "
            "SMBG log demonstrating ≥4 tests/day, endocrinologist review."
        ),
        "criterion_type": "indication",
    },
    # Sleep Study
    {
        "source_layer": "who",
        "source_document": "WHO Sleep Disorders Guidelines + DoH Adaptation",
        "source_section": "Obstructive Sleep Apnoea",
        "source_version": "WHO-2024-UAE",
        "procedure_codes": ["95808", "95810", "95811"],
        "diagnosis_codes": ["G47.3", "G47.30", "G47.31", "G47.33"],
        "criterion_text": (
            "Polysomnography (PSG) is indicated when: (1) Clinical suspicion of obstructive "
            "sleep apnoea (OSA) with ESS >10 OR witnessed apnoeic episodes, (2) Pre-operative "
            "assessment for bariatric surgery or major airway surgery, (3) Evaluation of "
            "continuous positive airway pressure (CPAP) titration, (4) Suspected central "
            "sleep apnoea or complex sleep-disordered breathing. "
            "Home sleep apnoea testing (HSAT) acceptable as initial test for uncomplicated "
            "suspected OSA. Full PSG required for complex cases or HSAT inconclusive."
        ),
        "criterion_type": "indication",
    },
]


async def seed_synthetic_criteria() -> None:
    """Seed the clinical_criteria table with synthetic data for development/testing.
    Refuses to run in production. Prints a loud warning otherwise."""
    from sqlalchemy import select
    from backend.app.core.config import get_settings
    from backend.app.core.database import AsyncSessionLocal
    from backend.app.db.models import ClinicalCriteria
    from backend.app.criteria.retrieval import get_embedding

    settings = get_settings()
    if settings.is_production:
        raise RuntimeError(
            "REFUSING TO SEED SYNTHETIC CRITERIA IN PRODUCTION. "
            "Use ingest_document() with real DoH/DHA guideline PDFs instead."
        )

    logger.warning(
        "⚠️  SEEDING SYNTHETIC CRITERIA — DEVELOPMENT USE ONLY ⚠️ "
        "These are NOT real DoH/DHA guidelines. Replace before any production usage.",
        count=len(SYNTHETIC_CRITERIA),
        env=settings.app_env,
    )

    async with AsyncSessionLocal() as db:
        for i, crit_data in enumerate(SYNTHETIC_CRITERIA):
            # Check if already exists (by source_section)
            existing = await db.execute(
                select(ClinicalCriteria).where(
                    ClinicalCriteria.source_section == crit_data.get("source_section")
                )
            )
            if existing.scalar_one_or_none():
                logger.debug("Criterion already exists, skipping", section=crit_data.get("source_section"))
                continue

            # Generate embedding
            embedding = None
            try:
                embedding = await get_embedding(crit_data["criterion_text"])
                logger.debug("Embedding generated", index=i)
            except Exception as exc:
                logger.warning("Embedding generation failed, inserting without embedding", error=str(exc))

            criterion = ClinicalCriteria(
                source_layer=crit_data["source_layer"],
                source_document=crit_data.get("source_document"),
                source_section=crit_data.get("source_section"),
                source_version=crit_data.get("source_version"),
                procedure_codes=crit_data.get("procedure_codes"),
                diagnosis_codes=crit_data.get("diagnosis_codes"),
                criterion_text=crit_data["criterion_text"],
                criterion_type=crit_data["criterion_type"],
                embedding=embedding,
                active=True,
            )
            db.add(criterion)

        await db.commit()

    logger.info("Synthetic criteria seeding complete")


async def ingest_document(
    document_text: str,
    source_layer: str,
    source_document: str,
    source_version: str,
    procedure_codes: list[str] | None = None,
    chunk_size: int = 800,
    chunk_overlap: int = 100,
) -> int:
    """
    Ingest a clinical guideline document by chunking and embedding.
    Returns number of criteria inserted.
    """
    from backend.app.core.database import AsyncSessionLocal
    from backend.app.db.models import ClinicalCriteria
    from backend.app.criteria.retrieval import get_embedding

    chunks = _chunk_text(document_text, chunk_size, chunk_overlap)
    logger.info("Ingesting document", source_document=source_document, chunks=len(chunks))

    inserted = 0
    async with AsyncSessionLocal() as db:
        for i, chunk in enumerate(chunks):
            try:
                embedding = await get_embedding(chunk)
            except Exception as exc:
                logger.warning("Embedding failed for chunk", chunk_index=i, error=str(exc))
                embedding = None

            criterion = ClinicalCriteria(
                source_layer=source_layer,
                source_document=source_document,
                source_section=f"Chunk {i + 1}/{len(chunks)}",
                source_version=source_version,
                procedure_codes=procedure_codes,
                criterion_text=chunk,
                criterion_type="indication",
                embedding=embedding,
                active=True,
            )
            db.add(criterion)
            inserted += 1

        await db.commit()

    logger.info("Document ingestion complete", inserted=inserted)
    return inserted


def _chunk_text(text: str, chunk_size: int, overlap: int) -> list[str]:
    """Simple sliding window chunker on paragraph boundaries."""
    paragraphs = [p.strip() for p in text.split("\n\n") if p.strip()]
    chunks = []
    current = ""

    for para in paragraphs:
        if len(current) + len(para) <= chunk_size:
            current += "\n\n" + para if current else para
        else:
            if current:
                chunks.append(current)
            # Overlap: carry last N chars
            overlap_text = current[-overlap:] if len(current) > overlap else current
            current = overlap_text + "\n\n" + para if overlap_text else para

    if current:
        chunks.append(current)

    return [c for c in chunks if len(c) > 50]


async def mark_synthetic_inactive() -> int:
    """
    Production prep helper: mark all synthetic seed criteria inactive so they
    cannot influence RAG retrieval. Returns count of rows affected.
    """
    from sqlalchemy import update
    from backend.app.core.database import AsyncSessionLocal
    from backend.app.db.models import ClinicalCriteria

    synthetic_sources = {c.get("source_section") for c in SYNTHETIC_CRITERIA if c.get("source_section")}
    async with AsyncSessionLocal() as db:
        result = await db.execute(
            update(ClinicalCriteria)
            .where(ClinicalCriteria.source_section.in_(list(synthetic_sources)))
            .values(active=False)
        )
        await db.commit()
        return result.rowcount or 0


if __name__ == "__main__":
    import sys
    if "--mark-synthetic-inactive" in sys.argv:
        count = asyncio.run(mark_synthetic_inactive())
        print(f"Marked {count} synthetic criteria inactive.")
    else:
        asyncio.run(seed_synthetic_criteria())
