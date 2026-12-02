"""FastAPI endpoint tests for Module 1 using dependency-overridden async DB."""

import uuid
from datetime import datetime, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from fastapi.testclient import TestClient

from app.core.database import get_db
from app.main import app


async def _override_get_db():
    yield AsyncMock()


def test_m1_routes_without_live_db() -> None:
    app.dependency_overrides[get_db] = _override_get_db
    job_id = uuid.uuid4()
    cand_id = uuid.uuid4()
    now = datetime.now(timezone.utc)

    fake_job = SimpleNamespace(
        id=job_id,
        title="Senior Backend Engineer",
        department="Platform",
        seniority="Senior",
        description="Build async FastAPI services with PostgreSQL and Docker.",
        required_skills=["Python", "FastAPI", "Docker"],
        status="OPEN",
        created_at=now,
        candidate_count=1,
    )
    fake_candidate = SimpleNamespace(
        id=cand_id,
        job_id=job_id,
        name="Priya Sharma",
        email="priya@example.com",
        resume_text="Python FastAPI PostgreSQL Docker engineer with 6 years experience.",
        parsed_skills=["Python", "FastAPI", "PostgreSQL", "Docker"],
        match_score=0.92,
        match_explanation={
            "matched_skills": ["Python", "FastAPI", "Docker"],
            "missing_skills": [],
            "semantic_similarity": 0.88,
            "skill_coverage": 1.0,
            "rationale": "Strong semantic alignment; all 3 required skills verified.",
        },
        stage="SCREENED",
        created_at=now,
    )

    try:
        with patch("app.main.init_db", new=AsyncMock()), TestClient(app) as client:
            ping_res = client.get("/api/v1/m1/ping")
            assert ping_res.status_code == 200
            assert ping_res.json() == {"module": "m1_shortlisting", "status": "ready"}

            with patch(
                "app.modules.m1_shortlisting.service.ShortlistingService.list_jobs",
                new=AsyncMock(return_value=[fake_job]),
            ):
                jobs_res = client.get("/api/v1/m1/jobs")
                assert jobs_res.status_code == 200
                assert jobs_res.json()[0]["title"] == "Senior Backend Engineer"

            with (
                patch(
                    "app.modules.m1_shortlisting.service.ShortlistingService.get_job",
                    new=AsyncMock(return_value=fake_job),
                ),
                patch(
                    "app.modules.m1_shortlisting.service.ShortlistingService.shortlist_candidate",
                    new=AsyncMock(return_value=fake_candidate),
                ),
            ):
                shortlist_res = client.post(
                    "/api/v1/m1/shortlist/text",
                    json={
                        "job_id": str(job_id),
                        "name": "Priya Sharma",
                        "email": "priya@example.com",
                        "resume_text": "Python FastAPI PostgreSQL Docker engineer with 6 years experience.",
                    },
                )
                assert shortlist_res.status_code == 201
                body = shortlist_res.json()
                assert body["match_score"] == 0.92
                assert body["match_explanation"]["matched_skills"] == [
                    "Python",
                    "FastAPI",
                    "Docker",
                ]
    finally:
        app.dependency_overrides.clear()
