"""Pytest suite for Module 3 AI Engine (risk_engine.py)."""

from __future__ import annotations

import math

import pytest

try:
    from app.modules.m3_onboarding.risk_engine import (
        RISK_FEATURE_NAMES,
        VALID_ITEM_TYPES,
        VALID_PRIVILEGE_LEVELS,
        _classify_risk_tier,
        predict_day1_delay_risk,
        recommend_onboarding_kit,
    )
except ImportError:  # Allows running pytest directly inside m3_onboarding/
    from risk_engine import (  # type: ignore[no-redef]
        RISK_FEATURE_NAMES,
        VALID_ITEM_TYPES,
        VALID_PRIVILEGE_LEVELS,
        _classify_risk_tier,
        predict_day1_delay_risk,
        recommend_onboarding_kit,
    )


def _sample_peer_history() -> list[dict]:
    """Build representative multi-department peer records for KNN testing."""
    return [
        {
            "department": "Platform Engineering",
            "role_title": "Senior Backend Engineer",
            "seniority": "Senior",
            "is_remote": True,
            "assets": [
                {
                    "item_type": "HARDWARE",
                    "item_name": 'MacBook Pro 16" M3 Max',
                    "privilege_level": "STANDARD",
                },
                {
                    "item_type": "SAAS_LICENSE",
                    "item_name": "Okta SSO & WireGuard VPN",
                    "privilege_level": "STANDARD",
                },
                {
                    "item_type": "CLOUD_IAM",
                    "item_name": "AWS Staging IAM Role",
                    "privilege_level": "STANDARD",
                },
                {
                    "item_type": "REPO_ACCESS",
                    "item_name": "github.com/talentflow/core-api",
                    "privilege_level": "STANDARD",
                },
                {
                    "item_type": "CLOUD_IAM",
                    "item_name": "Legacy Decommissioned Bucket",
                    "privilege_level": "ADMIN",
                    "status": "REVOKED",
                },
            ],
        },
        {
            "department": "Platform Engineering",
            "role_title": "Senior Backend Engineer",
            "seniority": "Senior",
            "is_remote": True,
            "assets": [
                {
                    "item_type": "HARDWARE",
                    "item_name": 'MacBook Pro 16" M3 Max',
                    "privilege_level": "STANDARD",
                },
                {
                    "item_type": "SAAS_LICENSE",
                    "item_name": "Okta SSO & WireGuard VPN",
                    "privilege_level": "STANDARD",
                },
                {
                    "item_type": "CLOUD_IAM",
                    "item_name": "AWS Staging IAM Role",
                    "privilege_level": "STANDARD",
                },
                {
                    "item_type": "REPO_ACCESS",
                    "item_name": "github.com/talentflow/core-api",
                    "privilege_level": "STANDARD",
                },
            ],
        },
        {
            "department": "Platform Engineering",
            "role_title": "Staff Software Engineer",
            "seniority": "Staff",
            "is_remote": False,
            "assets": [
                {
                    "item_type": "HARDWARE",
                    "item_name": 'MacBook Pro 14" M3 Pro',
                    "privilege_level": "STANDARD",
                },
                {
                    "item_type": "CLOUD_IAM",
                    "item_name": "AWS Staging IAM Role",
                    "privilege_level": "STANDARD",
                },
                {
                    "item_type": "REPO_ACCESS",
                    "item_name": "github.com/talentflow/core-api",
                    "privilege_level": "ADMIN",
                },
            ],
        },
        {
            "department": "Design Systems",
            "role_title": "Product Designer",
            "seniority": "Mid-Senior",
            "is_remote": True,
            "assets": [
                {
                    "item_type": "HARDWARE",
                    "item_name": 'MacBook Pro 14" M3 Pro',
                    "privilege_level": "STANDARD",
                },
                {
                    "item_type": "SAAS_LICENSE",
                    "item_name": "Figma Enterprise Seat",
                    "privilege_level": "STANDARD",
                },
                {
                    "item_type": "REPO_ACCESS",
                    "item_name": "github.com/talentflow/design-tokens",
                    "privilege_level": "STANDARD",
                },
            ],
        },
        {
            "department": "Design Systems",
            "role_title": "Product Designer",
            "seniority": "Mid-Senior",
            "is_remote": False,
            "assets": [
                {
                    "item_type": "HARDWARE",
                    "item_name": 'MacBook Pro 14" M3 Pro',
                    "privilege_level": "STANDARD",
                },
                {
                    "item_type": "SAAS_LICENSE",
                    "item_name": "Figma Enterprise Seat",
                    "privilege_level": "STANDARD",
                },
            ],
        },
    ]


class TestPredictDay1DelayRisk:
    """Tests for XGBoost + SHAP Day-1 delay risk prediction."""

    def test_high_risk_remote_preboarding_profile(self) -> None:
        result = predict_day1_delay_risk(
            {
                "days_until_start": 2,
                "is_remote": True,
                "pending_hardware_count": 2,
                "sla_breached_count": 2,
                "incomplete_it_tasks": 3,
                "incomplete_hr_tasks": 1,
            }
        )

        assert 0.0 <= result["day1_risk_score"] <= 1.0
        assert result["day1_risk_score"] >= 0.60
        assert result["risk_tier"] in {"HIGH", "CRITICAL"}
        assert len(result["top_factors"]) == len(RISK_FEATURE_NAMES)

        impacts = [abs(item["impact"]) for item in result["top_factors"]]
        assert impacts == sorted(impacts, reverse=True)

        for factor in result["top_factors"]:
            assert factor["feature"] in RISK_FEATURE_NAMES
            assert isinstance(factor["impact"], float)
            assert isinstance(factor["detail"], str) and len(factor["detail"]) > 10

    def test_low_risk_onsite_ready_profile(self) -> None:
        result = predict_day1_delay_risk(
            {
                "days_until_start": 21,
                "is_remote": False,
                "pending_hardware_count": 0,
                "sla_breached_count": 0,
                "incomplete_it_tasks": 0,
                "incomplete_hr_tasks": 0,
            }
        )

        assert 0.0 <= result["day1_risk_score"] < 0.30
        assert result["risk_tier"] == "LOW"
        assert len(result["top_factors"]) == len(RISK_FEATURE_NAMES)

    def test_risk_increases_with_operational_blockers(self) -> None:
        baseline = predict_day1_delay_risk(
            {
                "days_until_start": 10,
                "is_remote": False,
                "pending_hardware_count": 0,
                "sla_breached_count": 0,
                "incomplete_it_tasks": 1,
                "incomplete_hr_tasks": 0,
            }
        )
        escalated = predict_day1_delay_risk(
            {
                "days_until_start": 2,
                "is_remote": True,
                "pending_hardware_count": 2,
                "sla_breached_count": 2,
                "incomplete_it_tasks": 4,
                "incomplete_hr_tasks": 2,
            }
        )

        assert escalated["day1_risk_score"] > baseline["day1_risk_score"]

    def test_prediction_is_deterministic(self) -> None:
        features = {
            "days_until_start": 5,
            "is_remote": True,
            "pending_hardware_count": 1,
            "sla_breached_count": 1,
            "incomplete_it_tasks": 2,
            "incomplete_hr_tasks": 1,
        }
        first = predict_day1_delay_risk(features)
        second = predict_day1_delay_risk(features)
        assert first == second

    def test_overdue_negative_days_until_start_is_supported(self) -> None:
        result = predict_day1_delay_risk(
            {
                "days_until_start": -1,
                "is_remote": True,
                "pending_hardware_count": 1,
                "sla_breached_count": 1,
                "incomplete_it_tasks": 2,
                "incomplete_hr_tasks": 0,
            }
        )
        assert result["day1_risk_score"] >= 0.60
        days_factor = next(
            f for f in result["top_factors"] if f["feature"] == "days_until_start"
        )
        assert "passed 1 day(s) ago" in days_factor["detail"]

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

    def test_validation_rejects_non_mapping(self) -> None:
        with pytest.raises(TypeError):
            predict_day1_delay_risk(["not", "a", "dict"])  # type: ignore[arg-type]

    def test_validation_rejects_missing_keys(self) -> None:
        with pytest.raises(ValueError, match="Missing required"):
            predict_day1_delay_risk({"days_until_start": 5, "is_remote": True})

    @pytest.mark.parametrize(
        "bad_patch",
        [
            {"pending_hardware_count": -1},
            {"sla_breached_count": -2},
            {"incomplete_it_tasks": -1},
            {"incomplete_hr_tasks": -1},
            {"pending_hardware_count": True},
            {"incomplete_it_tasks": 1.5},
            {"is_remote": "true"},
            {"is_remote": 2},
            {"days_until_start": math.nan},
            {"days_until_start": math.inf},
            {"days_until_start": False},
        ],
    )
    def test_validation_rejects_invalid_feature_values(self, bad_patch: dict) -> None:
        valid = {
            "days_until_start": 7,
            "is_remote": True,
            "pending_hardware_count": 1,
            "sla_breached_count": 0,
            "incomplete_it_tasks": 1,
            "incomplete_hr_tasks": 0,
        }
        valid.update(bad_patch)
        with pytest.raises(ValueError):
            predict_day1_delay_risk(valid)


class TestRecommendOnboardingKit:
    """Tests for categorical encoding + KNN peer-based kit recommender."""

    def test_recommends_backend_engineering_consensus_kit(self) -> None:
        profile = {
            "department": "Platform Engineering",
            "role_title": "Senior Backend Engineer",
            "seniority": "Senior",
            "is_remote": True,
        }
        items = recommend_onboarding_kit(profile, _sample_peer_history(), k=3)

        assert len(items) >= 3
        names = {item["item_name"] for item in items}
        assert 'MacBook Pro 16" M3 Max' in names
        assert "AWS Staging IAM Role" in names
        assert "github.com/talentflow/core-api" in names
        assert "Figma Enterprise Seat" not in names
        assert "Legacy Decommissioned Bucket" not in names

        for item in items:
            assert item["item_type"] in VALID_ITEM_TYPES
            assert item["privilege_level"] in VALID_PRIVILEGE_LEVELS
            assert all(
                isinstance(k_str, str) and isinstance(v_str, str)
                for k_str, v_str in item.items()
            )

    def test_recommends_design_kit_for_product_designer(self) -> None:
        profile = {
            "department": "Design Systems",
            "role_title": "Product Designer",
            "seniority": "Mid-Senior",
            "is_remote": True,
        }
        items = recommend_onboarding_kit(profile, _sample_peer_history(), k=2)
        names = {item["item_name"] for item in items}

        assert "Figma Enterprise Seat" in names
        assert 'MacBook Pro 14" M3 Pro' in names
        assert "AWS Staging IAM Role" not in names

    def test_handles_unseen_categories_without_error(self) -> None:
        profile = {
            "department": "AI Research",
            "role_title": "Applied Scientist",
            "seniority": "Principal",
            "is_remote": True,
        }
        items = recommend_onboarding_kit(profile, _sample_peer_history(), k=3)
        assert isinstance(items, list)

    def test_empty_peer_history_returns_empty_list(self) -> None:
        profile = {
            "department": "Platform Engineering",
            "role_title": "Senior Backend Engineer",
            "seniority": "Senior",
            "is_remote": True,
        }
        assert recommend_onboarding_kit(profile, []) == []

    def test_deduplicates_repeated_assets_within_single_peer(self) -> None:
        peers = [
            {
                "department": "Engineering",
                "role_title": "Backend Engineer",
                "seniority": "Mid",
                "is_remote": True,
                "assets": [
                    {"item_type": "HARDWARE", "item_name": "MacBook Pro"},
                    {"item_type": "HARDWARE", "item_name": "MacBook Pro"},
                ],
            },
            {
                "department": "Engineering",
                "role_title": "Backend Engineer",
                "seniority": "Mid",
                "is_remote": True,
                "assets": [
                    {"item_type": "SAAS_LICENSE", "item_name": "Slack"},
                ],
            },
        ]
        items = recommend_onboarding_kit(
            {
                "department": "Engineering",
                "role_title": "Backend Engineer",
                "seniority": "Mid",
                "is_remote": True,
            },
            peers,
            k=2,
        )
        names = [item["item_name"] for item in items]
        assert names.count("MacBook Pro") == 1
        assert "1/2 nearest peers" in next(
            i["reason"] for i in items if i["item_name"] == "MacBook Pro"
        )

    def test_validation_rejects_invalid_inputs(self) -> None:
        valid_profile = {
            "department": "Platform Engineering",
            "role_title": "Senior Backend Engineer",
            "seniority": "Senior",
            "is_remote": True,
        }

        with pytest.raises(TypeError):
            recommend_onboarding_kit("invalid", _sample_peer_history())  # type: ignore[arg-type]

        with pytest.raises(TypeError):
            recommend_onboarding_kit(valid_profile, "not-a-list")  # type: ignore[arg-type]

        with pytest.raises(ValueError, match="missing required"):
            recommend_onboarding_kit({"department": "Eng"}, _sample_peer_history())

        with pytest.raises(ValueError, match="non-empty string"):
            recommend_onboarding_kit(
                {**valid_profile, "role_title": "   "}, _sample_peer_history()
            )

        with pytest.raises(ValueError, match="positive integer"):
            recommend_onboarding_kit(valid_profile, _sample_peer_history(), k=0)

        with pytest.raises(ValueError, match="Invalid item_type"):
            recommend_onboarding_kit(
                valid_profile,
                [
                    {
                        **valid_profile,
                        "assets": [{"item_type": "UNKNOWN", "item_name": "Laptop"}],
                    }
                ],
            )

        with pytest.raises(ValueError, match="Invalid privilege_level"):
            recommend_onboarding_kit(
                valid_profile,
                [
                    {
                        **valid_profile,
                        "assets": [
                            {
                                "item_type": "HARDWARE",
                                "item_name": "Laptop",
                                "privilege_level": "SUPERUSER",
                            }
                        ],
                    }
                ],
            )
