"""Pydantic v2 schemas for Module 4 (Employee Policy & Document Copilot)."""

from uuid import UUID

from pydantic import BaseModel, Field


class PolicyCitation(BaseModel):
    """Retrieved policy chunk citation backing a copilot answer."""

    chunk_id: UUID
    doc_title: str
    category: str
    excerpt: str
    hybrid_score: float


class CopilotQueryRequest(BaseModel):
    """Employee natural-language policy question."""

    question: str
    employee_id: UUID | None = None
    top_k: int = Field(default=3, ge=1, le=10)


class CopilotQueryResponse(BaseModel):
    """Grounded policy answer with hybrid BM25 + pgvector citations."""

    answer: str
    citations: list[PolicyCitation] = Field(default_factory=list)


class LetterGenerationRequest(BaseModel):
    """Input payload for LangGraph automated HR letter generation."""

    employee_id: UUID
    letter_type: str  # e.g. EMPLOYMENT_VERIFICATION, WFH_ALLOWANCE, VISA_SUPPORT
    purpose: str
