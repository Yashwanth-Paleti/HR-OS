"""FastAPI router for Module 4: Employee Policy & Document Copilot."""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.modules.m4_copilot.schemas import (
    CopilotEmployeeOption,
    CopilotQueryRequest,
    CopilotQueryResponse,
    LetterGenerationRequest,
    LetterGenerationResponse,
    PolicyChunkCreateRequest,
    PolicyChunkResponse,
)
from app.modules.m4_copilot.service import CopilotService

router = APIRouter(tags=["M4 - Policy & Document Copilot"])


@router.get("/ping")
async def ping() -> dict[str, str]:
    """Health and module readiness probe for Module 4."""
    return {"module": "m4_copilot", "status": "ready"}


@router.get("/policies", response_model=list[PolicyChunkResponse])
async def list_policies(
    category: str | None = None, db: AsyncSession = Depends(get_db)
) -> list[PolicyChunkResponse]:
    """List policy knowledge base chunks."""
    chunks = await CopilotService.list_policy_chunks(db, category=category)
    return [PolicyChunkResponse.model_validate(c) for c in chunks]


@router.post(
    "/policies",
    response_model=PolicyChunkResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_policy(
    payload: PolicyChunkCreateRequest, db: AsyncSession = Depends(get_db)
) -> PolicyChunkResponse:
    """Ingest a new policy clause with local 384-dim all-MiniLM-L6-v2 embedding."""
    chunk = await CopilotService.create_policy_chunk(db, payload)
    return PolicyChunkResponse.model_validate(chunk)


@router.get("/employees", response_model=list[CopilotEmployeeOption])
async def list_copilot_employees(
    db: AsyncSession = Depends(get_db),
) -> list[CopilotEmployeeOption]:
    """List employees available for automated HR letter generation."""
    employees = await CopilotService.list_employees(db)
    return [CopilotEmployeeOption.model_validate(e) for e in employees]


@router.post("/ask", response_model=CopilotQueryResponse)
async def ask_copilot(
    payload: CopilotQueryRequest, db: AsyncSession = Depends(get_db)
) -> CopilotQueryResponse:
    """Answer employee HR/IT questions using hybrid BM25 + pgvector RRF search."""
    return await CopilotService.ask_policy_copilot(
        db, question=payload.question, top_k=payload.top_k
    )


@router.post("/generate-letter", response_model=LetterGenerationResponse)
async def generate_letter(
    payload: LetterGenerationRequest, db: AsyncSession = Depends(get_db)
) -> LetterGenerationResponse:
    """Run the 4-node LangGraph workflow to draft a verified HR letter."""
    res = await CopilotService.generate_employee_letter(
        db,
        employee_id=payload.employee_id,
        letter_type=payload.letter_type,
        purpose=payload.purpose,
        destination_country=payload.destination_country,
    )
    if res is None:
        raise HTTPException(status_code=404, detail="Employee not found.")
    return res
