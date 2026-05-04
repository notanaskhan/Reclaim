"""
All 5 LangGraph agent node implementations.
Each agent uses Azure OpenAI GPT-4o via LangChain with structured output.

Design pattern across agents:
  - Deterministic checks first (pure Python, no LLM)
  - LLM only for genuinely ambiguous reasoning
  - All outputs constrained to the Shafafiya denial code taxonomy
  - Graceful fallback on LLM failure — never produce a dead request

Phase 1: routing always goes to reviewer_required.
"""

import re

from pydantic import BaseModel, Field

from backend.app.agents.observability import agent_node
from backend.app.agents.schemas import (
    ActivityCoverageResult,
    ActivityDecision,
    AgentError,
    ClinicalFacts,
    ClinicalReasoningOutput,
    CodeFinding,
    CodeIntelligenceOutput,
    ContraindicationFlag,
    CoverageApplicationOutput,
    DecisionFormationOutput,
    DocumentationOutput,
    MissingElement,
    ReviewerBriefing,
)
from backend.app.agents.state import PriorAuthState
from backend.app.core.config import get_settings
from backend.app.core.denial_codes import all_codes_for_prompt, filter_to_valid_codes
from backend.app.core.logging import get_logger

logger = get_logger(__name__)
settings = get_settings()


# ── Deterministic code validation patterns ───────────────────────────────────

ICD10_PATTERN = re.compile(r"^[A-TV-Z][0-9][0-9AB](\.[0-9A-Z]{1,4})?$")
CPT_PATTERN = re.compile(r"^\d{5}$")
HCPCS_PATTERN = re.compile(r"^[A-Z]\d{4}$")
EMIRATES_ID_PATTERN = re.compile(r"^784-(\d{4})-\d{7}-\d$")

# Hard demographic rules — only the ones with no clinical exception
OBSTETRIC_CPT_RANGE = range(59000, 59900)        # 59000–59899: obstetric procedures
NEWBORN_CPT_RANGE = range(99460, 99470)          # 99460–99469: newborn care


def _get_llm():
    """Get the configured GPT-4o chat client (OpenAI or Azure OpenAI)."""
    from backend.app.core.llm import get_chat_llm
    return get_chat_llm(temperature=0, max_retries=3)


def _is_simple_request(request) -> bool:
    """
    A 'simple' request can skip the LLM entirely in Agent 1.
    Criteria:
      - exactly 1 activity
      - exactly 1 diagnosis
      - encounter_type is 1 (Outpatient)
    Anything more complex (multiple codes, inpatient, day-case, etc.) needs
    the LLM for code-pair logic / unbundling / SURC detection.
    """
    return (
        len(request.activities) == 1
        and len(request.diagnoses) == 1
        and request.encounter_type == 1
    )


# ── Agent 1: Code Intelligence ────────────────────────────────────────────────

async def _deterministic_code_checks(request, db) -> tuple[list[CodeFinding], list[str]]:
    """
    Pure-Python validation. No LLM.
    Returns (findings, deterministic_denial_codes).
    """
    findings: list[CodeFinding] = []
    denial_codes: list[str] = []

    # 1. ICD-10-CM format validation
    for dx in request.diagnoses:
        if not ICD10_PATTERN.match(dx.code):
            findings.append(CodeFinding(
                code=dx.code,
                issue=f"ICD-10-CM code '{dx.code}' fails format validation [A-TV-Z][0-9][0-9AB](\\.[0-9A-Z]{{1,4}})?",
                severity="error",
                denial_code="CODE-010",
            ))
            denial_codes.append("CODE-010")

    # 2. Procedure code existence: CPT 5-digit (00100–99499) or HCPCS Letter+4digit
    for activity in request.activities:
        # type 1 = drug — different code system, skip CPT check
        if activity.type == 1:
            continue
        is_cpt = CPT_PATTERN.match(activity.code)
        is_hcpcs = HCPCS_PATTERN.match(activity.code)
        if not (is_cpt or is_hcpcs):
            findings.append(CodeFinding(
                code=activity.code,
                issue=f"Activity code '{activity.code}' is not a valid CPT (5 digits) or HCPCS (letter+4 digits)",
                severity="error",
                denial_code="CODE-014",
            ))
            denial_codes.append("CODE-014")
            continue
        if is_cpt:
            cpt_int = int(activity.code)
            if not (100 <= cpt_int <= 99499):
                findings.append(CodeFinding(
                    code=activity.code,
                    issue=f"CPT code '{activity.code}' outside valid range 00100–99499",
                    severity="error",
                    denial_code="CODE-014",
                ))
                denial_codes.append("CODE-014")

    # 3. Hard demographic rules — requires DB lookup for gender/birth_date
    member_gender = None
    member_birth_date = None
    if db is not None and request.member_id:
        try:
            from sqlalchemy import select
            from backend.app.db.models import Person
            person_result = await db.execute(
                select(Person).where(Person.member_id == request.member_id)
            )
            person = person_result.scalar_one_or_none()
            if person:
                member_gender = (person.gender or "").upper()
                member_birth_date = person.birth_date
        except Exception as exc:
            logger.warning("Demographic lookup failed in deterministic checks", error=str(exc))

    if member_gender or member_birth_date:
        for activity in request.activities:
            if not CPT_PATTERN.match(activity.code):
                continue
            cpt_int = int(activity.code)
            # Obstetric procedures require female member
            if cpt_int in OBSTETRIC_CPT_RANGE and member_gender == "M":
                findings.append(CodeFinding(
                    code=activity.code,
                    issue=f"Obstetric procedure {activity.code} (CPT 59000–59899) on male member",
                    severity="error",
                    denial_code="CODE-012",
                ))
                denial_codes.append("CODE-012")
            # Newborn care requires age < 1 year
            if cpt_int in NEWBORN_CPT_RANGE and member_birth_date:
                from datetime import datetime
                age_days = (datetime.now() - member_birth_date).days
                if age_days >= 365:
                    findings.append(CodeFinding(
                        code=activity.code,
                        issue=f"Newborn care code {activity.code} (CPT 99460–99469) on member age {age_days // 365} years",
                        severity="error",
                        denial_code="CODE-012",
                    ))
                    denial_codes.append("CODE-012")

    # 4. Duplicate activity codes within the same request
    seen_codes: dict[str, int] = {}
    for activity in request.activities:
        seen_codes[activity.code] = seen_codes.get(activity.code, 0) + 1
    for code, count in seen_codes.items():
        if count > 1:
            findings.append(CodeFinding(
                code=code,
                issue=f"Activity code {code} appears {count} times in this request — possible duplicate line item",
                severity="warning",
                denial_code="DUPL-001",
            ))
            # Warning, not auto-deny — reviewer judgement

    return findings, denial_codes


@agent_node("code_intelligence")
async def code_validation_node(state: PriorAuthState) -> PriorAuthState:
    """
    Two-stage validation:

    STAGE 1 — Deterministic (always runs, no LLM):
      - ICD-10-CM format
      - CPT/HCPCS format + range
      - Demographic hard rules (obstetric on male, newborn on adult)
      - Duplicate activity codes

    STAGE 2 — LLM (only when needed):
      - Skipped entirely if `_is_simple_request()` and no Stage 1 errors
      - Otherwise focuses on: code-pair conflicts, unbundling, SURC
        contraindications, and `primary_clinical_context` summary.
      - Stage 1 findings are passed in as context so the LLM does not
        re-check what is already validated.
    """
    db = state.get("_db")
    request = state["request"]

    # ── STAGE 1: Deterministic ───────────────────────────────────────────────
    deterministic_findings, deterministic_denial_codes = await _deterministic_code_checks(request, db)
    has_deterministic_errors = any(f.severity == "error" for f in deterministic_findings)

    diagnoses_str = ", ".join(f"{d.type}:{d.code} ({d.code_description or ''})" for d in request.diagnoses)
    activities_str = ", ".join(
        f"type{a.type}:{a.code} ({a.code_description or ''}, qty={a.quantity}, AED={a.net_amount_aed})"
        for a in request.activities
    )

    # ── STAGE 2 SKIP: simple request with no deterministic errors ───────────
    if _is_simple_request(request) and not has_deterministic_errors:
        # Generate template clinical context — no LLM cost
        dx = request.diagnoses[0]
        act = request.activities[0]
        primary_context = (
            f"Outpatient encounter for {dx.code_description or dx.code} "
            f"({dx.code}). Single requested service: "
            f"{act.code_description or act.code} ({act.code}, qty {act.quantity})."
        )
        output = CodeIntelligenceOutput(
            codes_valid=True,
            validation_findings=deterministic_findings,
            demographic_flags=[],
            contraindication_flags=[],
            unbundling_risk=False,
            primary_clinical_context=primary_context,
            applicable_denial_codes=filter_to_valid_codes(deterministic_denial_codes),
        )
        logger.info("Agent 1 LLM skipped — simple request", procedure=act.code, diagnosis=dx.code)
        return {"code_output": output}

    # ── STAGE 2: LLM call ────────────────────────────────────────────────────
    llm = _get_llm()
    structured_llm = llm.with_structured_output(CodeIntelligenceOutput)

    deterministic_summary = (
        "\n".join(
            f"  - {f.code}: {f.issue} [{f.severity}] {f.denial_code or ''}"
            for f in deterministic_findings
        )
        or "  (no deterministic findings)"
    )

    prompt = f"""You are a UAE health insurance prior-authorisation specialist performing the CLINICAL REASONING portion of code validation. Pure-Python deterministic checks have ALREADY been completed — do not re-do them.

REQUEST
-------
ENCOUNTER: Type {request.encounter_type or 'unknown'}
DIAGNOSES: {diagnoses_str}
ACTIVITIES: {activities_str}
MEMBER: {request.member_id}

ALREADY-COMPLETED DETERMINISTIC CHECKS (do not repeat)
------------------------------------------------------
- ICD-10-CM format validation: DONE
- CPT/HCPCS format + range validation: DONE
- Demographic hard rules (obstetric on male, newborn on adult): DONE
- Duplicate activity codes within request: DONE

Stage-1 findings already produced:
{deterministic_summary}

YOUR REMAINING TASKS — focus ONLY on these
------------------------------------------
A. Code-pair conflicts requiring clinical judgement (e.g. mutually exclusive
   procedures that the simple format checks cannot detect, NCCI bundling pairs).
B. Unbundling assessment — flag if multiple line items appear to be components
   of a single bundled procedure (set `unbundling_risk` accordingly).
C. SURC contraindications — drug-drug, drug-diagnosis, procedure-procedure,
   age/gender beyond the deterministic rules already done.
D. Produce `primary_clinical_context` — 2–3 sentence natural-language summary
   of the clinical picture (used as RAG query for downstream agents — write
   it as a clinical sentence, not a code list).

OUTPUT RULES
------------
- INCLUDE all Stage-1 findings in `validation_findings` (do not drop them)
- ADD any Stage-2 findings on top
- ALL denial codes must come from this taxonomy:

{all_codes_for_prompt()}

Most relevant to Agent 1: CODE-010, CODE-012, CODE-013, CODE-014, CODE-015,
PRCE-010 (unbundling), SURC-001..SURC-008, DUPL-001."""

    try:
        output: CodeIntelligenceOutput = await structured_llm.ainvoke(prompt)
        # Always merge in deterministic findings (LLM may have dropped them)
        existing_codes = {f.code for f in output.validation_findings}
        for det_finding in deterministic_findings:
            if det_finding.code not in existing_codes:
                output.validation_findings.append(det_finding)
        # Filter denial codes to taxonomy
        output.applicable_denial_codes = filter_to_valid_codes(
            list(output.applicable_denial_codes) + deterministic_denial_codes
        )
        for finding in output.validation_findings:
            if finding.denial_code and not filter_to_valid_codes([finding.denial_code]):
                finding.denial_code = None
        # If we found deterministic errors, codes_valid must be False
        if has_deterministic_errors:
            output.codes_valid = False
    except Exception as exc:
        logger.warning("Code intelligence LLM failed, using deterministic-only fallback", error=str(exc))
        output = CodeIntelligenceOutput(
            codes_valid=not has_deterministic_errors,
            validation_findings=deterministic_findings,
            demographic_flags=[],
            contraindication_flags=[],
            unbundling_risk=False,
            primary_clinical_context=f"Diagnoses: {diagnoses_str}. Procedures: {activities_str}",
            applicable_denial_codes=filter_to_valid_codes(deterministic_denial_codes),
        )

    return {"code_output": output}


# ── Agent 2: Documentation Completeness (two-call pattern) ──────────────────

class _CompletenessOnly(BaseModel):
    """Internal schema for Agent 2 Call 2 — completeness without extraction."""
    documentation_sufficient: bool
    quality_signal: str  # "complete" | "partial" | "insufficient"
    present_elements: list[str] = Field(default_factory=list)
    missing_elements: list[MissingElement] = Field(default_factory=list)
    applicable_denial_codes: list[str] = Field(default_factory=list)


def _build_doc_text(request, clinical_submission) -> tuple[str, str]:
    raw_notes = (clinical_submission or {}).get("raw_notes_text") or ""
    extracted_texts = " ".join((clinical_submission or {}).get("extracted_texts") or [])
    all_text = f"{raw_notes}\n{extracted_texts}".strip()
    obs_text = ""
    for act in request.activities:
        for obs in act.observations:
            if obs.value:
                obs_text += f"\n- {obs.type or 'obs'}: {obs.code} = {obs.value}"
    return all_text, obs_text


@agent_node("documentation_completeness")
async def documentation_node(state: PriorAuthState) -> PriorAuthState:
    """
    Two sequential LLM calls within one agent:

      Call 1 — EXTRACTION ONLY: produce ClinicalFacts from raw text.
               No assessment, no completeness judgement, no denial codes.

      Call 2 — COMPLETENESS ASSESSMENT: receives the ClinicalFacts from Call 1
               (NOT the raw text again) plus procedure/diagnosis codes.
               Assesses whether the structured facts cover what is required
               for the specific codes requested.

    Why two calls: the model performs both tasks better in isolation than when
    asked to extract and judge simultaneously. Call 1 has a single objective.
    Call 2 reasons over already-structured data — much less prompt noise.

    Fallback chain:
      - If Call 1 fails → fall back to single-call combined approach
      - If Call 2 fails → quality_signal=partial, empty missing_elements
    """
    request = state["request"]
    clinical_submission = state.get("clinical_submission") or {}
    all_text, obs_text = _build_doc_text(request, clinical_submission)

    if not all_text and not obs_text:
        # No documentation at all — short-circuit, no LLM calls
        return {"doc_output": DocumentationOutput(
            documentation_sufficient=False,
            quality_signal="insufficient",
            present_elements=[],
            missing_elements=[
                MissingElement(
                    element="clinical_documentation",
                    importance="required",
                    denial_code="AUTH-012",
                ),
            ],
            structured_clinical_facts=ClinicalFacts(),
            applicable_denial_codes=["AUTH-012"],
        )}

    llm = _get_llm()

    # ── CALL 1 — Extraction only ────────────────────────────────────────────
    extraction_prompt = f"""You are a UAE clinical documentation extractor. Your ONLY job is to extract structured clinical facts from the text below. Do NOT assess whether documentation is complete. Do NOT identify missing elements. Do NOT produce denial codes. Extract only what is present.

The text may be in Arabic, English, or mixed. For each fact you extract, prefer the original language phrase verbatim where useful.

STRUCTURED OBSERVATIONS (already structured by clinician):{obs_text or " None provided"}

FREE-TEXT DOCUMENTATION:
{all_text or "(none)"}

Extract:
- chief_complaint
- symptom_duration_days (integer if stated, else null)
- treatments_attempted (list of strings — drugs, procedures, therapies tried)
- relevant_comorbidities (list of strings — conditions affecting decision)
- investigation_results (list of strings — labs, imaging, tests with results)
- functional_status (string — performance status, ability to perform ADLs, etc.)
- contraindications_noted (list of strings — explicit contraindications mentioned)

Return only the structured facts. No commentary."""

    extracted_facts: ClinicalFacts | None = None
    extraction_failed = False
    try:
        facts_llm = llm.with_structured_output(ClinicalFacts)
        extracted_facts = await facts_llm.ainvoke(extraction_prompt)
    except Exception as exc:
        logger.warning("Doc agent Call 1 (extraction) failed", error=str(exc))
        extraction_failed = True

    # ── CALL 1 FALLBACK: combined single-call ───────────────────────────────
    if extraction_failed:
        return await _documentation_combined_fallback(state, llm, request, all_text, obs_text)

    # ── CALL 2 — Completeness assessment over extracted facts ──────────────
    facts_summary = (
        f"chief_complaint: {extracted_facts.chief_complaint or '(absent)'}\n"
        f"symptom_duration_days: {extracted_facts.symptom_duration_days or '(absent)'}\n"
        f"treatments_attempted: {', '.join(extracted_facts.treatments_attempted) or '(absent)'}\n"
        f"comorbidities: {', '.join(extracted_facts.relevant_comorbidities) or '(absent)'}\n"
        f"investigations: {', '.join(extracted_facts.investigation_results) or '(absent)'}\n"
        f"functional_status: {extracted_facts.functional_status or '(absent)'}\n"
        f"contraindications: {', '.join(extracted_facts.contraindications_noted) or '(absent)'}"
    )

    completeness_prompt = f"""You are a UAE prior-authorisation reviewer assessing documentation completeness. Clinical facts have ALREADY been extracted by an upstream extractor — you reason over the structured facts ONLY, not raw text.

PROCEDURE / DIAGNOSIS CONTEXT
-----------------------------
Diagnoses: {", ".join(f"{d.code} ({d.code_description or ''})" for d in request.diagnoses)}
Procedures: {", ".join(f"{a.code} ({a.code_description or ''})" for a in request.activities)}
Encounter type: {request.encounter_type or 'unknown'}

EXTRACTED CLINICAL FACTS
------------------------
{facts_summary}

YOUR TASK
---------
Decide whether the extracted facts contain enough information to evaluate the
medical necessity of THESE specific procedures/diagnoses. Different procedures
require different documentation — high-cost / elective procedures require more
than routine outpatient visits.

OUTPUT FIELDS
-------------
- documentation_sufficient: bool
- quality_signal: one of:
    * complete     — all required elements present with adequate detail
    * partial      — core elements present, some gaps reviewer can work around
    * insufficient — key clinical information missing, request cannot be evaluated
- present_elements: list of element names that ARE adequately documented
- missing_elements: list of MissingElement objects, each with element, importance,
  and denial_code from the taxonomy below
- applicable_denial_codes: only codes from the taxonomy

DENIAL CODE TAXONOMY (use exact codes only)
-------------------------------------------
{all_codes_for_prompt()}

Most relevant for documentation: AUTH-012, MNEC-003, MNEC-006, CLAI-010.

Return strict structured assessment."""

    completeness_failed = False
    try:
        comp_llm = llm.with_structured_output(_CompletenessOnly)
        completeness: _CompletenessOnly = await comp_llm.ainvoke(completeness_prompt)
        # Filter denial codes
        completeness.applicable_denial_codes = filter_to_valid_codes(completeness.applicable_denial_codes)
        for elem in completeness.missing_elements:
            if elem.denial_code and not filter_to_valid_codes([elem.denial_code]):
                elem.denial_code = None
    except Exception as exc:
        logger.warning("Doc agent Call 2 (completeness) failed", error=str(exc))
        completeness_failed = True

    if completeness_failed:
        # Call 2 fallback — partial signal, no missing elements
        output = DocumentationOutput(
            documentation_sufficient=True,
            quality_signal="partial",
            present_elements=[],
            missing_elements=[],
            structured_clinical_facts=extracted_facts,
            applicable_denial_codes=[],
        )
        return {"doc_output": output}

    # Merge Call 1 + Call 2 outputs
    quality_signal = completeness.quality_signal
    if quality_signal not in ("complete", "partial", "insufficient"):
        quality_signal = "partial"

    output = DocumentationOutput(
        documentation_sufficient=completeness.documentation_sufficient,
        quality_signal=quality_signal,
        present_elements=completeness.present_elements,
        missing_elements=completeness.missing_elements,
        structured_clinical_facts=extracted_facts,
        applicable_denial_codes=completeness.applicable_denial_codes,
    )

    return {"doc_output": output}


async def _documentation_combined_fallback(state, llm, request, all_text, obs_text) -> PriorAuthState:
    """Fallback when Call 1 (extraction) fails — single combined call."""
    structured_llm = llm.with_structured_output(DocumentationOutput)
    prompt = f"""You are a UAE clinical documentation specialist. Extract structured facts AND assess completeness in a single pass.

Diagnoses: {", ".join(f"{d.type}:{d.code}" for d in request.diagnoses)}
Procedures: {", ".join(a.code for a in request.activities)}
Observations:{obs_text or " None"}

Documentation:
{all_text}

Extract chief_complaint, symptom_duration_days, treatments_attempted, comorbidities,
investigation_results, functional_status, contraindications. Then judge:
documentation_sufficient (bool), quality_signal (complete | partial | insufficient),
present_elements, missing_elements (each with denial_code from taxonomy below).

DENIAL CODES (use exact codes only):
{all_codes_for_prompt()}

Return strict structured output."""

    try:
        output: DocumentationOutput = await structured_llm.ainvoke(prompt)
        output.applicable_denial_codes = filter_to_valid_codes(output.applicable_denial_codes)
        for elem in output.missing_elements:
            if elem.denial_code and not filter_to_valid_codes([elem.denial_code]):
                elem.denial_code = None
    except Exception as exc:
        logger.warning("Documentation combined fallback also failed", error=str(exc))
        output = DocumentationOutput(
            documentation_sufficient=bool(all_text),
            quality_signal="partial" if all_text else "insufficient",
            present_elements=["clinical_notes"] if all_text else [],
            missing_elements=[] if all_text else [
                MissingElement(element="clinical_documentation", importance="required", denial_code="AUTH-012"),
            ],
            structured_clinical_facts=ClinicalFacts(),
            applicable_denial_codes=[] if all_text else ["AUTH-012"],
        )

    return {"doc_output": output}


# ── Agent 3: Clinical Reasoning ───────────────────────────────────────────────

@agent_node("clinical_reasoning")
async def clinical_reasoning_node(state: PriorAuthState) -> PriorAuthState:
    """
    Criterion-by-criterion medical necessity assessment.
    Receives pre-retrieved clinical criteria from RAG node.
    Never does its own retrieval — orchestrator handles that.
    """
    request = state["request"]
    code_output = state.get("code_output")
    doc_output = state.get("doc_output")
    retrieved_criteria = state.get("retrieved_criteria") or []

    if not retrieved_criteria:
        logger.warning("No criteria retrieved — clinical reasoning will be limited")

    clinical_facts = doc_output.structured_clinical_facts if doc_output else None
    facts_str = ""
    if clinical_facts:
        facts_str = f"""
Chief complaint: {clinical_facts.chief_complaint or 'not documented'}
Symptom duration: {clinical_facts.symptom_duration_days or 'unknown'} days
Treatments attempted: {", ".join(clinical_facts.treatments_attempted) or 'none documented'}
Comorbidities: {", ".join(clinical_facts.relevant_comorbidities) or 'none documented'}
Investigations: {", ".join(clinical_facts.investigation_results) or 'none documented'}
Functional status: {clinical_facts.functional_status or 'not documented'}"""

    # Build a per-criterion enumeration with full text — no truncation, the model
    # must cite the EXACT criterion text in its evidence_description.
    criteria_block = ""
    for i, c in enumerate(retrieved_criteria[:10], 1):
        cid = c.get("id", "")
        ctype = c.get("criterion_type", "indication").upper()
        source = c.get("source_document") or c.get("source_layer", "unknown")
        section = c.get("source_section", "")
        criteria_block += (
            f"\n--- CRITERION {i} ---\n"
            f"criterion_id: {cid}\n"
            f"type: {ctype}\n"
            f"source: {source}{f' / {section}' if section else ''}\n"
            f"criterion_text:\n{c.get('criterion_text', '')}\n"
        )

    llm = _get_llm()
    structured_llm = llm.with_structured_output(ClinicalReasoningOutput)

    prompt = f"""You are a UAE health insurance medical reviewer performing CRITERION-BY-CRITERION clinical reasoning.

PRIOR AUTH REQUEST
------------------
Diagnoses: {", ".join(f"{d.code} ({d.code_description or ''})" for d in request.diagnoses)}
Procedures: {", ".join(f"{a.code} ({a.code_description or ''})" for a in request.activities)}
Encounter: Type {request.encounter_type}

CODE VALIDATION CONTEXT
-----------------------
{code_output.primary_clinical_context if code_output else 'Not available'}

CLINICAL FACTS EXTRACTED FROM DOCUMENTATION
-------------------------------------------{facts_str or " None — documentation is sparse"}

APPLICABLE CLINICAL CRITERIA (UAE DoH/DHA guidelines)
-----------------------------------------------------
{criteria_block or "No specific criteria retrieved. Use general DoH/DHA medical necessity principles and explicitly note this in clinical_summary."}

==============================================================
HARD RULES — VIOLATING ANY OF THESE INVALIDATES YOUR OUTPUT
==============================================================

1. ASSESS EACH CRITERION INDIVIDUALLY.
   You MUST produce one entry in `criteria_assessment` for every criterion above.
   Do NOT combine multiple criteria into a single holistic judgement.
   Do NOT skip a criterion because it seems redundant.

2. CITE CRITERION TEXT VERBATIM IN `evidence_description`.
   Quote the exact criterion text or sub-clause you are evaluating against.
   Then state, in your own words, whether the request meets it and why.
   Bad:  "Patient meets the orthopaedic criteria."
   Good: "Criterion requires 'minimum 6 months conservative treatment'.
          Documentation shows 8 months of physiotherapy (08/2024–04/2025).
          → MET (explicit)."

3. SET `evidence_strength` PRECISELY.
   - explicit: Documentation contains the specific data point or finding required.
   - inferred: Documentation strongly implies it but does not state it directly.
   - absent:   Documentation does not address this criterion at all.

4. NO HOLISTIC OR GLOBAL JUDGEMENTS.
   Do NOT write "the case meets clinical guidelines overall".
   The `medical_necessity_finding` is computed from the per-criterion verdicts:
     - supported            → all REQUIRED criteria explicit/inferred and met
     - partial              → some required criteria met, others absent
     - unsupported          → required criteria explicitly NOT met
     - insufficient_evidence → required criteria absent from documentation

5. CONFIDENCE SIGNAL IS QUALITATIVE.
   No numbers, no percentages, no probabilities.
   - high:   evidence is explicit across required criteria
   - medium: evidence is mixed (mostly inferred, some explicit)
   - low:    evidence is largely absent or contradictory

6. DENIAL CODES — ONLY FROM THE TAXONOMY.
   Only use these codes (use exact strings):
{all_codes_for_prompt()}
   Most relevant for clinical reasoning: MNEC-003, MNEC-004, MNEC-005, MNEC-006, AUTH-012,
   SURC-001..SURC-008. If you cannot justify a denial with one of these, do NOT add a code.

7. LANGUAGE.
   Documentation may be Arabic, English, or mixed. Cite the original language phrase
   verbatim where possible, then translate inline.

Return the strict structured assessment now."""

    try:
        output: ClinicalReasoningOutput = await structured_llm.ainvoke(prompt)
        output.applicable_denial_codes = filter_to_valid_codes(output.applicable_denial_codes)
        # Fill in criterion_id when the model returns matching criterion_text
        for ca in output.criteria_assessment:
            if not ca.criterion_id:
                for c in retrieved_criteria:
                    if c.get("criterion_text", "")[:80] in ca.criterion_text or ca.criterion_text[:80] in c.get("criterion_text", ""):
                        ca.criterion_id = c["id"]
                        break
            if ca.applicable_denial_code and not filter_to_valid_codes([ca.applicable_denial_code]):
                ca.applicable_denial_code = None
    except Exception as exc:
        logger.warning("Clinical reasoning LLM failed, using fallback", error=str(exc))
        output = ClinicalReasoningOutput(
            medical_necessity_finding="insufficient_evidence",
            criteria_assessment=[],
            clinical_summary="Clinical reasoning could not be completed — route to human review",
            key_evidence_found=[],
            key_evidence_missing=["Complete clinical reasoning unavailable"],
            confidence_signal="low",
            applicable_denial_codes=["AUTH-012"],
        )

    return {"clinical_output": output}


# ── Agent 4: Coverage Application ─────────────────────────────────────────────

def _ambiguous_policy_output(request, denial_code: str, note: str) -> CoverageApplicationOutput:
    """
    Build a not_covered CoverageApplicationOutput for the ambiguous-policy case.
    Every activity is marked covered=False with the denial_code, ensuring the
    pipeline routes the case to a human reviewer rather than silently applying
    the wrong policy.
    """
    from decimal import Decimal
    findings = [
        ActivityCoverageResult(
            activity_id=a.id,
            code=a.code,
            covered=False,
            approved_amount_aed=None,
            denial_codes=[denial_code],
            tariff_note=f"[POLICY-RESOLUTION-REQUIRED] {note}",
        )
        for a in request.activities
    ]
    return CoverageApplicationOutput(
        coverage_findings=findings,
        total_approvable_amount=Decimal("0"),
        overall_coverage_result="not_covered",
        applicable_denial_codes=[denial_code],
    )


@agent_node("coverage_application")
async def coverage_application_node(state: PriorAuthState) -> PriorAuthState:
    """
    Applies policy rules to clinical finding. Line-level coverage decision
    per activity. Mostly deterministic — minimal LLM, mostly DB rule
    application.

    POLICY SELECTION INVARIANT
    --------------------------
    UAE members can have multiple coverage layers (basic + supplementary,
    or coverage from different employers). Choosing arbitrarily could
    apply the wrong policy silently. We:

      1. Filter active policies by request.payer_id (from the PriorRequest
         PayerID field).
      2. If exactly one match → use it.
      3. If zero matches → flag ELIG-001 + not_covered. Reviewer routes.
      4. If multiple matches still → flag ELIG-001 + not_covered with a
         note about manual policy resolution. NEVER pick arbitrarily.
    """
    db = state.get("_db")
    request = state["request"]
    clinical_output = state.get("clinical_output")

    if not db:
        # Test path / no DB — return stub (development only)
        output = _stub_coverage(request, clinical_output)
        return {"coverage_output": output}

    from decimal import Decimal
    from sqlalchemy import select
    from backend.app.db.models import BenefitSchedule, Policy, Person

    # ── Resolve member ───────────────────────────────────────────────────────
    person_result = await db.execute(select(Person).where(Person.member_id == request.member_id))
    person = person_result.scalar_one_or_none()
    if not person:
        return {"coverage_output": _ambiguous_policy_output(
            request, "ELIG-001", f"Member {request.member_id} not found in tenant database"
        )}

    # ── Resolve policy: filter active policies by PayerID ───────────────────
    policy_query = select(Policy).where(
        Policy.person_id == person.id,
        Policy.status == "active",
    )
    if request.payer_id:
        policy_query = policy_query.where(Policy.insurer_id == request.payer_id)
    policy_result = await db.execute(policy_query)
    policies = policy_result.scalars().all()

    if len(policies) == 0:
        msg = (
            f"No active policy found for member {request.member_id} "
            f"matching PayerID '{request.payer_id or '(none provided)'}'. "
            f"Eligibility could not be confirmed."
        )
        logger.warning("Coverage policy resolution: zero matches", member_id=request.member_id, payer_id=request.payer_id)
        return {"coverage_output": _ambiguous_policy_output(request, "ELIG-001", msg)}

    if len(policies) > 1:
        policy_ids = [str(p.id) for p in policies]
        msg = (
            f"Multiple active policies match PayerID '{request.payer_id}' for member "
            f"{request.member_id} (n={len(policies)}, ids={policy_ids}). "
            f"Manual policy resolution required — NOT picking arbitrarily."
        )
        logger.warning(
            "Coverage policy resolution: multiple matches — routing to reviewer",
            member_id=request.member_id,
            payer_id=request.payer_id,
            policy_count=len(policies),
        )
        return {"coverage_output": _ambiguous_policy_output(request, "ELIG-001", msg)}

    # Exactly one match — proceed with normal coverage evaluation
    policy = policies[0]

    coverage_findings = []
    total_approvable = Decimal("0")
    tariff_discrepancies = []
    denial_codes: list[str] = []

    for activity in request.activities:
        sched_result = await db.execute(
            select(BenefitSchedule).where(
                BenefitSchedule.tenant_id == policy.tenant_id,
                BenefitSchedule.insurer_id == policy.insurer_id,
                BenefitSchedule.product_type == policy.product_type,
                BenefitSchedule.activity_code == activity.code,
            )
        )
        schedule = sched_result.scalar_one_or_none()

        if schedule and schedule.covered:
            approved = Decimal(str(activity.net_amount_aed))

            # Tariff validation
            if schedule.mandatory_tariff_rate:
                expected = Decimal(str(schedule.mandatory_tariff_rate)) * Decimal(str(activity.quantity))
                discrepancy_pct = abs(float(approved - expected) / float(expected) * 100) if expected else 0
                if discrepancy_pct > 10:
                    from backend.app.agents.schemas import TariffDiscrepancy
                    tariff_discrepancies.append(TariffDiscrepancy(
                        activity_code=activity.code,
                        submitted_amount_aed=approved,
                        expected_tariff_aed=expected,
                        discrepancy_pct=discrepancy_pct,
                    ))
                    approved = expected
                    denial_codes.append("PRCE-001")

            total_approvable += approved
            coverage_findings.append(ActivityCoverageResult(
                activity_id=activity.id,
                code=activity.code,
                covered=True,
                approved_amount_aed=approved,
            ))
        else:
            denial_codes.append("NCOV-001")
            coverage_findings.append(ActivityCoverageResult(
                activity_id=activity.id,
                code=activity.code,
                covered=False,
                denial_codes=["NCOV-001"],
            ))

    all_covered = all(f.covered for f in coverage_findings)
    any_covered = any(f.covered for f in coverage_findings)
    overall = "full" if all_covered else ("partial" if any_covered else "not_covered")

    output = CoverageApplicationOutput(
        coverage_findings=coverage_findings,
        total_approvable_amount=total_approvable,
        tariff_discrepancies=tariff_discrepancies,
        overall_coverage_result=overall,
        applicable_denial_codes=filter_to_valid_codes(list(dict.fromkeys(denial_codes))),
    )

    return {"coverage_output": output}


def _stub_coverage(request, clinical_output) -> CoverageApplicationOutput:
    from decimal import Decimal
    findings = [
        ActivityCoverageResult(
            activity_id=a.id,
            code=a.code,
            covered=True,
            approved_amount_aed=Decimal(str(a.net_amount_aed)),
        )
        for a in request.activities
    ]
    return CoverageApplicationOutput(
        coverage_findings=findings,
        total_approvable_amount=Decimal(str(sum(a.net_amount_aed for a in request.activities))),
        overall_coverage_result="full",
        applicable_denial_codes=[],
    )


# ── Agent 5: Decision Formation ───────────────────────────────────────────────

@agent_node("decision_formation")
async def decision_formation_node(state: PriorAuthState) -> PriorAuthState:
    """
    Synthesises all four upstream agent outputs into the final structured decision.

    DESIGN — DENIAL CODES:
      Agent 5 NEVER generates a free-text denial reason. Every denial reason is
      a code from the Shafafiya taxonomy (`backend.app.core.denial_codes`).
      We aggregate codes from the four upstream agents, filter to the taxonomy,
      and reject any code that is not on the allowlist.

    DESIGN — ROUTING:
      Phase 1: hardcoded to `reviewer_required`. Phase 2 will lift this once we
      have ≥3 months of reviewer agreement data on simple high-confidence cases.

    DESIGN — RECOMMENDATION:
      Deterministic synthesis from upstream signals (no LLM). See
      `_synthesise_recommendation` for the rule chain.
    """
    request = state["request"]
    code_output = state.get("code_output")
    doc_output = state.get("doc_output")
    clinical_output = state.get("clinical_output")
    coverage_output = state.get("coverage_output")

    recommendation = _synthesise_recommendation(code_output, doc_output, clinical_output, coverage_output)

    # ── Activity-level decisions ─────────────────────────────────────────────
    activity_decisions = []
    if coverage_output:
        for finding in coverage_output.coverage_findings:
            valid_codes = filter_to_valid_codes(finding.denial_codes)
            act_dec = ActivityDecision(
                activity_id=finding.activity_id,
                code=finding.code,
                decision="approved" if finding.covered else "denied",
                approved_amount_aed=finding.approved_amount_aed,
                denial_codes=valid_codes,
                rationale=(
                    "Covered under policy benefit schedule" if finding.covered
                    else f"Denied per code(s): {', '.join(valid_codes) if valid_codes else 'pending review'}"
                ),
            )
            activity_decisions.append(act_dec)

    # ── Aggregate primary denial codes — taxonomy-filtered ──────────────────
    all_codes: list[str] = []
    for src in (code_output, doc_output, clinical_output, coverage_output):
        if src and hasattr(src, "applicable_denial_codes"):
            all_codes.extend(src.applicable_denial_codes or [])
    # Filter against taxonomy + dedup + cap at 5 primary codes
    primary_denial_codes = []
    seen = set()
    for c in filter_to_valid_codes(all_codes):
        if c not in seen:
            seen.add(c)
            primary_denial_codes.append(c)
        if len(primary_denial_codes) >= 5:
            break

    # If recommendation is rejected/pending_info but we have NO valid taxonomy code,
    # fall back to AUTH-012 (additional information required) per Shafafiya.
    if recommendation in ("rejected", "pending_info") and not primary_denial_codes:
        primary_denial_codes = ["AUTH-012"]

    briefing = ReviewerBriefing(
        recommendation=recommendation,
        primary_rationale=_build_rationale(recommendation, clinical_output, coverage_output, primary_denial_codes),
        criteria_assessment=clinical_output.criteria_assessment if clinical_output else [],
        documentation_gaps=doc_output.missing_elements if doc_output else [],
        coverage_findings=coverage_output.coverage_findings if coverage_output else [],
        code_flags=code_output.validation_findings if code_output else [],
        primary_denial_codes=primary_denial_codes,
    )

    # Shafafiya response XML is NOT built here. The agent pipeline produces a
    # recommendation only; no real authorisation number exists yet (one is
    # minted by the decision service after a reviewer signs off). The XML is
    # constructed by upload_shafafiya_response from (PriorRequest,
    # AuthorisationRecord) once both rows exist. Keeping this field as an
    # empty string preserves the schema contract without inventing data.
    output = DecisionFormationOutput(
        recommendation=recommendation,
        activity_decisions=activity_decisions,
        primary_denial_codes=primary_denial_codes,
        reviewer_briefing=briefing,
        shafafiya_response_xml="",
        # PHASE 1: HARDCODED — every request goes to a human reviewer.
        # Do not change without product approval and ≥3 months of agreement data.
        routing_decision="reviewer_required",
        routing_reason="Phase 1 policy: every prior auth request requires medical reviewer sign-off",
    )

    return {"decision_output": output, "status": "complete"}


def _synthesise_recommendation(
    code_out: CodeIntelligenceOutput | None,
    doc_out: DocumentationOutput | None,
    clin_out: ClinicalReasoningOutput | None,
    cov_out: CoverageApplicationOutput | None,
) -> str:
    """Deterministic synthesis from upstream signals."""
    # Any code validation failures → pending_info or reject
    if code_out and not code_out.codes_valid:
        return "pending_info"

    # Insufficient documentation → pending_info
    if doc_out and doc_out.quality_signal == "insufficient":
        return "pending_info"

    # Medical necessity not supported → reject
    if clin_out and clin_out.medical_necessity_finding == "unsupported":
        return "rejected"

    # Insufficient evidence for clinical judgment → pending_info
    if clin_out and clin_out.medical_necessity_finding == "insufficient_evidence":
        return "pending_info"

    # Coverage result determines partial vs full
    if cov_out:
        if cov_out.overall_coverage_result == "not_covered":
            return "rejected"
        if cov_out.overall_coverage_result == "partial":
            return "partial_auth"

    # All signals positive → full auth
    return "full_auth"


def _build_rationale(
    recommendation: str,
    clin_out: ClinicalReasoningOutput | None,
    cov_out: CoverageApplicationOutput | None,
    primary_denial_codes: list[str] | None = None,
) -> str:
    primary_denial_codes = primary_denial_codes or []
    if recommendation == "full_auth":
        return "Medical necessity supported with adequate documentation. All requested activities covered under policy benefit schedule."
    if recommendation == "partial_auth":
        covered = [f.code for f in (cov_out.coverage_findings if cov_out else []) if f.covered]
        return (
            f"Partial coverage: {', '.join(covered) or 'none'} approved. "
            f"Denial codes for non-covered items: {', '.join(primary_denial_codes) or 'see line items'}."
        )
    if recommendation == "pending_info":
        if clin_out and clin_out.key_evidence_missing:
            return (
                f"AUTH-012 — Additional information required: "
                f"{'; '.join(clin_out.key_evidence_missing[:3])}"
            )
        return "AUTH-012 — Insufficient documentation. Additional clinical information required."
    if recommendation == "rejected":
        return f"Request not approved. Denial codes: {', '.join(primary_denial_codes) or 'see assessment'}."
    return "Decision pending reviewer determination."
