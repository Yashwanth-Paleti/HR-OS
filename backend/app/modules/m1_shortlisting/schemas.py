"""Pydantic v2 schemas for Module 1 (AI Talent Shortlisting & ATS)."""

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class MatchExplanationSchema(BaseModel):
    """Explainable skill-gap and semantic similarity breakdown."""

    matched_skills: list[str] = Field(default_factory=list)
    missing_skills: list[str] = Field(default_factory=list)
    semantic_similarity: float | None = None
    skill_coverage: float | None = None
    rationale: str = ""


class JobCreateRequest(BaseModel):
    """Payload for creating a new open job requisition."""

    title: str = Field(min_length=2, max_length=200)
    department: str = Field(min_length=2, max_length=100)
    seniority: str = Field(min_length=2, max_length=64)
    description: str = Field(min_length=10)
    required_skills: list[str] = Field(default_factory=list)


class JobResponse(BaseModel):
    """Job requisition returned to the ATS UI."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    title: str
    department: str
    seniority: str
    description: str
    required_skills: list[str]
    status: str
    created_at: datetime
    candidate_count: int = 0


class ShortlistCandidateRequest(BaseModel):
    """JSON payload for scoring plain-text resumes against a Job JD."""

    job_id: UUID
    name: str = Field(min_length=2, max_length=150)
    email: str = Field(min_length=3, max_length=255)
    resume_text: str = Field(min_length=20)


class CandidateResponse(BaseModel):
    """Ranked candidate response with match score and explainable skill gaps."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    job_id: UUID
    name: str
    email: str
    resume_text: str
    parsed_skills: list[str]
    match_score: float = Field(ge=0.0, le=1.0)
    match_explanation: MatchExplanationSchema
    stage: str
    created_at: datetime


class CandidateStageUpdateRequest(BaseModel):
    """Payload to advance or reject a candidate within M1 screening."""

    stage: Literal["APPLIED", "SCREENED", "INTERVIEWING", "OFFERED", "REJECTED"]
