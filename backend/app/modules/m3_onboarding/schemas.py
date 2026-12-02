"""Pydantic v2 schemas for Module 3 (AI New-Hire Readiness & Onboarding)."""

from datetime import date
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class ShapFeatureReason(BaseModel):
    """Individual SHAP feature attribution explaining Day-1 delay risk."""

    feature: str
    impact: float
    detail: str


class Day1RiskPredictionResponse(BaseModel):
    """XGBoost + SHAP Day-1 readiness risk prediction for an employee."""

    employee_id: UUID
    day1_risk_score: float = Field(ge=0.0, le=1.0)
    risk_tier: str
    top_factors: list[ShapFeatureReason] = Field(default_factory=list)


class RecommendedKitItem(BaseModel):
    """Single KNN peer-recommended hardware, SaaS, IAM, or repo item."""

    item_type: str
    item_name: str
    privilege_level: str
    reason: str


class HardwareAccessKitRecommendation(BaseModel):
    """KNN peer-matched IT hardware, SaaS license, and IAM provisioning kit."""

    employee_id: UUID
    peer_cluster: str
    peer_count: int = 0
    recommended_items: list[RecommendedKitItem] = Field(default_factory=list)


class ProvisionKitItemRequest(BaseModel):
    """Asset or access item to provision for an onboarding employee."""

    item_type: Literal["HARDWARE", "SAAS_LICENSE", "CLOUD_IAM", "REPO_ACCESS"]
    item_name: str = Field(min_length=2, max_length=200)
    privilege_level: Literal["STANDARD", "ADMIN"] = "STANDARD"


class ProvisionKitRequest(BaseModel):
    """Batch request to provision recommended kit items."""

    items: list[ProvisionKitItemRequest] = Field(min_length=1)


class OnboardingTaskResponse(BaseModel):
    """Onboarding checklist task tied to an employee."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    employee_id: UUID
    owner_team: str
    title: str
    status: str
    due_date: date
    sla_breached: bool


class OnboardingTaskUpdateRequest(BaseModel):
    """Payload to update an onboarding task's completion status."""

    status: Literal["PENDING", "IN_PROGRESS", "COMPLETED"]


class AssetAndAccessResponse(BaseModel):
    """Hardware, SaaS, cloud IAM, or repo item linked to an employee."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    employee_id: UUID
    item_type: str
    item_name: str
    privilege_level: str
    status: str


class AssetStatusUpdateRequest(BaseModel):
    """Payload to update an asset provisioning status."""

    status: Literal["REQUESTED", "PROVISIONED", "REVOKED"]


class EmployeeOnboardingDetailResponse(BaseModel):
    """Full onboarding view of an employee with tasks, assets, and SHAP reasons."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    candidate_id: UUID | None
    employee_code: str
    name: str
    email: str
    department: str
    role_title: str
    seniority: str
    is_remote: bool
    start_date: date
    exit_date: date | None
    lifecycle_stage: str
    day1_risk_score: float
    day1_shap_reasons: dict[str, Any]
    onboarding_tasks: list[OnboardingTaskResponse] = Field(default_factory=list)
    assets_and_access: list[AssetAndAccessResponse] = Field(default_factory=list)
