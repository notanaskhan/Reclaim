"""
LangGraph state machine for prior auth processing.
Topology:
  START → [parallel: code_validation, documentation]
        → join_node                       # explicit synchronisation barrier
        → criteria_retrieval_node         # RAG, no LLM
        → clinical_reasoning_node         # Agent 3
        → coverage_application_node       # Agent 4
        → decision_formation_node         # Agent 5
        → [conditional: reviewer_required → queue_node | auto_process → END]

Phase 1: conditional edge always routes to queue_node.

The join_node is a no-op pass-through that exists ONLY to act as the
synchronisation barrier between the parallel Agents 1 and 2 and the
sequential RAG retrieval step. Without it, LangGraph could trigger
criteria_retrieval_node as soon as the first parallel agent completes
instead of waiting for both.
"""

import asyncio
import uuid
from datetime import datetime, timedelta, timezone

from langgraph.graph import END, START, StateGraph

from backend.app.agents.nodes import (
    clinical_reasoning_node,
    code_validation_node,
    coverage_application_node,
    decision_formation_node,
    documentation_node,
)
from backend.app.agents.state import PriorAuthState
from backend.app.core.logging import get_logger
from backend.app.intake.models import PriorRequestInternal

logger = get_logger(__name__)


# ── Join Node (no-op synchronisation barrier) ────────────────────────────────

async def join_node(state: PriorAuthState) -> PriorAuthState:
    """
    No-op pass-through that synchronises the two parallel agents (Agent 1 and
    Agent 2) before the sequential pipeline begins. LangGraph will only fire
    this node once BOTH inbound edges have completed, which is exactly the
    fan-in semantics we need — without it, the next node could fire on the
    first parallel agent's completion.
    """
    return state


# ── RAG Retrieval Node (no LLM) ───────────────────────────────────────────────

async def criteria_retrieval_node(state: PriorAuthState) -> PriorAuthState:
    """
    Query pgvector for relevant clinical criteria.

    Query text strategy (in order of preference):
      1. Agent 1's `primary_clinical_context` — natural-language summary,
         retrieves far more relevant criteria than raw code strings.
      2. Fallback to procedure + diagnosis code concatenation if Agent 1
         output is missing or its primary_clinical_context is empty.

    Output: list of ClinicalCriterion objects passed to Agent 3.
    Every retrieval query is logged to audit_logs.
    """
    db = state.get("_db")
    if not db:
        return {"retrieved_criteria": [], "retrieval_query": None}

    request = state["request"]
    code_output = state.get("code_output")
    procedure_codes = request.all_procedure_codes
    diagnosis_codes = request.all_diagnosis_codes

    # Prefer the natural-language clinical context; fall back to code concat
    primary_context = (code_output.primary_clinical_context or "").strip() if code_output else ""
    if primary_context:
        query_text = primary_context
        query_source = "primary_clinical_context"
    else:
        query_text = " ".join(procedure_codes + diagnosis_codes)
        query_source = "code_concatenation_fallback"

    try:
        from backend.app.criteria.retrieval import retrieve_criteria
        criteria = await retrieve_criteria(
            db=db,
            query_text=query_text,
            top_k=5,
            procedure_codes=procedure_codes,
            diagnosis_codes=diagnosis_codes,
        )
        logger.info(
            "Criteria retrieved",
            count=len(criteria),
            query_source=query_source,
            procedure_codes=procedure_codes,
            diagnosis_codes=diagnosis_codes,
        )

        from backend.app.services.audit import append_audit_log
        await append_audit_log(
            db=db,
            prior_request_id=uuid.UUID(state["prior_request_db_id"]) if state.get("prior_request_db_id") else None,
            event_type="criteria_retrieved",
            actor_type="system",
            data_sources_used=[c["source_document"] for c in criteria if c.get("source_document")],
            criteria_cited=[c["id"] for c in criteria],
            event_data={
                "query": query_text[:500],
                "query_source": query_source,
                "top_k": len(criteria),
            },
        )

        return {"retrieved_criteria": criteria, "retrieval_query": query_text}

    except Exception as exc:
        logger.warning("Criteria retrieval failed", error=str(exc))
        return {"retrieved_criteria": [], "retrieval_query": query_text}


# ── Queue Node ────────────────────────────────────────────────────────────────

async def queue_node(state: PriorAuthState) -> PriorAuthState:
    """
    Places completed AI assessment into reviewer queue.
    Sets SLA deadline based on encounter type and priority rules.

    HARD INVARIANT: tenant_id is mandatory. A request with no tenant_id
    must NEVER silently receive a synthetic UUID and enter a queue — that
    would attach the case to a tenant that does not exist (or worse, a
    different tenant). We raise ValueError so the upstream Celery task
    routes to the failure-fallback queue handler.
    """
    db = state.get("_db")
    if not db:
        return state

    from backend.app.db.models import AIAssessment, ReviewerQueue
    from backend.app.services.audit import append_audit_log

    request = state["request"]
    decision_output = state.get("decision_output")
    prior_request_id = uuid.UUID(state["prior_request_db_id"])

    # ── Tenant invariant ─────────────────────────────────────────────────────
    if not request.tenant_id:
        msg = (
            f"queue_node: missing tenant_id on request "
            f"prior_request_db_id={state.get('prior_request_db_id')} "
            f"authorization_id={getattr(request, 'authorization_id', None)}. "
            f"Refusing to enqueue with a synthetic tenant. "
            f"Investigate the intake adapter that produced this request."
        )
        logger.error("queue_node tenant_id missing", message=msg)
        state["status"] = "failed"
        # Best-effort audit log before raising — never block on audit failure
        try:
            await append_audit_log(
                db=db,
                prior_request_id=prior_request_id,
                event_type="queue_tenant_missing",
                actor_type="system",
                event_data={"error": msg},
            )
            await db.commit()
        except Exception as audit_exc:
            logger.warning("queue_tenant_missing audit log failed", error=str(audit_exc))
        raise ValueError(msg)

    tenant_id_uuid = uuid.UUID(request.tenant_id)

    # SLA deadline: urgent encounter types get 4h, standard get 24h
    urgent_encounters = {2, 3, 5}  # Inpatient, Day Case, Emergency
    is_urgent = request.encounter_type in urgent_encounters or request.is_complaint
    sla_hours = 4 if is_urgent else 24
    sla_deadline = datetime.now(timezone.utc) + timedelta(hours=sla_hours)

    # Save AI assessment to DB
    from sqlalchemy import select
    from backend.app.db.models import PriorRequest

    code_out = state.get("code_output")
    doc_out = state.get("doc_output")
    clin_out = state.get("clinical_output")
    cov_out = state.get("coverage_output")
    dec_out = decision_output

    # Get current assessment version
    from sqlalchemy import func
    version_result = await db.execute(
        select(func.max(AIAssessment.assessment_version)).where(
            AIAssessment.prior_request_id == prior_request_id
        )
    )
    current_version = version_result.scalar() or 0

    criteria_ids = [
        uuid.UUID(c["id"]) for c in (state.get("retrieved_criteria") or [])
        if c.get("id")
    ]

    # mode="json" coerces Decimal/datetime/UUID to JSON-safe primitives.
    # JSONB columns reject native Decimal, so model_dump() alone breaks here.
    assessment = AIAssessment(
        prior_request_id=prior_request_id,
        assessment_version=current_version + 1,
        code_agent_output=code_out.model_dump(mode="json") if code_out else None,
        documentation_agent_output=doc_out.model_dump(mode="json") if doc_out else None,
        clinical_agent_output=clin_out.model_dump(mode="json") if clin_out else None,
        coverage_agent_output=cov_out.model_dump(mode="json") if cov_out else None,
        decision_agent_output=dec_out.model_dump(mode="json") if dec_out else None,
        retrieved_criteria_ids=criteria_ids if criteria_ids else None,
        overall_recommendation=dec_out.recommendation if dec_out else None,
        confidence_signal=clin_out.confidence_signal if clin_out else "low",
        routing_decision="reviewer_required",
        routing_reason="Phase 1: all requests require human reviewer approval",
    )
    db.add(assessment)
    await db.flush()

    # Create or update reviewer queue entry
    from sqlalchemy import select as sa_select
    existing = await db.execute(
        sa_select(ReviewerQueue).where(ReviewerQueue.prior_request_id == prior_request_id)
    )
    queue_entry = existing.scalar_one_or_none()

    if queue_entry:
        queue_entry.ai_assessment_id = assessment.id
        queue_entry.sla_deadline = sla_deadline
        queue_entry.priority = "urgent" if is_urgent else "standard"
        queue_entry.is_complaint = request.is_complaint
    else:
        queue_entry = ReviewerQueue(
            tenant_id=tenant_id_uuid,
            prior_request_id=prior_request_id,
            ai_assessment_id=assessment.id,
            priority="urgent" if is_urgent else "standard",
            queue_status="pending",
            sla_deadline=sla_deadline,
            is_complaint=request.is_complaint,
        )
        db.add(queue_entry)

    # Update prior_request status to processing complete
    pr_result = await db.execute(
        sa_select(PriorRequest).where(PriorRequest.id == prior_request_id)
    )
    pr = pr_result.scalar_one_or_none()
    if pr:
        pr.status = "processing"  # stays processing until reviewer decides

    await append_audit_log(
        db=db,
        prior_request_id=prior_request_id,
        event_type="ai_assessed",
        actor_type="system",
        event_data={
            "recommendation": dec_out.recommendation if dec_out else None,
            "confidence_signal": clin_out.confidence_signal if clin_out else "low",
            "routing": "reviewer_required",
            "sla_deadline": sla_deadline.isoformat(),
        },
    )

    await db.commit()
    logger.info("Placed in reviewer queue", prior_request_id=str(prior_request_id))
    return state


# ── Routing function ──────────────────────────────────────────────────────────

def route_after_decision(state: PriorAuthState) -> str:
    """Phase 1: always reviewer_required."""
    decision_output = state.get("decision_output")
    if decision_output and decision_output.routing_decision == "auto_process":
        return "output_node"  # Phase 2+ only
    return "queue_node"


# ── Graph assembly ────────────────────────────────────────────────────────────

def build_graph() -> StateGraph:
    graph = StateGraph(PriorAuthState)

    graph.add_node("code_validation_node", code_validation_node)
    graph.add_node("documentation_node", documentation_node)
    graph.add_node("join_node", join_node)
    graph.add_node("criteria_retrieval_node", criteria_retrieval_node)
    graph.add_node("clinical_reasoning_node", clinical_reasoning_node)
    graph.add_node("coverage_application_node", coverage_application_node)
    graph.add_node("decision_formation_node", decision_formation_node)
    graph.add_node("queue_node", queue_node)

    # Parallel fan-out: Agent 1 and Agent 2 run concurrently from START
    graph.add_edge(START, "code_validation_node")
    graph.add_edge(START, "documentation_node")

    # Explicit fan-in: both parallel agents converge on join_node before
    # the sequential pipeline begins. LangGraph waits for BOTH inbound
    # edges of join_node before firing it.
    graph.add_edge("code_validation_node", "join_node")
    graph.add_edge("documentation_node", "join_node")

    # join_node → RAG retrieval (no LLM)
    graph.add_edge("join_node", "criteria_retrieval_node")

    # Sequential pipeline
    graph.add_edge("criteria_retrieval_node", "clinical_reasoning_node")
    graph.add_edge("clinical_reasoning_node", "coverage_application_node")
    graph.add_edge("coverage_application_node", "decision_formation_node")

    # Conditional routing
    graph.add_conditional_edges(
        "decision_formation_node",
        route_after_decision,
        {
            "queue_node": "queue_node",
            "output_node": END,  # Phase 2+ auto-process path
        },
    )
    graph.add_edge("queue_node", END)

    return graph


# ── Entry point ───────────────────────────────────────────────────────────────

async def run_agent_pipeline(db, request: PriorRequestInternal, prior_request_db) -> "AIAssessment":
    """
    Run the full agent pipeline for a prior auth request.
    Called from Celery task after eligibility passes.
    Returns the AIAssessment DB record.
    """
    import time
    from backend.app.db.models import AIAssessment
    from sqlalchemy import select as sa_select

    start = time.monotonic()

    # Load clinical submission
    from backend.app.db.models import ClinicalSubmission, Attachment
    clinical_sub_result = await db.execute(
        sa_select(ClinicalSubmission).where(ClinicalSubmission.prior_request_id == prior_request_db.id)
    )
    clinical_sub = clinical_sub_result.scalar_one_or_none()

    attach_result = await db.execute(
        sa_select(Attachment).where(
            Attachment.prior_request_id == prior_request_db.id,
            Attachment.extraction_status == "complete",
        )
    )
    attachments = attach_result.scalars().all()

    clinical_submission_data = {
        "raw_notes_text": clinical_sub.raw_notes_text if clinical_sub else None,
        "extracted_texts": [a.extracted_text for a in attachments if a.extracted_text],
    }

    initial_state: PriorAuthState = {
        "request": request,
        "prior_request_db_id": str(prior_request_db.id),
        "clinical_submission": clinical_submission_data,
        "eligibility_result": None,
        "code_output": None,
        "doc_output": None,
        "retrieved_criteria": [],
        "retrieval_query": None,
        "clinical_output": None,
        "coverage_output": None,
        "decision_output": None,
        "errors": [],
        "status": "processing",
        "_db": db,  # injected for nodes that need DB access (RAG, queue, coverage)
    }

    graph = build_graph().compile()

    final_state = await graph.ainvoke(initial_state)

    latency_ms = int((time.monotonic() - start) * 1000)

    # Retrieve the assessment just written by queue_node
    ai_result = await db.execute(
        sa_select(AIAssessment)
        .where(AIAssessment.prior_request_id == prior_request_db.id)
        .order_by(AIAssessment.assessment_version.desc())
        .limit(1)
    )
    assessment = ai_result.scalar_one_or_none()

    if assessment:
        assessment.total_latency_ms = latency_ms
        await db.commit()

    return assessment
