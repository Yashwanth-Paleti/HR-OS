"""Pydantic v2 schemas for Module 4 (Employee Policy & Document Copilot)."""

from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class PolicyChunkCreateRequest(BaseModel):
    """Payload to ingest a new policy clause into the RAG knowledge base."""

    doc_title: str = Field(min_length=2, max_length=200)
    category: Literal["LEAVE", "PAYROLL", "IT_SECURITY", "EXPENSES"]
    chunk_text: str = Field(min_length=15)


class PolicyChunkResponse(BaseModel):
    """Policy knowledge base entry returned to the Copilot UI."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    doc_title: str
    category: str
    chunk_text: str


class PolicyCitation(BaseModel):
    """Retrieved policy chunk citation backing a copilot answer."""

    chunk_id: UUID
    doc_title: str
    category: str
    excerpt: str
    hybrid_score: float
    bm25_rank: int | None = None
    semantic_rank: int | None = None
    bm25_score: float = 0.0
    semantic_score: float = 0.0


class CopilotQueryRequest(BaseModel):
    """Employee natural-language policy question."""

    question: str = Field(min_length=3)
    top_k: int = Field(default=3, ge=1, le=10)


class CopilotQueryResponse(BaseModel):
    """Grounded policy answer with hybrid BM25 + pgvector citations."""

    answer: str
    citations: list[PolicyCitation] = Field(default_factory=list)


class CopilotEmployeeOption(BaseModel):
    """Lightweight employee profile for automated HR letter generation."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    employee_code: str
    name: str
    role_title: str
    department: str
    lifecycle_stage: str


class LetterGenerationRequest(BaseModel):
    """Input payload for LangGraph automated HR letter generation."""

    employee_id: UUID
    letter_type: Literal[
        "EMPLOYMENT_VERIFICATION", "WFH_ALLOWANCE", "VISA_SUPPORT"
    ] = "EMPLOYMENT_VERIFICATION"
    purpose: str = Field(default="Bank / Rental Verification", min_length=3)
    destination_country: str | None = None


class LetterGenerationResponse(BaseModel):
    """Generated HR letter with LangGraph compliance & workflow trace."""

    employee_id: UUID
    employee_name: str
    letter_title: str
    letter_body: str
    compliance_status: str
    compliance_passed: bool
    graph_trace: list[str] = Field(default_factory=list)
    requested_information: list[str] = Field(default_factory=list)
