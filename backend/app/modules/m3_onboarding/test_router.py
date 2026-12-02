"""FastAPI endpoint tests for Module 3 using mocked DB and real risk_engine."""

import uuid
from datetime import date, timedelta
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from fastapi.testclient import TestClient

from app.core.database import get_db
from app.main import app


async def _override_get_db():
    yield AsyncMock()


def test_m3_routes_with_real_risk_engine() -> None:
    app.dependency_overrides[get_db] = _override_get_db
    emp_id = uuid.uuid4()
    fake_employee = SimpleNamespace(
        id=emp_id,
        candidate_id=None,
        employee_code="TF-1042",
        name="Arjun Mehta",
        email="arjun.mehta@talentflow.io",
        department="Platform Engineering",
        role_title="Senior Backend Engineer",
        seniority="Senior",
        is_remote=True,
        start_date=date.today() + timedelta(days=2),
        exit_date=None,
        lifecycle_stage="PREBOARDING",
        day1_risk_score=0.0,
        day1_shap_reasons={},
        onboarding_tasks=[
            SimpleNamespace(
                id=uuid.uuid4(),
                employee_id=emp_id,
                owner_team="IT",
                title="Ship laptop",
                status="PENDING",
                due_date=date.today() - timedelta(days=1),
                sla_breached=True,
            )
        ],
        assets_and_access=[
            SimpleNamespace(
                id=uuid.uuid4(),
                employee_id=emp_id,
                item_type="HARDWARE",
                item_name='MacBook Pro 16"',
                privilege_level="STANDARD",
                status="REQUESTED",
            )
        ],
    )

    try:
        with patch("app.main.init_db", new=AsyncMock()), TestClient(app) as client:
            ping_res = client.get("/api/v1/m3/ping")
            assert ping_res.status_code == 200
            assert ping_res.json() == {"module": "m3_onboarding", "status": "ready"}

            with patch(
                "app.modules.m3_onboarding.service.OnboardingService.list_onboarding_employees",
                new=AsyncMock(return_value=[fake_employee]),
            ):
                list_res = client.get("/api/v1/m3/employees")
                assert list_res.status_code == 200
                assert list_res.json()[0]["name"] == "Arjun Mehta"

            with patch(
                "app.modules.m3_onboarding.service.OnboardingService.get_employee_with_details",
                new=AsyncMock(return_value=fake_employee),
            ):
                pred_res = client.post(f"/api/v1/m3/employees/{emp_id}/predict-risk")
                assert pred_res.status_code == 200
                body = pred_res.json()
                assert body["risk_tier"] in {"HIGH", "CRITICAL"}
                assert len(body["top_factors"]) == 6
    finally:
        app.dependency_overrides.clear()
