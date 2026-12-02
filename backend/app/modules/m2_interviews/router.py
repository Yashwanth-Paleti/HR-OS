"""FastAPI router for Module 2: Smart Interview-to-Offer Manager."""

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.modules.m2_interviews.schemas import (
    AcceptOfferRequest,
    AcceptOfferResponse,
    CandidateInterviewBundleResponse,
    ConsensusSummaryResponse,
    ScorecardCreateRequest,
    ScorecardResponse,
)
from app.modules.m2_interviews.service import InterviewService

router = APIRouter(tags=["M2 - Interviews & Offers"])


@router.get("/ping")
async def ping() -> dict[str, str]:
    """Health and module readiness probe for Module 2."""
    return {"module": "m2_interviews", "status": "ready"}


@router.get("/candidates", response_model=list[CandidateInterviewBundleResponse])
async def list_interview_candidates(
    db: AsyncSession = Depends(get_db),
) -> list[CandidateInterviewBundleResponse]:
    """List screened, interviewing, offered, and hired candidates with panel consensus."""
    return await InterviewService.list_interview_candidates(db)


@router.post(
    "/scorecards",
    response_model=ScorecardResponse,
    status_code=status.HTTP_201_CREATED,
)
async def submit_scorecard(
    payload: ScorecardCreateRequest, db: AsyncSession = Depends(get_db)
) -> ScorecardResponse:
    """Submit a panel interview rubric scorecard with AI alignment flagging."""
    candidate = await InterviewService.get_candidate(db, payload.candidate_id)
    if candidate is None:
        raise HTTPException(status_code=404, detail="Candidate not found.")
    sc = await InterviewService.create_scorecard(db, candidate, payload)
    return ScorecardResponse.model_validate(sc)


@router.get(
    "/candidates/{candidate_id}/consensus",
    response_model=ConsensusSummaryResponse,
)
async def get_candidate_consensus(
    candidate_id: UUID, db: AsyncSession = Depends(get_db)
) -> ConsensusSummaryResponse:
    """Compute live panel rubric consensus and divergence flags for a candidate."""
    candidate = await InterviewService.get_candidate(db, candidate_id)
    if candidate is None:
        raise HTTPException(status_code=404, detail="Candidate not found.")
    return InterviewService._build_consensus_response(
        candidate.id, list(candidate.scorecards)
    )


@router.post("/candidates/{candidate_id}/extend-offer")
async def extend_offer(
    candidate_id: UUID, db: AsyncSession = Depends(get_db)
) -> dict[str, str]:
    """Advance an interviewing candidate into OFFERED stage."""
    candidate = await InterviewService.get_candidate(db, candidate_id)
    if candidate is None:
        raise HTTPException(status_code=404, detail="Candidate not found.")
    updated = await InterviewService.extend_offer(db, candidate)
    return {"candidate_id": str(updated.id), "stage": updated.stage}


@router.post(
    "/accept-offer",
    response_model=AcceptOfferResponse,
    status_code=status.HTTP_201_CREATED,
)
async def accept_offer(
    payload: AcceptOfferRequest, db: AsyncSession = Depends(get_db)
) -> AcceptOfferResponse:
    """1-click Candidate OFFERED -> Employee PREBOARDING conversion."""
    candidate = await InterviewService.get_candidate(db, payload.candidate_id)
    if candidate is None:
        raise HTTPException(status_code=404, detail="Candidate not found.")
    return await InterviewService.accept_offer_and_create_employee(
        db, candidate, payload
    )
