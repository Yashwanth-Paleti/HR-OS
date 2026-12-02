"""Database query and mutation service stubs for Module 4 (M4)."""

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.models import PolicyDocumentChunk


class CopilotService:
    """Service layer querying shared PolicyDocumentChunk and Employee tables."""

    @staticmethod
    async def list_policy_chunks(
        db: AsyncSession, category: str | None = None
    ) -> list[PolicyDocumentChunk]:
        """Fetch policy chunks optionally filtered by PolicyCategory."""
        stmt = select(PolicyDocumentChunk)
        if category:
            stmt = stmt.where(PolicyDocumentChunk.category == category)
        result = await db.execute(stmt)
        return list(result.scalars().all())
