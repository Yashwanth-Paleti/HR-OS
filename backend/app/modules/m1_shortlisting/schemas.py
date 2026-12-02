"""Pydantic v2 schemas for Module 1 (AI Talent Shortlisting & ATS)."""

from uuid import UUID

from pydantic import BaseModel, Field


class MatchExplanationSchema(BaseModel):
    """Explainable skill-gap and semantic similarity breakdown."""

    matched_skills: list[str] = Field(default_factory=list)
    missing_skills: list[str] = Field(default_factory=list)
    rationale: str = ""


class ShortlistCandidateRequest(BaseModel):
    """Input payload for parsing a resume and scoring it against a Job JD."""

    job_id: UUID
    name: str
    email: str
    resume_text: str


class ShortlistCandidateResponse(BaseModel):
    """Ranked candidate response with cosine match score and skill-gap rationale."""

    candidate_id: UUID
    job_id: UUID
    match_score: float = Field(ge=0.0, le=1.0)
    parsed_skills: list[str]
    match_explanation: MatchExplanationSchema
