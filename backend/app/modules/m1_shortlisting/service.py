"""Database query and mutation service stubs for Module 1 (M1)."""

from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.models import Candidate, Job


class ShortlistingService:
    """Service layer querying shared Job and Candidate tables."""

    @staticmethod
    async def list_jobs(db: AsyncSession) -> list[Job]:
        """Fetch all open and closed job requisitions."""
        result = await db.execute(select(Job).order_by(Job.created_at.desc()))
        return list(result.scalars().all())

    @staticmethod
    async def list_candidates_for_job(
        db: AsyncSession, job_id: UUID
    ) -> list[Candidate]:
        """Fetch ranked candidates for a job sorted by match_score descending."""
        result = await db.execute(
            select(Candidate)
            .where(Candidate.job_id == job_id)
            .order_by(Candidate.match_score.desc())
        )
        return list(result.scalars().all())
