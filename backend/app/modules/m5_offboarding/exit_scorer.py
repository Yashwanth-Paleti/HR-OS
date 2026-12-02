"""Rule-based AI/Risk Engine for Module 5: Employee Exit Risk Intelligence.

Implements deterministic, explainable exit risk scoring for offboarding and
active employees across the unified ``Employee`` & ``AssetAndAccess`` graph:
1. Unrevoked ``ADMIN`` ``CLOUD_IAM`` permissions (highest security priority).
2. Unrevoked ``ADMIN`` ``REPO_ACCESS`` permissions (highest security priority).
3. Proximity to ``Employee.exit_date`` (overdue, imminent, near-term, scheduled).
4. Unreturned ``HARDWARE`` for remote employees (and offboarding onsite hardware).
5. Tenure (from ``Employee.start_date``) and ``Employee.seniority`` continuity risk.

Revoked assets (``status == "REVOKED"``) and unprovisioned requests
(``status == "REQUESTED"``) never contribute to active access or unreturned
hardware risk. No external APIs or fabricated employee attributes are used.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from datetime import date, datetime
from typing import Any

VALID_LIFECYCLE_STAGES: frozenset[str] = frozenset(
    {"PREBOARDING", "ACTIVE", "OFFBOARDING", "EXITED"}
)
EXITING_LIFECYCLE_STAGES: frozenset[str] = frozenset({"OFFBOARDING", "EXITED"})
VALID_ITEM_TYPES: frozenset[str] = frozenset(
    {"HARDWARE", "SAAS_LICENSE", "CLOUD_IAM", "REPO_ACCESS"}
)
VALID_PRIVILEGE_LEVELS: frozenset[str] = frozenset({"STANDARD", "ADMIN"})
VALID_ASSET_STATUSES: frozenset[str] = frozenset(
    {"REQUESTED", "PROVISIONED", "REVOKED"}
)

SENIORITY_WEIGHTS: tuple[tuple[tuple[str, ...], float], ...] = (
    (
        (
            "chief",
            "ceo",
            "cto",
            "cfo",
            "ciso",
            "vp",
            "vice president",
            "director",
            "head",
            "principal",
            "distinguished",
            "fellow",
        ),
        0.060,
    ),
    (("staff", "architect", "lead", "manager"), 0.048),
    (("mid-senior", "senior", "sr"), 0.035),
    (("mid", "intermediate"), 0.020),
    (("junior", "jr", "entry", "associate", "intern"), 0.010),
)
DEFAULT_SENIORITY_WEIGHT: float = 0.020
MAX_TENURE_WEIGHT: float = 0.060
FULL_TENURE_YEARS: float = 5.0


def _classify_risk_tier(risk_score: float) -> str:
    """Map a normalized risk score in [0.0, 1.0] to a governance risk tier."""
    if risk_score < 0.30:
        return "LOW"
    if risk_score < 0.60:
        return "MEDIUM"
    if risk_score < 0.85:
        return "HIGH"
    return "CRITICAL"


def _validate_bool_flag(value: Any, field_name: str) -> bool:
    """Validate a boolean (or 0/1 integer) flag without silent string coercion."""
    if isinstance(value, bool):
        return value
    if isinstance(value, int) and value in (0, 1):
        return bool(value)
    raise ValueError(f"Field '{field_name}' must be a boolean (or 0/1 integer).")


def _parse_date(value: Any, field_name: str, *, allow_none: bool = False) -> date | None:
    """Parse a date, datetime, or ISO YYYY-MM-DD string strictly."""
    if value is None:
        if allow_none:
            return None
        raise ValueError(f"Field '{field_name}' is required and cannot be None.")
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    if isinstance(value, str) and value.strip():
        try:
            return date.fromisoformat(value.strip())
        except ValueError as exc:
            raise ValueError(
                f"Field '{field_name}' must be a valid ISO date (YYYY-MM-DD)."
            ) from exc
    raise ValueError(
        f"Field '{field_name}' must be a date, datetime, or ISO YYYY-MM-DD string."
    )


def _validate_employee_record(employee_record: Mapping[str, Any]) -> dict[str, Any]:
    """Validate and normalize Employee fields needed for exit risk scoring."""
    if not isinstance(employee_record, Mapping):
        raise TypeError("employee_record must be a dict or mapping.")

    required_fields = ("start_date", "is_remote", "seniority")
    missing = [field for field in required_fields if field not in employee_record]
    if missing:
        raise ValueError(
            f"employee_record is missing required field(s): {', '.join(missing)}"
        )

    start_date = _parse_date(
        employee_record["start_date"], "employee_record.start_date", allow_none=False
    )
    assert start_date is not None

    exit_date = _parse_date(
        employee_record.get("exit_date"), "employee_record.exit_date", allow_none=True
    )
    if exit_date is not None and exit_date < start_date:
        raise ValueError("employee_record.exit_date cannot precede start_date.")

    raw_ref = employee_record.get("reference_date", employee_record.get("as_of_date"))
    ref_date = (
        _parse_date(raw_ref, "employee_record.reference_date", allow_none=False)
        if raw_ref is not None
        else date.today()
    )
    assert ref_date is not None

    is_remote = _validate_bool_flag(
        employee_record["is_remote"], "employee_record.is_remote"
    )

    raw_seniority = employee_record["seniority"]
    if not isinstance(raw_seniority, str) or not raw_seniority.strip():
        raise ValueError("employee_record.seniority must be a non-empty string.")
    seniority = raw_seniority.strip()

    raw_stage = employee_record.get("lifecycle_stage")
    if raw_stage is None:
        lifecycle_stage = "OFFBOARDING" if exit_date is not None else "ACTIVE"
    else:
        if not isinstance(raw_stage, str) or not raw_stage.strip():
            raise ValueError(
                "employee_record.lifecycle_stage must be a non-empty string."
            )
        lifecycle_stage = raw_stage.strip().upper()
        if lifecycle_stage not in VALID_LIFECYCLE_STAGES:
            raise ValueError(
                f"Invalid lifecycle_stage {raw_stage!r}. Expected one of: "
                f"{', '.join(sorted(VALID_LIFECYCLE_STAGES))}."
            )

    return {
        "start_date": start_date,
        "exit_date": exit_date,
        "reference_date": ref_date,
        "is_remote": is_remote,
        "seniority": seniority,
        "lifecycle_stage": lifecycle_stage,
    }


def _validate_assets(active_assets: Sequence[Mapping[str, Any]]) -> list[dict[str, str]]:
    """Validate AssetAndAccess records and exclude non-active (REVOKED) entries."""
    if not isinstance(active_assets, Sequence) or isinstance(
        active_assets, (str, bytes)
    ):
        raise TypeError("active_assets must be a list of asset dicts.")

    provisioned_assets: list[dict[str, str]] = []
    for idx, asset in enumerate(active_assets):
        if not isinstance(asset, Mapping):
            raise TypeError(f"active_assets[{idx}] must be a dict or mapping.")

        raw_type = asset.get("item_type")
        if (
            not isinstance(raw_type, str)
            or raw_type.strip().upper() not in VALID_ITEM_TYPES
        ):
            raise ValueError(
                f"Invalid item_type in active_assets[{idx}]: {raw_type!r}"
            )
        item_type = raw_type.strip().upper()

        raw_name = asset.get("item_name")
        if not isinstance(raw_name, str) or not raw_name.strip():
            raise ValueError(
                f"active_assets[{idx}].item_name must be a non-empty string."
            )
        item_name = raw_name.strip()

        raw_priv = asset.get("privilege_level", "STANDARD")
        if (
            not isinstance(raw_priv, str)
            or raw_priv.strip().upper() not in VALID_PRIVILEGE_LEVELS
        ):
            raise ValueError(
                f"Invalid privilege_level in active_assets[{idx}]: {raw_priv!r}"
            )
        privilege_level = raw_priv.strip().upper()

        raw_status = asset.get("status", "PROVISIONED")
        if (
            not isinstance(raw_status, str)
            or raw_status.strip().upper() not in VALID_ASSET_STATUSES
        ):
            raise ValueError(
                f"Invalid status in active_assets[{idx}]: {raw_status!r}"
            )
        status = raw_status.strip().upper()

        # Revoked assets never contribute to active access or hardware risk.
        # Unprovisioned REQUESTED items also do not represent live access/held hardware.
        if status == "PROVISIONED":
            provisioned_assets.append(
                {
                    "item_type": item_type,
                    "item_name": item_name,
                    "privilege_level": privilege_level,
                    "status": status,
                }
            )

    return provisioned_assets


def _score_seniority(seniority: str) -> float:
    """Return a deterministic continuity weight in [0.01, 0.06] from seniority."""
    lowered = seniority.lower()
    tokens = set(lowered.replace("-", " ").replace("/", " ").split())
    for keywords, weight in SENIORITY_WEIGHTS:
        for keyword in keywords:
            if " " in keyword or "-" in keyword:
                if keyword in lowered:
                    return weight
            elif keyword in tokens:
                return weight
    return DEFAULT_SENIORITY_WEIGHT


def _score_exit_proximity(
    exit_date: date | None,
    ref_date: date,
    lifecycle_stage: str,
    *,
    has_admin_access: bool,
    has_any_provisioned: bool,
) -> tuple[float, float]:
    """Compute base exit-date proximity risk and admin urgency amplification."""
    if exit_date is None:
        if lifecycle_stage == "EXITED":
            base = 0.14 if has_any_provisioned else 0.02
            urgency = 0.08 if has_admin_access else 0.0
            return base, urgency
        if lifecycle_stage == "OFFBOARDING":
            base = 0.08 if has_any_provisioned else 0.02
            urgency = 0.03 if has_admin_access else 0.0
            return base, urgency
        return 0.0, 0.0

    days_until_exit = (exit_date - ref_date).days
    if days_until_exit < 0:
        base = 0.18
        urgency = 0.08 if has_admin_access else 0.0
    elif days_until_exit <= 1:
        base = 0.15
        urgency = 0.07 if has_admin_access else 0.0
    elif days_until_exit <= 3:
        base = 0.13
        urgency = 0.06 if has_admin_access else 0.0
    elif days_until_exit <= 7:
        base = 0.10
        urgency = 0.04 if has_admin_access else 0.0
    elif days_until_exit <= 14:
        base = 0.06
        urgency = 0.02 if has_admin_access else 0.0
    elif days_until_exit <= 30:
        base = 0.03
        urgency = 0.0
    else:
        base = 0.01
        urgency = 0.0

    return base, urgency


def _format_item_names(items: list[dict[str, str]]) -> str:
    """Format a concise comma-separated list of asset/access item names."""
    return ", ".join(item["item_name"] for item in items)


def score_exit_risk(
    employee_record: dict[str, Any], active_assets: list[dict[str, Any]]
) -> dict[str, Any]:
    """Evaluate security and continuity exit risk using deterministic rules.

    Parameters
    ----------
    employee_record:
        Dictionary matching ``Employee`` fields (``start_date``, ``is_remote``,
        ``seniority``, and optional ``exit_date``, ``lifecycle_stage``,
        ``reference_date``).
    active_assets:
        List of dictionaries matching ``AssetAndAccess`` fields (``item_type``,
        ``item_name``, ``privilege_level``, ``status``). Records with
        ``status == "REVOKED"`` are ignored.

    Returns
    -------
    dict[str, Any]
        Dictionary containing:
        - ``exit_risk_score``: normalized float in ``[0.0, 1.0]``
        - ``risk_tier``: ``"LOW"``, ``"MEDIUM"``, ``"HIGH"``, or ``"CRITICAL"``
        - ``reasons``: ordered list of human-readable risk explanations
        - ``recommendations``: prioritized list of actionable offboarding steps
    """
    employee = _validate_employee_record(employee_record)
    provisioned = _validate_assets(active_assets)

    exit_date: date | None = employee["exit_date"]
    ref_date: date = employee["reference_date"]
    start_date: date = employee["start_date"]
    is_remote: bool = employee["is_remote"]
    seniority: str = employee["seniority"]
    lifecycle_stage: str = employee["lifecycle_stage"]

    is_exiting = lifecycle_stage in EXITING_LIFECYCLE_STAGES or exit_date is not None
    days_until_exit = (exit_date - ref_date).days if exit_date is not None else None

    admin_iam = [
        item
        for item in provisioned
        if item["item_type"] == "CLOUD_IAM" and item["privilege_level"] == "ADMIN"
    ]
    admin_repo = [
        item
        for item in provisioned
        if item["item_type"] == "REPO_ACCESS" and item["privilege_level"] == "ADMIN"
    ]
    hardware_items = [item for item in provisioned if item["item_type"] == "HARDWARE"]
    standard_access = [
        item
        for item in provisioned
        if item["item_type"] != "HARDWARE" and item["privilege_level"] == "STANDARD"
    ]

    # 1 & 2. Highest priority: unrevoked ADMIN CLOUD_IAM and ADMIN REPO_ACCESS.
    admin_iam_score = (
        min(0.36, 0.30 + 0.03 * (len(admin_iam) - 1)) if admin_iam else 0.0
    )
    admin_repo_score = (
        min(0.31, 0.25 + 0.03 * (len(admin_repo) - 1)) if admin_repo else 0.0
    )

    # 3. Exit date proximity + admin urgency amplification.
    proximity_score, admin_urgency_score = _score_exit_proximity(
        exit_date,
        ref_date,
        lifecycle_stage,
        has_admin_access=bool(admin_iam or admin_repo),
        has_any_provisioned=bool(provisioned),
    )

    # 4. Unreturned hardware for remote employees (and offboarding onsite hardware).
    hardware_score = 0.0
    if hardware_items:
        if is_remote:
            base_hw = min(0.11, 0.09 + 0.01 * (len(hardware_items) - 1))
            hw_urgency = 0.0
            if lifecycle_stage == "EXITED" or (
                days_until_exit is not None and days_until_exit <= 7
            ):
                hw_urgency = 0.03
            elif days_until_exit is not None and days_until_exit <= 14:
                hw_urgency = 0.015
            hardware_score = base_hw + hw_urgency
        elif is_exiting:
            hardware_score = min(0.04, 0.03 + 0.01 * (len(hardware_items) - 1))

    # 5. Tenure and seniority continuity risk.
    tenure_end = (
        min(ref_date, exit_date)
        if exit_date is not None and ref_date > exit_date
        else ref_date
    )
    tenure_days = max(0, (tenure_end - start_date).days)
    tenure_years = tenure_days / 365.25
    tenure_score = min(MAX_TENURE_WEIGHT, MAX_TENURE_WEIGHT * (tenure_years / FULL_TENURE_YEARS))
    seniority_score = _score_seniority(seniority)
    raw_continuity = seniority_score + tenure_score
    continuity_score = raw_continuity if is_exiting else raw_continuity * 0.5

    # Baseline residual standard access risk during offboarding/exit.
    standard_access_score = (
        min(0.06, 0.025 + 0.015 * (len(standard_access) - 1))
        if (standard_access and is_exiting)
        else 0.0
    )

    total_score = (
        admin_iam_score
        + admin_repo_score
        + proximity_score
        + admin_urgency_score
        + hardware_score
        + continuity_score
        + standard_access_score
    )
    normalized_score = round(min(1.0, max(0.0, total_score)), 4)
    risk_tier = _classify_risk_tier(normalized_score)

    reasons: list[str] = []
    recommendations: list[str] = []

    if admin_iam:
        iam_names = _format_item_names(admin_iam)
        reasons.append(
            f"Holds {len(admin_iam)} unrevoked ADMIN CLOUD_IAM permission(s): {iam_names}."
        )
        recommendations.append(
            f"[P1] Immediately revoke ADMIN CLOUD_IAM access ({iam_names})."
        )

    if admin_repo:
        repo_names = _format_item_names(admin_repo)
        reasons.append(
            f"Holds {len(admin_repo)} unrevoked ADMIN REPO_ACCESS permission(s): {repo_names}."
        )
        recommendations.append(
            f"[P1] Immediately revoke ADMIN REPO_ACCESS permissions ({repo_names})."
        )

    if exit_date is not None and days_until_exit is not None:
        if days_until_exit < 0:
            reasons.append(
                f"Exit date ({exit_date.isoformat()}) passed {abs(days_until_exit)} day(s) ago."
            )
        elif days_until_exit == 0:
            reasons.append(
                f"Exit date ({exit_date.isoformat()}) is today (0 days remaining)."
            )
        else:
            reasons.append(
                f"Exit date ({exit_date.isoformat()}) is {days_until_exit} day(s) away."
            )
    elif lifecycle_stage in EXITING_LIFECYCLE_STAGES:
        reasons.append(
            f"Employee is in {lifecycle_stage} stage with no exit_date recorded."
        )
        recommendations.append(
            "[P2] Record and confirm the official exit_date to anchor revocation deadlines."
        )

    if standard_access and is_exiting:
        std_names = _format_item_names(standard_access)
        reasons.append(
            f"Retains {len(standard_access)} unrevoked STANDARD access item(s): {std_names}."
        )
        recommendations.append(
            f"[P2] Deprovision STANDARD access and SaaS licenses ({std_names}) upon exit."
        )

    if hardware_items:
        hw_names = _format_item_names(hardware_items)
        if is_remote:
            reasons.append(
                f"Remote employee has {len(hardware_items)} unreturned HARDWARE item(s): {hw_names}."
            )
            recommendations.append(
                f"[P3] Send prepaid return shipping label and track recovery for remote HARDWARE ({hw_names})."
            )
        elif is_exiting:
            reasons.append(
                f"Offboarding employee has {len(hardware_items)} unreturned HARDWARE item(s): {hw_names}."
            )
            recommendations.append(
                f"[P3] Collect and verify return of on-site HARDWARE ({hw_names})."
            )

    if is_exiting or raw_continuity >= 0.05:
        reasons.append(
            f"Continuity factor reflects {seniority} seniority and {tenure_days} day(s) "
            f"({tenure_years:.1f} year(s)) of tenure."
        )
    if is_exiting and raw_continuity >= 0.055:
        recommendations.append(
            f"[Continuity] Schedule knowledge transfer and documentation handoff for {seniority} "
            f"role ({tenure_years:.1f} year(s) tenure)."
        )

    if not reasons:
        reasons.append(
            "No unrevoked assets, privileged access, or imminent exit risks detected."
        )
    if not recommendations:
        recommendations.append(
            "No immediate offboarding actions required; maintain standard periodic access reviews."
        )

    return {
        "exit_risk_score": normalized_score,
        "risk_tier": risk_tier,
        "reasons": reasons,
        "recommendations": recommendations,
    }
