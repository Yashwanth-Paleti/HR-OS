"""Pydantic v2 schemas for Module 3 (AI New-Hire Readiness & Onboarding)."""

from uuid import UUID

from pydantic import BaseModel, Field


class ShapFeatureReason(BaseModel):
    """Individual SHAP feature attribution explaining Day-1 delay risk."""

    feature: str
    impact: float
    detail: str


class Day1RiskPredictionResponse(BaseModel):
    """XGBoost + SHAP Day-1 readiness risk prediction for a PREBOARDING employee."""

    employee_id: UUID
    day1_risk_score: float = Field(ge=0.0, le=1.0)
    risk_tier: str
    top_factors: list[ShapFeatureReason] = Field(default_factory=list)


class HardwareAccessKitRecommendation(BaseModel):
    """KNN peer-matched IT hardware, SaaS license, and IAM provisioning kit."""

    employee_id: UUID
    peer_cluster: str
    recommended_items: list[dict[str, str]] = Field(default_factory=list)
