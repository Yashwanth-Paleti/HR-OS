"""Database query and mutation service stubs for Module 2 (M2)."""

from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.models import Candidate, InterviewScorecard


class InterviewService:
    """Service layer managing InterviewScorecard and Candidate -> Employee transitions."""

    @staticmethod
    async def list_scorecards(
        db: AsyncSession, candidate_id: UUID
    ) -> list[InterviewScorecard]:
        """Return all panel scorecards for a candidate."""
        result = await db.execute(
            select(InterviewScorecard)
            .where(InterviewScorecard.candidate_id == candidate_id)
            .order_by(InterviewScorecard.created_at.asc())
        )
        return list(result.scalars().all())

    @staticmethod
    async def get_candidate(db: AsyncSession, candidate_id: UUID) -> Candidate | None:
        """Fetch a candidate record from the shared schema."""
        return await db.get(Candidate, candidate_id)
