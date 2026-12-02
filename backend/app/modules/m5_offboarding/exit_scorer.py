"""AI Engine for Module 5: Reverse-Provisioning & Continuity/Security Exit Scorer."""

from __future__ import annotations

from datetime import date
from typing import Any


def _classify_exit_tier(score: float) -> str:
    if score >= 0.80:
        return "CRITICAL"
    if score >= 0.55:
        return "HIGH"
    if score >= 0.25:
        return "MEDIUM"
    return "LOW"


def score_exit_risk(
    employee_record: dict[str, Any], active_assets: list[dict[str, Any]]
) -> dict[str, Any]:
    """Calculate security + continuity exit risk and structured human-readable reasons."""
    unrevoked = [
        a for a in active_assets if str(a.get("status", "")).upper() != "REVOKED"
    ]
    admin_items = [
        a for a in unrevoked if str(a.get("privilege_level", "")).upper() == "ADMIN"
    ]
    hardware_items = [
        a for a in unrevoked if str(a.get("item_type", "")).upper() == "HARDWARE"
    ]
    standard_access = [
        a
        for a in unrevoked
        if str(a.get("privilege_level", "")).upper() != "ADMIN"
        and str(a.get("item_type", "")).upper() != "HARDWARE"
    ]

    score = 0.0
    reasons: list[str] = []

    if admin_items:
        admin_names = ", ".join(str(a.get("item_name", "Admin Access")) for a in admin_items)
        score += min(0.75, 0.35 * len(admin_items))
        reasons.append(
            f"{len(admin_items)} unrevoked ADMIN privilege(s) remaining ({admin_names})."
        )

    if standard_access:
        score += min(0.20, 0.08 * len(standard_access))
        reasons.append(
            f"{len(standard_access)} STANDARD SaaS/IAM/repo access item(s) still active."
        )

    if hardware_items:
        hw_weight = 0.18 if employee_record.get("is_remote") else 0.10
        score += min(0.25, hw_weight * len(hardware_items))
        mode = "Remote" if employee_record.get("is_remote") else "On-site"
        reasons.append(
            f"{mode} company hardware return pending ({len(hardware_items)} item(s))."
        )

    exit_date_raw = employee_record.get("exit_date")
    if exit_date_raw is not None:
        exit_dt = (
            exit_date_raw
            if isinstance(exit_date_raw, date)
            else date.fromisoformat(str(exit_date_raw))
        )
        days_left = (exit_dt - date.today()).days
        if days_left <= 0 and unrevoked:
            score += 0.20
            reasons.append(
                f"Exit date passed ({abs(days_left)} day(s) ago) with {len(unrevoked)} unrevoked item(s)."
            )
        elif days_left <= 7 and unrevoked:
            score += 0.10
            reasons.append(
                f"Exit date is in {days_left} day(s); immediate revocation required."
            )

    seniority = str(employee_record.get("seniority", "")).lower()
    if seniority in {"principal", "staff", "lead", "director"} and unrevoked:
        score += 0.08
        reasons.append(
            f"{employee_record.get('seniority')} tenure carries elevated knowledge-continuity & infra blast radius."
        )

    if not unrevoked:
        score = 0.05
        reasons.append(
            "Zero-leakage verified: all hardware, SaaS, cloud IAM, and repo permissions are REVOKED."
        )

    final_score = round(min(1.0, max(0.0, score)), 4)
    return {
        "exit_risk_score": final_score,
        "risk_tier": _classify_exit_tier(final_score),
        "reasons": reasons,
        "unrevoked_count": len(unrevoked),
        "admin_unrevoked_count": len(admin_items),
    }
