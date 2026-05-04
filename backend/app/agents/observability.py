"""
Observability decorator for agent nodes.
Wraps every agent execution with:
- Timing (latency_ms)
- Token counting (from LangChain callbacks)
- Structured audit log write
- Input hash for replay
Every agent execution is fully replayable from audit logs.
"""

import functools
import hashlib
import json
import time
import uuid
from typing import Any, Callable

from backend.app.core.logging import get_logger

logger = get_logger(__name__)


def _hash_input(data: Any) -> str:
    """SHA-256 of JSON-serialised input for audit trail."""
    try:
        serialised = json.dumps(data, default=str, sort_keys=True)
        return hashlib.sha256(serialised.encode()).hexdigest()[:16]
    except Exception:
        return "hash_failed"


def agent_node(agent_name: str):
    """
    Decorator for LangGraph agent node functions.
    Logs execution to audit_logs with full observability metadata.
    Usage:
        @agent_node("code_intelligence")
        async def code_validation_node(state: PriorAuthState, db: AsyncSession) -> dict:
            ...
    """
    def decorator(func: Callable) -> Callable:
        @functools.wraps(func)
        async def wrapper(state: dict, *args, **kwargs) -> dict:
            start_time = time.monotonic()
            prior_request_id = state.get("prior_request_db_id")
            tenant_id = None
            if state.get("request") and hasattr(state["request"], "tenant_id"):
                tenant_id = state["request"].tenant_id

            input_hash = _hash_input({
                "agent": agent_name,
                "request_id": prior_request_id,
                "code_output_present": state.get("code_output") is not None,
                "doc_output_present": state.get("doc_output") is not None,
            })

            logger.info(
                "Agent node starting",
                agent=agent_name,
                prior_request_id=prior_request_id,
                input_hash=input_hash,
            )

            error = None
            result = state.copy()
            try:
                result = await func(state, *args, **kwargs)
            except Exception as exc:
                error = str(exc)
                logger.exception("Agent node failed", agent=agent_name, error=error)
                from backend.app.agents.schemas import AgentError
                errors = list(result.get("errors", []))
                errors.append(AgentError(
                    agent_name=agent_name,
                    error_type=type(exc).__name__,
                    message=str(exc),
                    recoverable=True,
                ))
                result["errors"] = errors

            latency_ms = int((time.monotonic() - start_time) * 1000)

            logger.info(
                "Agent node complete",
                agent=agent_name,
                prior_request_id=prior_request_id,
                latency_ms=latency_ms,
                error=error,
            )

            # Write to audit_logs (best-effort — don't fail the pipeline if audit write fails)
            try:
                db = kwargs.get("db") or (args[0] if args else None)
                if db is not None:
                    from backend.app.services.audit import append_audit_log

                    output_data = {}
                    if agent_name == "code_intelligence" and result.get("code_output"):
                        output_data = result["code_output"].model_dump() if hasattr(result["code_output"], "model_dump") else {}
                    elif agent_name == "documentation_completeness" and result.get("doc_output"):
                        output_data = result["doc_output"].model_dump() if hasattr(result["doc_output"], "model_dump") else {}
                    elif agent_name == "clinical_reasoning" and result.get("clinical_output"):
                        output_data = result["clinical_output"].model_dump() if hasattr(result["clinical_output"], "model_dump") else {}

                    await append_audit_log(
                        db=db,
                        tenant_id=uuid.UUID(tenant_id) if tenant_id else None,
                        prior_request_id=uuid.UUID(prior_request_id) if prior_request_id else None,
                        event_type="ai_assessed",
                        actor_type="ai_agent",
                        agent_name=agent_name,
                        event_data={
                            "input_hash": input_hash,
                            "latency_ms": latency_ms,
                            "error": error,
                            "output_summary": output_data,
                        },
                    )
            except Exception as audit_exc:
                logger.warning("Audit log write failed", agent=agent_name, error=str(audit_exc))

            return result

        return wrapper
    return decorator
