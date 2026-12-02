"""Database query and mutation service for Module 4 (Policy Copilot)."""

from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.models import Employee, PolicyDocumentChunk
from app.modules.m4_copilot.rag_engine import (
    get_embedding_model,
    hybrid_policy_search,
    run_letter_generation_graph,
)
from app.modules.m4_copilot.schemas import (
    CopilotQueryResponse,
    LetterGenerationResponse,
    PolicyChunkCreateRequest,
    PolicyCitation,
)


def _embed_text(text: str) -> list[float]:
    model = get_embedding_model()
    vec = model.encode(text.strip() or "empty", normalize_embeddings=True)
    return [float(x) for x in vec.tolist()]


def _synthesize_grounded_answer(
    question: str, ranked_chunks: list[dict[str, object]]
) -> str:
    if not ranked_chunks:
        return (
            "No matching policy clauses were found in the knowledge base. "
            "Contact People Operations for clarification."
        )
    lines = [
        f'Based on TalentFlow OS company policies for "{question.strip()}":',
        "",
    ]
    for idx, cite in enumerate(ranked_chunks, start=1):
        lines.append(
            f"[{idx}] {cite['doc_title']} ({cite['category']}): {cite['chunk_text']}"
        )
    return "\n".join(lines)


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
        emb = _embed_text(f"{payload.doc_title}\n{payload.chunk_text}")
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
        """Run Developer B's BM25 + all-MiniLM-L6-v2 RRF search over PolicyDocumentChunk."""
        chunks = await CopilotService.list_policy_chunks(db)
        if not chunks:
            return CopilotQueryResponse(
                answer=_synthesize_grounded_answer(question, []), citations=[]
            )

        # Compute/refresh real 384-dim embeddings cleanly so pgvector stays accurate.
        embedder = get_embedding_model()
        vectors = embedder.encode(
            [f"{c.doc_title}\n{c.chunk_text}" for c in chunks],
            normalize_embeddings=True,
        )
        chunk_dicts = []
        for chunk, vec in zip(chunks, vectors):
            emb_list = [float(x) for x in vec.tolist()]
            chunk.embedding = emb_list
            chunk_dicts.append(
                {
                    "id": str(chunk.id),
                    "doc_title": chunk.doc_title,
                    "category": chunk.category,
                    "chunk_text": chunk.chunk_text,
                    "embedding": emb_list,
                }
            )
        await db.commit()

        ranked = hybrid_policy_search(
            question,
            chunk_dicts,
            top_k=top_k,
            embedder=embedder,
            use_precomputed_embeddings=True,
        )

        citations = [
            PolicyCitation(
                chunk_id=UUID(item["chunk_id"]),
                doc_title=item["doc_title"],
                category=item["category"],
                excerpt=item["excerpt"],
                hybrid_score=item["hybrid_score"],
                bm25_rank=item.get("bm25_rank"),
                semantic_rank=item.get("semantic_rank"),
                bm25_score=float(item.get("bm25_score", 0.0)),
                semantic_score=float(item.get("semantic_score", 0.0)),
            )
            for item in ranked
        ]
        answer = _synthesize_grounded_answer(question, ranked)
        return CopilotQueryResponse(answer=answer, citations=citations)

    @staticmethod
    async def generate_employee_letter(
        db: AsyncSession,
        employee_id: UUID,
        letter_type: str,
        purpose: str,
        destination_country: str | None = None,
    ) -> LetterGenerationResponse | None:
        """Load Employee + PolicyDocumentChunks and run Developer B's LangGraph workflow."""
        employee = await db.get(Employee, employee_id)
        if employee is None:
            return None

        chunks = await CopilotService.list_policy_chunks(db)
        policy_dicts = [
            {
                "chunk_id": str(c.id),
                "doc_title": c.doc_title,
                "category": c.category,
                "chunk_text": c.chunk_text,
                "approved": True,
            }
            for c in chunks
        ]

        context: dict[str, object] = {
            "name": employee.name,
            "employee_code": employee.employee_code,
            "role_title": employee.role_title,
            "department": employee.department,
            "seniority": employee.seniority,
            "email": employee.email,
            "start_date": employee.start_date.isoformat(),
            "is_remote": bool(employee.is_remote),
            "lifecycle_stage": employee.lifecycle_stage,
        }
        if destination_country and destination_country.strip():
            context["destination_country"] = destination_country.strip()

        output = run_letter_generation_graph(
            context,
            letter_type,
            purpose,
            policy_chunks=policy_dicts if policy_dicts else None,
            embedder=get_embedding_model(),
        )

        letter_body = output["letter_text"] or output.get("draft_text", "")
        return LetterGenerationResponse(
            employee_id=employee.id,
            employee_name=employee.name,
            letter_title=output["template_title"] or letter_type,
            letter_body=letter_body,
            compliance_status=output["status"],
            compliance_passed=bool(output["compliance_passed"]),
            graph_trace=list(output.get("stage_history", [])),
            requested_information=list(output.get("requested_information", [])),
        )
