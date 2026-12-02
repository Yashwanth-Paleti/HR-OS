"""Pydantic v2 schemas for Module 5 (Governance & Zero-Leakage Offboarding)."""

from uuid import UUID

from pydantic import BaseModel, Field


class RevocationItemResponse(BaseModel):
    """Asset or privileged access entry requiring revocation before exit."""

    asset_id: UUID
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
    unrevoked_assets: list[RevocationItemResponse] = Field(default_factory=list)
