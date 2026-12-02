"""Pytest suite for Module 5 Rule-Based Exit Risk Engine (exit_scorer.py)."""

from __future__ import annotations

from datetime import date, datetime, timedelta
from typing import Any

import pytest

try:
    from app.modules.m5_offboarding.exit_scorer import (
        _classify_risk_tier,
        score_exit_risk,
    )
    from app.modules.m5_offboarding.schemas import ExitRiskAssessmentResponse
except ImportError:  # Allows running pytest directly inside m5_offboarding/
    from exit_scorer import (  # type: ignore[no-redef]
        _classify_risk_tier,
        score_exit_risk,
    )
    from schemas import ExitRiskAssessmentResponse  # type: ignore[no-redef]


REF_DATE = date(2026, 6, 15)


def _base_employee(**overrides: Any) -> dict[str, Any]:
    """Build a valid Employee-shaped dict anchored to a fixed reference_date."""
    record: dict[str, Any] = {
        "employee_code": "TF-0900",
        "name": "Alex Rivera",
        "department": "Platform Engineering",
        "role_title": "Software Engineer",
        "seniority": "Mid",
        "is_remote": False,
        "start_date": REF_DATE - timedelta(days=365),
        "exit_date": REF_DATE + timedelta(days=20),
        "lifecycle_stage": "OFFBOARDING",
        "reference_date": REF_DATE,
    }
    record.update(overrides)
    return record


class TestExitRiskDimensionsAndPriorities:
    """Tests covering all 5 risk dimensions and ADMIN access priority."""

    def test_critical_seed_aligned_offboarding_profile(self) -> None:
        employee = _base_employee(
            employee_code="TF-0615",
            name="Jordan Mercer",
            department="Cloud Infrastructure",
            role_title="Principal DevOps Engineer",
            seniority="Principal",
            is_remote=True,
            start_date=REF_DATE - timedelta(days=610),
            exit_date=REF_DATE + timedelta(days=5),
            lifecycle_stage="OFFBOARDING",
        )
        assets = [
            {
                "item_type": "CLOUD_IAM",
                "item_name": "AWS Production Root & Billing IAM",
                "privilege_level": "ADMIN",
                "status": "PROVISIONED",
            },
            {
                "item_type": "REPO_ACCESS",
                "item_name": "github.com/talentflow/infra-terraform",
                "privilege_level": "ADMIN",
                "status": "PROVISIONED",
            },
            {
                "item_type": "HARDWARE",
                "item_name": 'MacBook Pro 16" M3 Max',
                "privilege_level": "STANDARD",
                "status": "PROVISIONED",
            },
        ]

        result = score_exit_risk(employee, assets)

        assert 0.85 <= result["exit_risk_score"] <= 1.0
        assert result["risk_tier"] == "CRITICAL"
        assert any("ADMIN CLOUD_IAM" in reason for reason in result["reasons"])
        assert any("ADMIN REPO_ACCESS" in reason for reason in result["reasons"])
        assert any("HARDWARE" in reason for reason in result["reasons"])
        assert any("Principal" in reason for reason in result["reasons"])
        assert result["recommendations"][0].startswith("[P1]")
        assert result["recommendations"][1].startswith("[P1]")

    def test_active_employee_with_standard_assets_is_low_risk(self) -> None:
        employee = _base_employee(
            employee_code="TF-0891",
            name="Claire Bennett",
            seniority="Staff",
            is_remote=False,
            start_date=REF_DATE - timedelta(days=240),
            exit_date=None,
            lifecycle_stage="ACTIVE",
        )
        assets = [
            {
                "item_type": "HARDWARE",
                "item_name": 'MacBook Pro 14" M3 Pro',
                "privilege_level": "STANDARD",
                "status": "PROVISIONED",
            },
            {
                "item_type": "CLOUD_IAM",
                "item_name": "AWS Staging IAM Role",
                "privilege_level": "STANDARD",
                "status": "PROVISIONED",
            },
            {
                "item_type": "REPO_ACCESS",
                "item_name": "github.com/talentflow/core-api",
                "privilege_level": "STANDARD",
                "status": "PROVISIONED",
            },
        ]

        result = score_exit_risk(employee, assets)

        assert 0.0 <= result["exit_risk_score"] < 0.30
        assert result["risk_tier"] == "LOW"
        assert len(result["reasons"]) >= 1
        assert len(result["recommendations"]) >= 1

    def test_admin_cloud_iam_and_repo_access_outrank_standard_and_hardware(self) -> None:
        employee = _base_employee(is_remote=True, exit_date=REF_DATE + timedelta(days=10))

        admin_iam = score_exit_risk(
            employee,
            [
                {
                    "item_type": "CLOUD_IAM",
                    "item_name": "AWS Prod Admin",
                    "privilege_level": "ADMIN",
                    "status": "PROVISIONED",
                }
            ],
        )
        admin_repo = score_exit_risk(
            employee,
            [
                {
                    "item_type": "REPO_ACCESS",
                    "item_name": "github.com/talentflow/core",
                    "privilege_level": "ADMIN",
                    "status": "PROVISIONED",
                }
            ],
        )
        remote_hw_only = score_exit_risk(
            employee,
            [
                {
                    "item_type": "HARDWARE",
                    "item_name": "MacBook Pro",
                    "privilege_level": "STANDARD",
                    "status": "PROVISIONED",
                }
            ],
        )
        std_saas_only = score_exit_risk(
            employee,
            [
                {
                    "item_type": "SAAS_LICENSE",
                    "item_name": "Okta SSO",
                    "privilege_level": "STANDARD",
                    "status": "PROVISIONED",
                }
            ],
        )

        assert admin_iam["exit_risk_score"] > admin_repo["exit_risk_score"]
        assert admin_repo["exit_risk_score"] > remote_hw_only["exit_risk_score"]
        assert remote_hw_only["exit_risk_score"] > std_saas_only["exit_risk_score"]

    def test_recommendation_priority_order_p1_before_p2_and_p3(self) -> None:
        employee = _base_employee(
            seniority="Principal",
            is_remote=True,
            start_date=REF_DATE - timedelta(days=1825),
            exit_date=REF_DATE + timedelta(days=3),
        )
        assets = [
            {
                "item_type": "HARDWARE",
                "item_name": "MacBook Pro",
                "privilege_level": "STANDARD",
                "status": "PROVISIONED",
            },
            {
                "item_type": "SAAS_LICENSE",
                "item_name": "Slack Enterprise",
                "privilege_level": "STANDARD",
                "status": "PROVISIONED",
            },
            {
                "item_type": "REPO_ACCESS",
                "item_name": "github.com/talentflow/infra",
                "privilege_level": "ADMIN",
                "status": "PROVISIONED",
            },
            {
                "item_type": "CLOUD_IAM",
                "item_name": "AWS Prod IAM",
                "privilege_level": "ADMIN",
                "status": "PROVISIONED",
            },
        ]

        recs = score_exit_risk(employee, assets)["recommendations"]
        tags = [rec.split("]", 1)[0] + "]" for rec in recs]
        assert tags == ["[P1]", "[P1]", "[P2]", "[P3]", "[Continuity]"]

    def test_revoked_and_requested_assets_never_contribute_to_risk(self) -> None:
        employee = _base_employee(
            is_remote=True,
            seniority="Senior",
            exit_date=REF_DATE + timedelta(days=2),
        )
        baseline = score_exit_risk(employee, [])
        with_revoked_and_requested = score_exit_risk(
            employee,
            [
                {
                    "item_type": "CLOUD_IAM",
                    "item_name": "AWS Production Admin",
                    "privilege_level": "ADMIN",
                    "status": "REVOKED",
                },
                {
                    "item_type": "REPO_ACCESS",
                    "item_name": "github.com/talentflow/core",
                    "privilege_level": "ADMIN",
                    "status": "REVOKED",
                },
                {
                    "item_type": "HARDWARE",
                    "item_name": "MacBook Pro 16",
                    "privilege_level": "STANDARD",
                    "status": "REVOKED",
                },
                {
                    "item_type": "CLOUD_IAM",
                    "item_name": "Pending Sandbox Role",
                    "privilege_level": "ADMIN",
                    "status": "REQUESTED",
                },
            ],
        )

        assert with_revoked_and_requested == baseline
        assert with_revoked_and_requested["risk_tier"] == "LOW"
        assert not any("AWS Production Admin" in r for r in with_revoked_and_requested["reasons"])

    def test_remote_unreturned_hardware_risk_exceeds_onsite(self) -> None:
        hardware = [
            {
                "item_type": "HARDWARE",
                "item_name": "MacBook Pro 16",
                "privilege_level": "STANDARD",
                "status": "PROVISIONED",
            }
        ]
        remote_res = score_exit_risk(
            _base_employee(is_remote=True, exit_date=REF_DATE + timedelta(days=3)),
            hardware,
        )
        onsite_res = score_exit_risk(
            _base_employee(is_remote=False, exit_date=REF_DATE + timedelta(days=3)),
            hardware,
        )
        no_hw_res = score_exit_risk(
            _base_employee(is_remote=True, exit_date=REF_DATE + timedelta(days=3)),
            [],
        )

        assert remote_res["exit_risk_score"] > onsite_res["exit_risk_score"]
        assert onsite_res["exit_risk_score"] > no_hw_res["exit_risk_score"]
        assert any("Remote employee" in r for r in remote_res["reasons"])


class TestMonotonicity:
    """Verify risk strictly responds monotonically across all 5 dimensions."""

    def test_exit_proximity_monotonicity(self) -> None:
        assets = [
            {
                "item_type": "CLOUD_IAM",
                "item_name": "AWS Prod Admin",
                "privilege_level": "ADMIN",
                "status": "PROVISIONED",
            }
        ]
        deltas = [45, 20, 10, 5, 2, 0, -2]
        scores = [
            score_exit_risk(
                _base_employee(exit_date=REF_DATE + timedelta(days=d)), assets
            )["exit_risk_score"]
            for d in deltas
        ]
        assert scores == sorted(scores)
        assert scores[-1] > scores[0]

    def test_admin_asset_count_monotonicity(self) -> None:
        employee = _base_employee(exit_date=REF_DATE + timedelta(days=5))
        zero = score_exit_risk(employee, [])["exit_risk_score"]
        one = score_exit_risk(
            employee,
            [
                {
                    "item_type": "CLOUD_IAM",
                    "item_name": "AWS Role 1",
                    "privilege_level": "ADMIN",
                }
            ],
        )["exit_risk_score"]
        two = score_exit_risk(
            employee,
            [
                {
                    "item_type": "CLOUD_IAM",
                    "item_name": "AWS Role 1",
                    "privilege_level": "ADMIN",
                },
                {
                    "item_type": "CLOUD_IAM",
                    "item_name": "AWS Role 2",
                    "privilege_level": "ADMIN",
                },
            ],
        )["exit_risk_score"]
        three = score_exit_risk(
            employee,
            [
                {
                    "item_type": "CLOUD_IAM",
                    "item_name": "AWS Role 1",
                    "privilege_level": "ADMIN",
                },
                {
                    "item_type": "CLOUD_IAM",
                    "item_name": "AWS Role 2",
                    "privilege_level": "ADMIN",
                },
                {
                    "item_type": "REPO_ACCESS",
                    "item_name": "github.com/org/core",
                    "privilege_level": "ADMIN",
                },
            ],
        )["exit_risk_score"]

        assert zero < one < two < three

    def test_seniority_and_tenure_continuity_monotonicity(self) -> None:
        junior_short = score_exit_risk(
            _base_employee(
                seniority="Junior",
                start_date=REF_DATE - timedelta(days=60),
            ),
            [],
        )["exit_risk_score"]
        senior_mid_tenure = score_exit_risk(
            _base_employee(
                seniority="Senior",
                start_date=REF_DATE - timedelta(days=730),
            ),
            [],
        )["exit_risk_score"]
        principal_long = score_exit_risk(
            _base_employee(
                seniority="Principal",
                start_date=REF_DATE - timedelta(days=2000),
            ),
            [],
        )["exit_risk_score"]

        assert junior_short < senior_mid_tenure < principal_long


class TestBoundariesAndContracts:
    """Boundary behavior, determinism, date formats, and schema contract checks."""

    @pytest.mark.parametrize(
        ("score", "expected_tier"),
        [
            (0.0, "LOW"),
            (0.2999, "LOW"),
            (0.30, "MEDIUM"),
            (0.5999, "MEDIUM"),
            (0.60, "HIGH"),
            (0.8499, "HIGH"),
            (0.85, "CRITICAL"),
            (1.0, "CRITICAL"),
        ],
    )
    def test_risk_tier_thresholds(self, score: float, expected_tier: str) -> None:
        assert _classify_risk_tier(score) == expected_tier

    def test_score_is_clamped_to_unit_interval_and_deterministic(self) -> None:
        employee = _base_employee(
            seniority="VP Engineering",
            is_remote=True,
            start_date=REF_DATE - timedelta(days=3000),
            exit_date=REF_DATE - timedelta(days=5),
            lifecycle_stage="EXITED",
        )
        assets = [
            {"item_type": "CLOUD_IAM", "item_name": f"IAM-{i}", "privilege_level": "ADMIN"}
            for i in range(5)
        ] + [
            {"item_type": "REPO_ACCESS", "item_name": f"Repo-{i}", "privilege_level": "ADMIN"}
            for i in range(5)
        ] + [
            {"item_type": "HARDWARE", "item_name": f"HW-{i}", "privilege_level": "STANDARD"}
            for i in range(4)
        ] + [
            {"item_type": "SAAS_LICENSE", "item_name": f"SaaS-{i}", "privilege_level": "STANDARD"}
            for i in range(4)
        ]

        first = score_exit_risk(employee, assets)
        second = score_exit_risk(employee, assets)

        assert first == second
        assert 0.0 <= first["exit_risk_score"] <= 1.0
        assert first["exit_risk_score"] == 1.0
        assert first["risk_tier"] == "CRITICAL"

    def test_supports_iso_string_and_datetime_dates_and_int_bool(self) -> None:
        employee = {
            "start_date": "2023-01-15",
            "exit_date": datetime(2026, 6, 15, 17, 0, 0),
            "reference_date": "2026-06-15",
            "is_remote": 1,
            "seniority": "Staff",
            "lifecycle_stage": "offboarding",
        }
        result = score_exit_risk(employee, [])
        assert 0.0 <= result["exit_risk_score"] <= 1.0
        assert any("0 days remaining" in r for r in result["reasons"])

    def test_preboarding_future_start_date_clamps_tenure_to_zero(self) -> None:
        employee = _base_employee(
            start_date=REF_DATE + timedelta(days=10),
            exit_date=None,
            lifecycle_stage="PREBOARDING",
        )
        result = score_exit_risk(employee, [])
        assert 0.0 <= result["exit_risk_score"] < 0.30
        assert result["risk_tier"] == "LOW"

    def test_exited_stage_without_exit_date_flags_missing_date(self) -> None:
        employee = _base_employee(
            exit_date=None,
            lifecycle_stage="EXITED",
        )
        result = score_exit_risk(
            employee,
            [
                {
                    "item_type": "CLOUD_IAM",
                    "item_name": "AWS Admin",
                    "privilege_level": "ADMIN",
                }
            ],
        )
        assert result["risk_tier"] in {"MEDIUM", "HIGH", "CRITICAL"}
        assert any("no exit_date recorded" in r for r in result["reasons"])
        assert any("exit_date" in rec for rec in result["recommendations"])

    def test_schemas_py_contract_unchanged_without_recommendations_field(self) -> None:
        assert "recommendations" not in ExitRiskAssessmentResponse.model_fields


class TestInputValidation:
    """Validate strict type and value error handling for malformed inputs."""

    def test_rejects_non_mapping_employee_and_non_list_assets(self) -> None:
        with pytest.raises(TypeError):
            score_exit_risk(["not", "a", "dict"], [])  # type: ignore[arg-type]

        with pytest.raises(TypeError):
            score_exit_risk(_base_employee(), "not-a-list")  # type: ignore[arg-type]

        with pytest.raises(TypeError):
            score_exit_risk(_base_employee(), ["not-a-dict"])  # type: ignore[list-item]

    def test_rejects_missing_required_employee_fields(self) -> None:
        with pytest.raises(ValueError, match="missing required"):
            score_exit_risk({"is_remote": True, "seniority": "Senior"}, [])

    @pytest.mark.parametrize(
        "bad_patch",
        [
            {"start_date": None},
            {"start_date": "not-a-date"},
            {"exit_date": "2026/06/01"},
            {"exit_date": date(2020, 1, 1)},  # precedes start_date
            {"is_remote": "true"},
            {"is_remote": 2},
            {"seniority": "   "},
            {"seniority": 123},
            {"lifecycle_stage": "TERMINATED"},
        ],
    )
    def test_rejects_invalid_employee_values(self, bad_patch: dict[str, Any]) -> None:
        payload = _base_employee(**bad_patch)
        with pytest.raises(ValueError):
            score_exit_risk(payload, [])

    @pytest.mark.parametrize(
        "bad_asset",
        [
            {"item_type": "DATABASE", "item_name": "Prod DB"},
            {"item_type": "CLOUD_IAM", "item_name": "   "},
            {
                "item_type": "CLOUD_IAM",
                "item_name": "AWS Role",
                "privilege_level": "ROOT",
            },
            {
                "item_type": "HARDWARE",
                "item_name": "Laptop",
                "status": "LOST",
            },
        ],
    )
    def test_rejects_invalid_asset_values(self, bad_asset: dict[str, Any]) -> None:
        with pytest.raises(ValueError):
            score_exit_risk(_base_employee(), [bad_asset])
