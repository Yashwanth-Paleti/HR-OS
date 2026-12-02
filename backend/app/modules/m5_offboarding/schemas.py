"""Pydantic v2 schemas for Module 5 (Governance & Zero-Leakage Offboarding)."""

from datetime import date
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class RevocationItemResponse(BaseModel):
    """Asset or privileged access entry tracked during offboarding."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    employee_id: UUID
    item_type: str
    item_name: str
    privilege_level: str
    status: str


class ExitRiskAssessmentResponse(BaseModel):
    """Continuity and security exit risk score with human-readable reasons."""

    employee_id: UUID
    exit_risk_score: float = Field(ge=0.0, le=1.0)
    risk_tier: str
    reasons: list[str] = Field(default_factory=list)
    unrevoked_count: int
    admin_unrevoked_count: int


class InitiateOffboardingRequest(BaseModel):
    """Payload to move an ACTIVE employee into OFFBOARDING."""

    exit_date: date


class OffboardingEmployeeBundleResponse(BaseModel):
    """Employee offboarding overview with prioritized assets and exit risk."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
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
    exit_risk_score: float
    exit_risk_reasons: dict[str, Any]
    assets_and_access: list[RevocationItemResponse] = Field(default_factory=list)
