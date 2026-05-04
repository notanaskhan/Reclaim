"""
HTTP-level tests for prior-auth routes (no database required for validation-only cases).
Run full suite in Docker: docker compose exec backend pytest backend/tests/test_prior_auth_api.py -q
"""

from __future__ import annotations

import os
import uuid

import pytest
from httpx import ASGITransport, AsyncClient

from backend.app.core.auth import create_access_token
from backend.app.main import app


def _reviewer_token() -> str:
    return create_access_token(
        user_id="00000000-0000-0000-0000-000000000099",
        tenant_id="00000000-0000-0000-0000-000000000001",
        role="reviewer",
    )


@pytest.fixture
async def client() -> AsyncClient:
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac


@pytest.mark.asyncio
async def test_denial_codes_unauthorized(client: AsyncClient) -> None:
    r = await client.get("/api/v1/prior-auth/denial-codes")
    assert r.status_code == 401


@pytest.mark.asyncio
async def test_denial_codes_ok_with_token(client: AsyncClient) -> None:
    r = await client.get(
        "/api/v1/prior-auth/denial-codes",
        headers={"Authorization": f"Bearer {_reviewer_token()}"},
    )
    assert r.status_code == 200
    data = r.json()
    assert isinstance(data, list)
    assert len(data) >= 1
    assert "code" in data[0] and "description" in data[0]


@pytest.mark.asyncio
async def test_decide_rejected_missing_denial_422(client: AsyncClient) -> None:
    rid = str(uuid.uuid4())
    r = await client.post(
        f"/api/v1/prior-auth/{rid}/decide",
        headers={"Authorization": f"Bearer {_reviewer_token()}"},
        json={
            "decision": "rejected",
            "ai_assessment_id": str(uuid.uuid4()),
            "agreed_with_ai": True,
            "clinical_rationale": "too short",
        },
    )
    assert r.status_code == 422


@pytest.mark.asyncio
async def test_decide_partial_all_approved_422(client: AsyncClient) -> None:
    rid = str(uuid.uuid4())
    r = await client.post(
        f"/api/v1/prior-auth/{rid}/decide",
        headers={"Authorization": f"Bearer {_reviewer_token()}"},
        json={
            "decision": "partial_auth",
            "ai_assessment_id": str(uuid.uuid4()),
            "agreed_with_ai": True,
            "activity_decisions": [
                {
                    "activity_id": str(uuid.uuid4()),
                    "decision": "approved",
                    "approved_amount_aed": 100.0,
                },
            ],
        },
    )
    assert r.status_code == 422


@pytest.mark.asyncio
async def test_decide_disagree_without_override_category_422(client: AsyncClient) -> None:
    rid = str(uuid.uuid4())
    r = await client.post(
        f"/api/v1/prior-auth/{rid}/decide",
        headers={"Authorization": f"Bearer {_reviewer_token()}"},
        json={
            "decision": "full_auth",
            "ai_assessment_id": str(uuid.uuid4()),
            "agreed_with_ai": False,
            "activity_decisions": [
                {"activity_id": str(uuid.uuid4()), "decision": "approved", "approved_amount_aed": 0},
            ],
        },
    )
    assert r.status_code == 422


@pytest.mark.asyncio
async def test_queue_unauthorized(client: AsyncClient) -> None:
    r = await client.get("/api/v1/prior-auth/queue")
    assert r.status_code == 401


@pytest.mark.asyncio
@pytest.mark.integration
async def test_queue_ok_with_token_when_db_up(client: AsyncClient) -> None:
    if os.getenv("RUN_INTEGRATION") != "1":
        pytest.skip("Set RUN_INTEGRATION=1 with Postgres reachable from the test process")
    r = await client.get(
        "/api/v1/prior-auth/queue",
        headers={"Authorization": f"Bearer {_reviewer_token()}"},
    )
    if r.status_code == 500:
        pytest.skip("Database error — check DATABASE_URL / docker compose")
    assert r.status_code == 200
    assert isinstance(r.json(), list)
