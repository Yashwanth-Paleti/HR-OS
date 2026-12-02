"""FastAPI router for Module 1: AI Talent Shortlisting & ATS."""

from uuid import UUID

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.modules.m1_shortlisting.matcher import parse_pdf_resume
from app.modules.m1_shortlisting.schemas import (
    CandidateResponse,
    CandidateStageUpdateRequest,
    JobCreateRequest,
    JobResponse,
    ShortlistCandidateRequest,
)
from app.modules.m1_shortlisting.service import ShortlistingService

router = APIRouter(tags=["M1 - Shortlisting & ATS"])


@router.get("/ping")
async def ping() -> dict[str, str]:
    """Health and module readiness probe for Module 1."""
    return {"module": "m1_shortlisting", "status": "ready"}


@router.get("/jobs", response_model=list[JobResponse])
async def list_jobs(db: AsyncSession = Depends(get_db)) -> list[JobResponse]:
    """List all job requisitions with applicant counts."""
    return await ShortlistingService.list_jobs(db)


@router.post("/jobs", response_model=JobResponse, status_code=status.HTTP_201_CREATED)
async def create_job(
    payload: JobCreateRequest, db: AsyncSession = Depends(get_db)
) -> JobResponse:
    """Create a new open job requisition and compute its 384-dim JD embedding."""
    return await ShortlistingService.create_job(db, payload)


@router.get("/jobs/{job_id}/candidates", response_model=list[CandidateResponse])
async def list_job_candidates(
    job_id: UUID, db: AsyncSession = Depends(get_db)
) -> list[CandidateResponse]:
    """List ranked candidates for a job sorted by semantic match score."""
    job = await ShortlistingService.get_job(db, job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="Job requisition not found.")
    candidates = await ShortlistingService.list_candidates_for_job(db, job_id)
    return [CandidateResponse.model_validate(c) for c in candidates]


@router.post("/jobs/{job_id}/rescore", response_model=list[CandidateResponse])
async def rescore_job_candidates(
    job_id: UUID, db: AsyncSession = Depends(get_db)
) -> list[CandidateResponse]:
    """Re-embed JD and all applicants with local all-MiniLM-L6-v2 and re-rank."""
    job = await ShortlistingService.get_job(db, job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="Job requisition not found.")
    candidates = await ShortlistingService.rescore_job_candidates(db, job)
    return [CandidateResponse.model_validate(c) for c in candidates]


@router.post(
    "/shortlist",
    response_model=CandidateResponse,
    status_code=status.HTTP_201_CREATED,
)
async def shortlist_candidate_upload(
    job_id: UUID = Form(...),
    name: str = Form(...),
    email: str = Form(...),
    resume_text: str | None = Form(default=None),
    resume_file: UploadFile | None = File(default=None),
    db: AsyncSession = Depends(get_db),
) -> CandidateResponse:
    """Parse an uploaded PDF resume (or raw text), match to Job JD, and persist."""
    job = await ShortlistingService.get_job(db, job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="Job requisition not found.")

    extracted_text = (resume_text or "").strip()
    if resume_file is not None and resume_file.filename:
        raw_bytes = await resume_file.read()
        try:
            extracted_text = parse_pdf_resume(raw_bytes)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    if len(extracted_text) < 20:
        raise HTTPException(
            status_code=400,
            detail="Provide a valid PDF resume file or at least 20 characters of resume text.",
        )

    candidate = await ShortlistingService.shortlist_candidate(
        db=db,
        job=job,
        name=name,
        email=email,
        resume_text=extracted_text,
    )
    return CandidateResponse.model_validate(candidate)


@router.post(
    "/shortlist/text",
    response_model=CandidateResponse,
    status_code=status.HTTP_201_CREATED,
)
async def shortlist_candidate_json(
    payload: ShortlistCandidateRequest, db: AsyncSession = Depends(get_db)
) -> CandidateResponse:
    """JSON endpoint to score plain-text resume content against a Job JD."""
    job = await ShortlistingService.get_job(db, payload.job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="Job requisition not found.")

    candidate = await ShortlistingService.shortlist_candidate(
        db=db,
        job=job,
        name=payload.name,
        email=payload.email,
        resume_text=payload.resume_text,
    )
    return CandidateResponse.model_validate(candidate)


@router.patch(
    "/candidates/{candidate_id}/stage", response_model=CandidateResponse
)
async def update_candidate_stage(
    candidate_id: UUID,
    payload: CandidateStageUpdateRequest,
    db: AsyncSession = Depends(get_db),
) -> CandidateResponse:
    """Advance or reject a candidate within the Module 1 recruiting funnel."""
    candidate = await ShortlistingService.update_candidate_stage(
        db, candidate_id, payload.stage
    )
    if candidate is None:
        raise HTTPException(status_code=404, detail="Candidate not found.")
    return CandidateResponse.model_validate(candidate)
