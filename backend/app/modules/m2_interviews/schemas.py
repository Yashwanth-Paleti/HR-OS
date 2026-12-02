"""Pydantic v2 schemas for Module 2 (Smart Interview-to-Offer Manager)."""

from uuid import UUID

from pydantic import BaseModel, Field


class ScorecardCreateRequest(BaseModel):
    """Structured interview rubric submitted by a panelist."""

    candidate_id: UUID
    interviewer_name: str
    round_name: str
    technical_score: int = Field(ge=1, le=5)
    communication_score: int = Field(ge=1, le=5)
    culture_score: int = Field(ge=1, le=5)
    feedback_text: str


class ConsensusSummaryResponse(BaseModel):
    """Aggregated panel score and AI divergence/consensus diagnostic."""

    candidate_id: UUID
    avg_technical: float
    avg_communication: float
    avg_culture: float
    consensus_status: str
    flags: list[str] = Field(default_factory=list)


class AcceptOfferRequest(BaseModel):
    """Payload to convert an OFFERED candidate into a PREBOARDING Employee."""

    candidate_id: UUID
    is_remote: bool = True
    start_date: str
