"""Pydantic v2 schemas for Module 2 (Smart Interview-to-Offer Manager)."""

from datetime import date, datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class ScorecardCreateRequest(BaseModel):
    """Structured interview rubric submitted by a panelist."""

    candidate_id: UUID
    interviewer_name: str = Field(min_length=2, max_length=150)
    round_name: str = Field(min_length=2, max_length=100)
    technical_score: int = Field(ge=1, le=5)
    communication_score: int = Field(ge=1, le=5)
    culture_score: int = Field(ge=1, le=5)
    feedback_text: str = Field(min_length=5)


class ScorecardResponse(BaseModel):
    """Persisted interview scorecard with optional AI consensus flag."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    candidate_id: UUID
    interviewer_name: str
    round_name: str
    technical_score: int
    communication_score: int
    culture_score: int
    feedback_text: str
    ai_flag: str | None
    created_at: datetime


class ConsensusSummaryResponse(BaseModel):
    """Aggregated panel score and AI divergence/consensus diagnostic."""

    candidate_id: UUID
    scorecard_count: int
    avg_technical: float
    avg_communication: float
    avg_culture: float
    overall_avg: float
    consensus_status: str
    flags: list[str] = Field(default_factory=list)
    reasons: list[str] = Field(default_factory=list)


class CandidateInterviewBundleResponse(BaseModel):
    """Candidate interview status paired with scorecards and AI consensus."""

    id: UUID
    job_id: UUID
    job_title: str
    department: str
    seniority: str
    name: str
    email: str
    match_score: float
    stage: str
    scorecards: list[ScorecardResponse] = Field(default_factory=list)
    consensus: ConsensusSummaryResponse


class AcceptOfferRequest(BaseModel):
    """Payload to convert an OFFERED/INTERVIEWING candidate into a PREBOARDING Employee."""

    candidate_id: UUID
    is_remote: bool = True
    start_date: date


class AcceptOfferResponse(BaseModel):
    """Result of the atomic Candidate -> Employee transition."""

    candidate_id: UUID
    candidate_stage: str
    employee_id: UUID
    employee_code: str
    employee_name: str
    lifecycle_stage: str
    created_tasks_count: int
    day1_risk_score: float
