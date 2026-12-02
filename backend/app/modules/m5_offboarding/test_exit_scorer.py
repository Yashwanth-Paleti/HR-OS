"""Unit tests for Module 5 zero-leakage exit risk scorer."""

from datetime import date, timedelta

from app.modules.m5_offboarding.exit_scorer import score_exit_risk


def test_critical_exit_risk_with_unrevoked_admin_and_imminent_exit() -> None:
    res = score_exit_risk(
        {
            "seniority": "Principal",
            "is_remote": True,
            "exit_date": date.today() + timedelta(days=2),
        },
        [
            {
                "item_type": "CLOUD_IAM",
                "item_name": "AWS Production Root",
                "privilege_level": "ADMIN",
                "status": "PROVISIONED",
            },
            {
                "item_type": "REPO_ACCESS",
                "item_name": "infra-terraform",
                "privilege_level": "ADMIN",
                "status": "PROVISIONED",
            },
        ],
    )
    assert res["risk_tier"] == "CRITICAL"
    assert res["admin_unrevoked_count"] == 2
    assert res["exit_risk_score"] >= 0.8


def test_low_exit_risk_when_all_assets_revoked() -> None:
    res = score_exit_risk(
        {
            "seniority": "Senior",
            "is_remote": True,
            "exit_date": date.today() + timedelta(days=2),
        },
        [
            {
                "item_type": "CLOUD_IAM",
                "item_name": "AWS Production Root",
                "privilege_level": "ADMIN",
                "status": "REVOKED",
            }
        ],
    )
    assert res["risk_tier"] == "LOW"
    assert res["unrevoked_count"] == 0
    assert "Zero-leakage verified" in res["reasons"][0]
