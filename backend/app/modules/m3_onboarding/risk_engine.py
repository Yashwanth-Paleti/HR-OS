"""AI Engine for Module 3: XGBoost + SHAP Day-1 Risk & KNN Kit Recommender.

Algorithms implemented for M3 (AI New-Hire Readiness & Onboarding):
1. Day-1 Delay Risk Predictor (``xgboost`` + ``shap``):
   - Validates engineered preboarding features derived from ``Employee``,
     ``OnboardingTask``, and ``AssetAndAccess``.
   - Trains a deterministic ``XGBClassifier`` on synthetic preboarding records
     to predict ``day1_risk_score`` in ``[0.0, 1.0]`` with actionable risk tiers
     (``LOW``, ``MEDIUM``, ``HIGH``, ``CRITICAL``).
   - Uses ``shap.TreeExplainer`` to extract signed feature attributions for
     ``Employee.day1_shap_reasons``.
2. Peer-Based IT Kit Recommender (``scikit-learn`` ``NearestNeighbors`` / KNN):
   - Encodes ``(department, role_title, seniority, is_remote)`` with
     ``OneHotEncoder(handle_unknown="ignore")``.
   - Finds the k-nearest peers and returns consensus ``AssetAndAccess`` items
     (``HARDWARE``, ``SAAS_LICENSE``, ``CLOUD_IAM``, ``REPO_ACCESS``).
"""

from __future__ import annotations

import math
from collections import defaultdict
from collections.abc import Mapping, Sequence
from functools import lru_cache
from typing import Any

import numpy as np
import shap
from sklearn.neighbors import NearestNeighbors
from sklearn.preprocessing import OneHotEncoder
from xgboost import XGBClassifier

RISK_FEATURE_NAMES: tuple[str, ...] = (
    "days_until_start",
    "is_remote",
    "pending_hardware_count",
    "sla_breached_count",
    "incomplete_it_tasks",
    "incomplete_hr_tasks",
)

COUNT_FEATURE_NAMES: tuple[str, ...] = (
    "pending_hardware_count",
    "sla_breached_count",
    "incomplete_it_tasks",
    "incomplete_hr_tasks",
)

VALID_ITEM_TYPES: frozenset[str] = frozenset(
    {"HARDWARE", "SAAS_LICENSE", "CLOUD_IAM", "REPO_ACCESS"}
)
VALID_PRIVILEGE_LEVELS: frozenset[str] = frozenset({"STANDARD", "ADMIN"})
PROFILE_TEXT_FIELDS: tuple[str, ...] = ("department", "role_title", "seniority")


def _classify_risk_tier(risk_score: float) -> str:
    """Map a probability score in [0.0, 1.0] to a readiness risk tier."""
    if risk_score < 0.30:
        return "LOW"
    if risk_score < 0.60:
        return "MEDIUM"
    if risk_score < 0.85:
        return "HIGH"
    return "CRITICAL"


def _validate_bool_flag(value: Any, field_name: str) -> int:
    """Validate a boolean or 0/1 flag and return 0 or 1."""
    if isinstance(value, bool):
        return int(value)
    if isinstance(value, int) and value in (0, 1):
        return value
    raise ValueError(f"Field '{field_name}' must be a boolean (or 0/1 integer).")


def _validate_numeric_feature(
    value: Any, field_name: str, *, allow_negative: bool = False
) -> float:
    """Validate a finite numeric feature, rejecting booleans and NaN/Inf."""
    if isinstance(value, bool):
        raise ValueError(f"Field '{field_name}' must be numeric, not boolean.")
    if allow_negative:
        if not isinstance(value, (int, float)):
            raise ValueError(f"Field '{field_name}' must be an int or float.")
        numeric = float(value)
    else:
        if not isinstance(value, int):
            raise ValueError(f"Field '{field_name}' must be a non-negative integer.")
        numeric = float(value)

    if not math.isfinite(numeric):
        raise ValueError(f"Field '{field_name}' must be finite.")
    if not allow_negative and numeric < 0:
        raise ValueError(f"Field '{field_name}' must be non-negative.")
    return numeric


def _validate_employee_features(employee_features: Mapping[str, Any]) -> np.ndarray:
    """Validate and order Day-1 risk input features into a (1, 6) float array."""
    if not isinstance(employee_features, Mapping):
        raise TypeError("employee_features must be a dict or mapping.")

    missing = [name for name in RISK_FEATURE_NAMES if name not in employee_features]
    if missing:
        raise ValueError(
            f"Missing required employee_features key(s): {', '.join(missing)}"
        )

    days_until_start = _validate_numeric_feature(
        employee_features["days_until_start"],
        "days_until_start",
        allow_negative=True,
    )
    is_remote = float(_validate_bool_flag(employee_features["is_remote"], "is_remote"))
    counts = [
        _validate_numeric_feature(employee_features[name], name, allow_negative=False)
        for name in COUNT_FEATURE_NAMES
    ]

    ordered = [days_until_start, is_remote, *counts]
    return np.asarray([ordered], dtype=np.float64)


def _generate_synthetic_preboarding_data(
    n_samples: int = 1200, seed: int = 42
) -> tuple[np.ndarray, np.ndarray]:
    """Generate deterministic synthetic preboarding records and binary delay labels."""
    rng = np.random.default_rng(seed)

    days_until_start = rng.integers(-2, 46, size=n_samples)
    is_remote = rng.integers(0, 2, size=n_samples)
    pending_hardware_count = rng.choice([0, 1, 2, 3], size=n_samples, p=[0.42, 0.35, 0.17, 0.06])
    sla_breached_count = rng.choice([0, 1, 2, 3, 4], size=n_samples, p=[0.55, 0.22, 0.13, 0.07, 0.03])
    incomplete_it_tasks = rng.choice([0, 1, 2, 3, 4, 5], size=n_samples, p=[0.30, 0.25, 0.20, 0.13, 0.08, 0.04])
    incomplete_hr_tasks = rng.choice([0, 1, 2, 3, 4], size=n_samples, p=[0.45, 0.28, 0.16, 0.08, 0.03])

    urgency = np.clip((10.0 - days_until_start) / 3.5, -2.5, 4.0)
    remote_hardware_interaction = is_remote * (pending_hardware_count > 0) * np.where(
        days_until_start <= 5, 1.5, 0.6
    )

    logits = (
        -2.3
        + 0.75 * urgency
        + 0.55 * is_remote
        + 0.95 * pending_hardware_count
        + 1.35 * sla_breached_count
        + 0.65 * incomplete_it_tasks
        + 0.45 * incomplete_hr_tasks
        + remote_hardware_interaction
    )
    probabilities = 1.0 / (1.0 + np.exp(-logits))
    labels = rng.binomial(1, probabilities).astype(np.int64)

    features = np.column_stack(
        [
            days_until_start,
            is_remote,
            pending_hardware_count,
            sla_breached_count,
            incomplete_it_tasks,
            incomplete_hr_tasks,
        ]
    ).astype(np.float64)
    return features, labels


@lru_cache(maxsize=1)
def _get_risk_model_and_explainer() -> tuple[XGBClassifier, shap.TreeExplainer]:
    """Train and cache the XGBoost classifier and SHAP TreeExplainer singleton."""
    x_train, y_train = _generate_synthetic_preboarding_data()
    model = XGBClassifier(
        n_estimators=90,
        max_depth=4,
        learning_rate=0.08,
        subsample=0.9,
        colsample_bytree=0.9,
        base_score=0.5,
        random_state=42,
        eval_metric="logloss",
    )
    model.fit(x_train, y_train)
    explainer = shap.TreeExplainer(model)
    return model, explainer


def _extract_positive_class_shap(raw_shap: Any) -> np.ndarray:
    """Normalize SHAP output across SHAP/XGBoost versions to a 1D vector."""
    if isinstance(raw_shap, list):
        arr = np.asarray(raw_shap[-1], dtype=np.float64)
    else:
        arr = np.asarray(raw_shap, dtype=np.float64)

    if arr.ndim == 3:
        return arr[0, :, -1]
    if arr.ndim == 2:
        return arr[0, :]
    if arr.ndim == 1:
        return arr
    raise ValueError(f"Unexpected SHAP array shape: {arr.shape}")


def _format_shap_detail(feature: str, value: float, impact: float) -> str:
    """Build a human-readable explanation string for one SHAP attribution."""
    int_val = int(round(value))
    direction = "increases" if impact > 0 else "reduces"

    if feature == "days_until_start":
        if int_val < 0:
            return (
                f"Start date passed {abs(int_val)} day(s) ago, which {direction} "
                "Day-1 delay risk."
            )
        return (
            f"Start date is {int_val} day(s) away, which {direction} "
            "Day-1 delay risk."
        )
    if feature == "is_remote":
        mode = "Remote" if int_val == 1 else "On-site"
        return f"{mode} onboarding setup {direction} Day-1 readiness risk."
    if feature == "pending_hardware_count":
        return (
            f"{int_val} hardware item(s) pending shipment/provisioning "
            f"({direction} risk)."
        )
    if feature == "sla_breached_count":
        return (
            f"{int_val} onboarding task(s) have breached SLA ({direction} risk)."
        )
    if feature == "incomplete_it_tasks":
        return f"{int_val} IT provisioning task(s) incomplete ({direction} risk)."
    if feature == "incomplete_hr_tasks":
        return f"{int_val} HR compliance task(s) incomplete ({direction} risk)."
    return f"{feature}={value:g} {direction} Day-1 delay risk."


def predict_day1_delay_risk(employee_features: dict[str, Any]) -> dict[str, Any]:
    """Compute XGBoost Day-1 delay probability, risk tier, and SHAP attributions."""
    feature_row = _validate_employee_features(employee_features)
    model, explainer = _get_risk_model_and_explainer()

    raw_prob = float(model.predict_proba(feature_row)[0, 1])
    risk_score = round(min(1.0, max(0.0, raw_prob)), 4)
    risk_tier = _classify_risk_tier(risk_score)

    shap_vector = _extract_positive_class_shap(explainer.shap_values(feature_row))

    factors = [
        {
            "feature": name,
            "impact": round(float(shap_val), 4),
            "detail": _format_shap_detail(
                name, float(feature_row[0, idx]), float(shap_val)
            ),
        }
        for idx, (name, shap_val) in enumerate(zip(RISK_FEATURE_NAMES, shap_vector))
    ]
    factors.sort(key=lambda item: abs(item["impact"]), reverse=True)

    return {
        "day1_risk_score": risk_score,
        "risk_tier": risk_tier,
        "top_factors": factors,
    }


def _validate_profile_dict(profile: Mapping[str, Any], label: str) -> tuple[str, str, str, str]:
    """Validate (department, role_title, seniority, is_remote) for KNN encoding."""
    if not isinstance(profile, Mapping):
        raise TypeError(f"{label} must be a dict or mapping.")

    missing = [
        field
        for field in (*PROFILE_TEXT_FIELDS, "is_remote")
        if field not in profile
    ]
    if missing:
        raise ValueError(
            f"{label} is missing required field(s): {', '.join(missing)}"
        )

    normalized: list[str] = []
    for field in PROFILE_TEXT_FIELDS:
        raw_val = profile[field]
        if not isinstance(raw_val, str) or not raw_val.strip():
            raise ValueError(f"{label}.{field} must be a non-empty string.")
        normalized.append(raw_val.strip().lower())

    remote_flag = _validate_bool_flag(profile["is_remote"], f"{label}.is_remote")
    normalized.append("remote" if remote_flag == 1 else "onsite")
    return (normalized[0], normalized[1], normalized[2], normalized[3])


def _extract_peer_assets(
    peer: Mapping[str, Any], peer_index: int
) -> list[tuple[str, str, str]]:
    """Validate and extract active asset tuples (item_type, item_name, privilege_level)."""
    if "assets" not in peer:
        raise ValueError(
            f"peer_history[{peer_index}] is missing required field 'assets'."
        )
    raw_assets = peer["assets"]
    if not isinstance(raw_assets, Sequence) or isinstance(raw_assets, (str, bytes)):
        raise ValueError(
            f"peer_history[{peer_index}].assets must be a list of asset dicts."
        )

    parsed: list[tuple[str, str, str]] = []
    for asset_idx, asset in enumerate(raw_assets):
        if not isinstance(asset, Mapping):
            raise ValueError(
                f"peer_history[{peer_index}].assets[{asset_idx}] must be a dict."
            )
        status = asset.get("status")
        if isinstance(status, str) and status.strip().upper() == "REVOKED":
            continue

        item_type = asset.get("item_type")
        if not isinstance(item_type, str) or item_type.strip().upper() not in VALID_ITEM_TYPES:
            raise ValueError(
                f"Invalid item_type in peer_history[{peer_index}].assets[{asset_idx}]: {item_type!r}"
            )
        norm_type = item_type.strip().upper()

        item_name = asset.get("item_name")
        if not isinstance(item_name, str) or not item_name.strip():
            raise ValueError(
                f"item_name must be a non-empty string in peer_history[{peer_index}].assets[{asset_idx}]."
            )
        norm_name = item_name.strip()

        raw_priv = asset.get("privilege_level", "STANDARD")
        if not isinstance(raw_priv, str) or raw_priv.strip().upper() not in VALID_PRIVILEGE_LEVELS:
            raise ValueError(
                f"Invalid privilege_level in peer_history[{peer_index}].assets[{asset_idx}]: {raw_priv!r}"
            )
        norm_priv = raw_priv.strip().upper()

        parsed.append((norm_type, norm_name, norm_priv))

    return parsed


def recommend_onboarding_kit(
    employee_profile: dict[str, Any],
    peer_history: list[dict[str, Any]],
    k: int = 5,
) -> list[dict[str, str]]:
    """Recommend hardware/access kit using OneHotEncoder + scikit-learn KNN."""
    target_tuple = _validate_profile_dict(employee_profile, "employee_profile")

    if not isinstance(peer_history, Sequence) or isinstance(peer_history, (str, bytes)):
        raise TypeError("peer_history must be a list of peer profile dicts.")
    if isinstance(k, bool) or not isinstance(k, int) or k < 1:
        raise ValueError("k must be a positive integer.")

    if not peer_history:
        return []

    peer_rows: list[tuple[str, str, str, str]] = []
    peer_assets: list[list[tuple[str, str, str]]] = []
    for idx, peer in enumerate(peer_history):
        peer_rows.append(_validate_profile_dict(peer, f"peer_history[{idx}]"))
        peer_assets.append(_extract_peer_assets(peer, idx))

    encoder = OneHotEncoder(handle_unknown="ignore", sparse_output=False)
    x_peers = encoder.fit_transform(peer_rows)
    x_target = encoder.transform([target_tuple])

    effective_k = min(k, len(peer_rows))
    knn = NearestNeighbors(n_neighbors=effective_k, metric="euclidean")
    knn.fit(x_peers)
    distances, indices = knn.kneighbors(x_target)

    counts: dict[tuple[str, str, str], int] = defaultdict(int)
    weighted_scores: dict[tuple[str, str, str], float] = defaultdict(float)

    for dist, peer_idx in zip(distances[0], indices[0]):
        weight = 1.0 / (1.0 + float(dist))
        # Deduplicate within a single peer so one peer cannot double-vote an item.
        for asset_key in set(peer_assets[int(peer_idx)]):
            counts[asset_key] += 1
            weighted_scores[asset_key] += weight

    min_consensus = max(1, math.ceil(effective_k / 2))
    consensus_items = [
        (asset_key, count, weighted_scores[asset_key])
        for asset_key, count in counts.items()
        if count >= min_consensus
    ]
    consensus_items.sort(
        key=lambda entry: (-entry[1], -entry[2], entry[0][0], entry[0][1], entry[0][2])
    )

    cluster_label = (
        f"{employee_profile['department'].strip()} / "
        f"{employee_profile['role_title'].strip()} / "
        f"{employee_profile['seniority'].strip()}"
    )
    return [
        {
            "item_type": item_type,
            "item_name": item_name,
            "privilege_level": privilege_level,
            "reason": (
                f"Matched by {count}/{effective_k} nearest peers for {cluster_label}"
            ),
        }
        for (item_type, item_name, privilege_level), count, _ in consensus_items
    ]
