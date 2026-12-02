"""Database query and mutation service for Module 4 (Policy Copilot)."""

from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.models import Employee, PolicyDocumentChunk
from app.modules.m4_copilot.rag_engine import (
    embed_policy_text,
    hybrid_policy_search,
    run_letter_generation_graph,
    synthesize_grounded_answer,
)
from app.modules.m4_copilot.schemas import (
    CopilotQueryResponse,
    LetterGenerationResponse,
    PolicyChunkCreateRequest,
    PolicyCitation,
)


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

    @staticmethod
    async def create_policy_chunk(
        db: AsyncSession, payload: PolicyChunkCreateRequest
    ) -> PolicyDocumentChunk:
        """Ingest a new policy clause with real 384-dim all-MiniLM-L6-v2 vector."""
        emb = embed_policy_text(f"{payload.doc_title}\n{payload.chunk_text}")
        chunk = PolicyDocumentChunk(
            doc_title=payload.doc_title.strip(),
            category=payload.category,
            chunk_text=payload.chunk_text.strip(),
            embedding=emb,
        )
        db.add(chunk)
        await db.commit()
        await db.refresh(chunk)
        return chunk

    @staticmethod
    async def list_employees(db: AsyncSession) -> list[Employee]:
        """List employees eligible for HR verification/WFH/visa letters."""
        result = await db.execute(select(Employee).order_by(Employee.name.asc()))
        return list(result.scalars().all())

    @staticmethod
    async def ask_policy_copilot(
        db: AsyncSession, question: str, top_k: int = 3
    ) -> CopilotQueryResponse:
        """Run hybrid BM25 + all-MiniLM-L6-v2 retrieval over PolicyDocumentChunk."""
        chunks = await CopilotService.list_policy_chunks(db)
        chunk_dicts = [
            {
                "id": c.id,
                "doc_title": c.doc_title,
                "category": c.category,
                "chunk_text": c.chunk_text,
                # Re-embed cleanly in hybrid_policy_search if needed, or use stored real vectors.
                "embedding": None,
            }
            for c in chunks
        ]
        ranked = hybrid_policy_search(question, chunk_dicts, top_k=top_k)

        # Backfill real 384-dim vectors into pgvector so DB stays synchronized.
        for c in chunks:
            c.embedding = embed_policy_text(f"{c.doc_title}\n{c.chunk_text}")
        if chunks:
            await db.commit()

        citations = [
            PolicyCitation(
                chunk_id=UUID(item["chunk_id"]),
                doc_title=item["doc_title"],
                category=item["category"],
                excerpt=item["excerpt"],
                hybrid_score=item["hybrid_score"],
                bm25_rank=item["bm25_rank"],
                dense_rank=item["dense_rank"],
            )
            for item in ranked
        ]
        answer = synthesize_grounded_answer(question, ranked)
        return CopilotQueryResponse(answer=answer, citations=citations)

    @staticmethod
    async def generate_employee_letter(
        db: AsyncSession, employee_id: UUID, letter_type: str, purpose: str
    ) -> LetterGenerationResponse | None:
        """Load Employee record and run the LangGraph automated letter workflow."""
        employee = await db.get(Employee, employee_id)
        if employee is None:
            return None

        context = {
            "name": employee.name,
            "employee_code": employee.employee_code,
            "role_title": employee.role_title,
            "department": employee.department,
            "start_date": employee.start_date.isoformat(),
            "is_remote": bool(employee.is_remote),
            "lifecycle_stage": employee.lifecycle_stage,
        }
        output = run_letter_generation_graph(context, letter_type, purpose)
        return LetterGenerationResponse(
            employee_id=employee.id,
            employee_name=employee.name,
            **output,
        )
