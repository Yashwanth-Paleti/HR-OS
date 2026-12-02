"""Database query and mutation service for Module 1 (AI Talent Shortlisting)."""

from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.models import Candidate, CandidateStage, Job, JobStatus
from app.modules.m1_shortlisting.matcher import compute_semantic_match, embed_text
from app.modules.m1_shortlisting.schemas import JobCreateRequest, JobResponse


class ShortlistingService:
    """Service layer querying shared Job and Candidate tables."""

    @staticmethod
    async def list_jobs(db: AsyncSession) -> list[JobResponse]:
        """Fetch all job requisitions with candidate pipeline counts."""
        stmt = (
            select(Job, func.count(Candidate.id).label("candidate_count"))
            .outerjoin(Candidate, Candidate.job_id == Job.id)
            .group_by(Job.id)
            .order_by(Job.created_at.desc())
        )
        rows = (await db.execute(stmt)).all()
        return [
            JobResponse(
                id=job.id,
                title=job.title,
                department=job.department,
                seniority=job.seniority,
                description=job.description,
                required_skills=list(job.required_skills or []),
                status=job.status,
                created_at=job.created_at,
                candidate_count=count or 0,
            )
            for job, count in rows
        ]

    @staticmethod
    async def get_job(db: AsyncSession, job_id: UUID) -> Job | None:
        """Fetch a single job requisition by ID."""
        return await db.get(Job, job_id)

    @staticmethod
    async def create_job(db: AsyncSession, payload: JobCreateRequest) -> JobResponse:
        """Create a new job requisition and compute its 384-dim JD embedding."""
        skills = [s.strip() for s in payload.required_skills if s.strip()]
        jd_source = f"{payload.title}\n{payload.description}\nSkills: {', '.join(skills)}"
        jd_emb = embed_text(jd_source)

        job = Job(
            title=payload.title.strip(),
            department=payload.department.strip(),
            seniority=payload.seniority.strip(),
            description=payload.description.strip(),
            required_skills=skills,
            jd_embedding=jd_emb,
            status=JobStatus.OPEN.value,
        )
        db.add(job)
        await db.commit()
        await db.refresh(job)
        return JobResponse(
            id=job.id,
            title=job.title,
            department=job.department,
            seniority=job.seniority,
            description=job.description,
            required_skills=list(job.required_skills or []),
            status=job.status,
            created_at=job.created_at,
            candidate_count=0,
        )

    @staticmethod
    async def list_candidates_for_job(
        db: AsyncSession, job_id: UUID
    ) -> list[Candidate]:
        """Fetch ranked candidates for a job sorted by match_score descending."""
        result = await db.execute(
            select(Candidate)
            .where(Candidate.job_id == job_id)
            .order_by(Candidate.match_score.desc(), Candidate.created_at.desc())
        )
        return list(result.scalars().all())

    @staticmethod
    async def shortlist_candidate(
        db: AsyncSession,
        job: Job,
        name: str,
        email: str,
        resume_text: str,
    ) -> Candidate:
        """Score a candidate's resume against a Job JD and persist to the graph."""
        # Recompute JD embedding cleanly from text so seeded stubs are never mismatched.
        match_result = compute_semantic_match(
            job_description=f"{job.title}\n{job.description}",
            required_skills=list(job.required_skills or []),
            resume_text=resume_text,
        )
        job.jd_embedding = match_result["jd_embedding"]

        score = match_result["match_score"]
        initial_stage = (
            CandidateStage.SCREENED.value
            if score >= 0.70
            else CandidateStage.APPLIED.value
        )

        candidate = Candidate(
            job_id=job.id,
            name=name.strip(),
            email=email.strip(),
            resume_text=resume_text.strip(),
            parsed_skills=match_result["parsed_skills"],
            resume_embedding=match_result["resume_embedding"],
            match_score=score,
            match_explanation=match_result["match_explanation"],
            stage=initial_stage,
        )
        db.add(candidate)
        await db.commit()
        await db.refresh(candidate)
        return candidate

    @staticmethod
    async def rescore_job_candidates(
        db: AsyncSession, job: Job
    ) -> list[Candidate]:
        """Recompute real all-MiniLM-L6-v2 embeddings and scores for all job applicants."""
        jd_source = (
            f"{job.title}\n{job.description}\n"
            f"Required skills: {', '.join(job.required_skills or [])}"
        )
        jd_emb = embed_text(jd_source)
        job.jd_embedding = jd_emb

        candidates = await ShortlistingService.list_candidates_for_job(db, job.id)
        for candidate in candidates:
            match_result = compute_semantic_match(
                job_description=f"{job.title}\n{job.description}",
                required_skills=list(job.required_skills or []),
                resume_text=candidate.resume_text,
                jd_embedding=jd_emb,
            )
            candidate.parsed_skills = match_result["parsed_skills"]
            candidate.resume_embedding = match_result["resume_embedding"]
            candidate.match_score = match_result["match_score"]
            candidate.match_explanation = match_result["match_explanation"]

        await db.commit()
        return await ShortlistingService.list_candidates_for_job(db, job.id)

    @staticmethod
    async def update_candidate_stage(
        db: AsyncSession, candidate_id: UUID, stage: str
    ) -> Candidate | None:
        """Update a candidate's recruiting pipeline stage."""
        candidate = await db.get(Candidate, candidate_id)
        if candidate is None:
            return None
        candidate.stage = stage
        await db.commit()
        await db.refresh(candidate)
        return candidate
