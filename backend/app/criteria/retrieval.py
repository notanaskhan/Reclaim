"""
Clinical criteria RAG retrieval.
Queries pgvector with cosine similarity on clinical_criteria.embedding.
Every retrieval query is logged (called from graph.py).
"""

from backend.app.core.config import get_settings
from backend.app.core.logging import get_logger

logger = get_logger(__name__)
settings = get_settings()


async def get_embedding(text: str) -> list[float]:
    """Get text embedding from the configured provider (OpenAI or Azure OpenAI)."""
    from backend.app.core.llm import get_embedding_client

    client, model = get_embedding_client()
    response = await client.embeddings.create(input=text, model=model)
    return response.data[0].embedding


async def retrieve_criteria(
    db,
    query_text: str,
    top_k: int | None = None,
    procedure_codes: list[str] | None = None,
    diagnosis_codes: list[str] | None = None,
) -> list[dict]:
    """
    Retrieve relevant clinical criteria using pgvector cosine similarity.
    Falls back to code-based lookup if embedding unavailable.
    Returns list of criterion dicts for PriorAuthState.retrieved_criteria.
    """
    if top_k is None:
        top_k = settings.criteria_rag_top_k

    from sqlalchemy import select, text
    from backend.app.db.models import ClinicalCriteria

    # Try vector search first
    try:
        query_embedding = await get_embedding(query_text)

        # pgvector cosine similarity query
        result = await db.execute(
            select(ClinicalCriteria)
            .where(
                ClinicalCriteria.active == True,  # noqa: E712
                ClinicalCriteria.embedding.is_not(None),
            )
            .order_by(ClinicalCriteria.embedding.cosine_distance(query_embedding))
            .limit(top_k)
        )
        criteria = result.scalars().all()

        logger.info("Vector retrieval complete", count=len(criteria), query=query_text[:50])
        return [_criterion_to_dict(c) for c in criteria]

    except Exception as exc:
        logger.warning("Vector retrieval failed, falling back to code lookup", error=str(exc))

    # Fallback: code-based lookup
    criteria_list = []
    if procedure_codes:
        for code in procedure_codes[:5]:
            result = await db.execute(
                select(ClinicalCriteria)
                .where(
                    ClinicalCriteria.active == True,  # noqa: E712
                    ClinicalCriteria.procedure_codes.contains([code]),
                )
                .limit(2)
            )
            criteria_list.extend(result.scalars().all())

    if diagnosis_codes and len(criteria_list) < top_k:
        for code in diagnosis_codes[:5]:
            result = await db.execute(
                select(ClinicalCriteria)
                .where(
                    ClinicalCriteria.active == True,  # noqa: E712
                    ClinicalCriteria.diagnosis_codes.contains([code]),
                )
                .limit(2)
            )
            criteria_list.extend(result.scalars().all())

    # Deduplicate
    seen_ids = set()
    unique_criteria = []
    for c in criteria_list:
        if str(c.id) not in seen_ids:
            seen_ids.add(str(c.id))
            unique_criteria.append(c)

    return [_criterion_to_dict(c) for c in unique_criteria[:top_k]]


def _criterion_to_dict(c: "ClinicalCriteria") -> dict:
    return {
        "id": str(c.id),
        "criterion_text": c.criterion_text,
        "criterion_type": c.criterion_type,
        "source_layer": c.source_layer,
        "source_document": c.source_document,
        "source_section": c.source_section,
        "procedure_codes": c.procedure_codes or [],
        "diagnosis_codes": c.diagnosis_codes or [],
    }
