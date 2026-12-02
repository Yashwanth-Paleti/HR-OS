"""AI Engine for Module 4: Hybrid BM25 + all-MiniLM-L6-v2 RRF RAG & LangGraph Letters."""

from __future__ import annotations

import re
from datetime import date
from functools import lru_cache
from typing import Any, TypedDict

import numpy as np
from langgraph.graph import END, StateGraph
from rank_bm25 import BM25Okapi
from sentence_transformers import SentenceTransformer

from app.core.config import settings


@lru_cache(maxsize=1)
def _get_embedding_model() -> SentenceTransformer:
    """Lazily load and cache the local 384-dim all-MiniLM-L6-v2 embedding model."""
    return SentenceTransformer(settings.EMBEDDING_MODEL_NAME)


def embed_policy_text(text: str) -> list[float]:
    """Generate a unit-normalized 384-dim embedding for a policy chunk or query."""
    cleaned = text.strip() or "empty"
    vector = _get_embedding_model().encode(cleaned, normalize_embeddings=True)
    return [float(x) for x in vector.tolist()]


def _tokenize(text: str) -> list[str]:
    """Simple alphanumeric tokenizer for BM25 lexical matching."""
    return re.findall(r"[a-z0-9]+", text.lower())


def hybrid_policy_search(
    query: str, chunks: list[dict[str, Any]], top_k: int = 3
) -> list[dict[str, Any]]:
    """Run hybrid BM25 + all-MiniLM-L6-v2 dense cosine retrieval fused with RRF."""
    if not chunks or not query.strip():
        return []

    corpus_tokens = [
        _tokenize(
            f"{c.get('doc_title', '')} {c.get('category', '')} {c.get('chunk_text', '')}"
        )
        for c in chunks
    ]
    bm25 = BM25Okapi(corpus_tokens)
    query_tokens = _tokenize(query)
    bm25_scores = bm25.get_scores(query_tokens)

    query_vec = np.asarray(embed_policy_text(query), dtype=np.float32)

    dense_scores: list[float] = []
    for chunk in chunks:
        emb = chunk.get("embedding")
        if emb is not None and len(emb) == settings.EMBEDDING_DIM:
            vec = np.asarray(emb, dtype=np.float32)
            norm = float(np.linalg.norm(vec))
            if norm > 0:
                vec = vec / norm
        else:
            vec = np.asarray(
                embed_policy_text(str(chunk.get("chunk_text", ""))),
                dtype=np.float32,
            )
        dense_scores.append(float(np.dot(query_vec, vec)))

    bm25_order = sorted(
        range(len(chunks)), key=lambda i: bm25_scores[i], reverse=True
    )
    dense_order = sorted(
        range(len(chunks)), key=lambda i: dense_scores[i], reverse=True
    )

    bm25_rank = {idx: rank + 1 for rank, idx in enumerate(bm25_order)}
    dense_rank = {idx: rank + 1 for rank, idx in enumerate(dense_order)}

    rrf_k = 60.0
    fused: list[tuple[int, float]] = []
    for idx in range(len(chunks)):
        score = (1.0 / (rrf_k + bm25_rank[idx])) + (1.0 / (rrf_k + dense_rank[idx]))
        fused.append((idx, score))

    fused.sort(key=lambda item: item[1], reverse=True)

    results: list[dict[str, Any]] = []
    for idx, rrf_score in fused[:top_k]:
        c = chunks[idx]
        results.append(
            {
                "chunk_id": str(c["id"]),
                "doc_title": str(c["doc_title"]),
                "category": str(c["category"]),
                "excerpt": str(c["chunk_text"]),
                "hybrid_score": round(rrf_score, 5),
                "bm25_rank": bm25_rank[idx],
                "dense_rank": dense_rank[idx],
            }
        )
    return results


def synthesize_grounded_answer(
    question: str, citations: list[dict[str, Any]]
) -> str:
    """Synthesize a deterministic policy-grounded response with inline citations."""
    if not citations:
        return (
            "No matching policy clauses were found in the knowledge base. "
            "Contact People Operations for clarification."
        )

    lines = [
        f"Based on TalentFlow OS company policies for \"{question.strip()}\":",
        "",
    ]
    for idx, cite in enumerate(citations, start=1):
        lines.append(
            f"[{idx}] {cite['doc_title']} ({cite['category']}): {cite['excerpt']}"
        )
    return "\n".join(lines)


class LetterGraphState(TypedDict):
    """Typed state passed through the 4-node LangGraph letter workflow."""

    employee_context: dict[str, Any]
    letter_type: str
    purpose: str
    template_heading: str
    letter_body: str
    compliance_status: str
    graph_trace: list[str]


def _node_validate_context(state: LetterGraphState) -> dict[str, Any]:
    ctx = state["employee_context"]
    required = ("name", "employee_code", "role_title", "department", "start_date")
    missing = [k for k in required if not ctx.get(k)]
    if missing:
        raise ValueError(f"Missing employee context fields: {', '.join(missing)}")
    return {"graph_trace": [*state.get("graph_trace", []), "validate_context"]}


def _node_select_template(state: LetterGraphState) -> dict[str, Any]:
    headings = {
        "EMPLOYMENT_VERIFICATION": "Certificate of Employment Verification",
        "WFH_ALLOWANCE": "Remote Work & Home Office Stipend Authorization",
        "VISA_SUPPORT": "Employment Confirmation for Visa / Travel Support",
    }
    heading = headings.get(
        state["letter_type"].upper(),
        "Official Human Resources Confirmation Letter",
    )
    return {
        "template_heading": heading,
        "graph_trace": [*state["graph_trace"], "select_template"],
    }


def _node_draft_letter(state: LetterGraphState) -> dict[str, Any]:
    ctx = state["employee_context"]
    today_str = date.today().isoformat()
    work_mode = "Remote" if ctx.get("is_remote") else "Hybrid / On-site"
    ltype = state["letter_type"].upper()

    if ltype == "WFH_ALLOWANCE":
        specific_clause = (
            "Under the Remote Work & Home Office Stipend Policy, the employee is "
            "eligible for a one-time $1,200 ergonomic workstation reimbursement within "
            "90 days of start date and a $75/month internet stipend."
        )
    elif ltype == "VISA_SUPPORT":
        specific_clause = (
            f"This confirmation is issued to support the employee's stated purpose: "
            f"{state['purpose']}. TalentFlow OS confirms active sponsorship standing "
            f"and ongoing full-time employment."
        )
    else:
        specific_clause = (
            f"This letter verifies active employment in good standing for the stated "
            f"purpose: {state['purpose']}."
        )

    body = (
        f"Date: {today_str}\n"
        f"Subject: {state['template_heading']}\n\n"
        f"To Whom It May Concern,\n\n"
        f"This is to certify that {ctx['name']} (Employee ID: {ctx['employee_code']}) "
        f"is employed with TalentFlow OS as {ctx['role_title']} in the "
        f"{ctx['department']} department ({work_mode}), effective from {ctx['start_date']}.\n\n"
        f"{specific_clause}\n\n"
        f"Sincerely,\n"
        f"People Operations & Compliance\n"
        f"TalentFlow OS"
    )
    return {
        "letter_body": body,
        "graph_trace": [*state["graph_trace"], "draft_letter"],
    }


def _node_compliance_check(state: LetterGraphState) -> dict[str, Any]:
    ctx = state["employee_context"]
    body = state["letter_body"]
    has_identity = str(ctx["name"]) in body and str(ctx["employee_code"]) in body
    status = "VERIFIED" if has_identity else "NEEDS_REVIEW"
    return {
        "compliance_status": status,
        "graph_trace": [*state["graph_trace"], "compliance_check"],
    }


@lru_cache(maxsize=1)
def _build_letter_graph():
    workflow = StateGraph(LetterGraphState)
    workflow.add_node("validate_context", _node_validate_context)
    workflow.add_node("select_template", _node_select_template)
    workflow.add_node("draft_letter", _node_draft_letter)
    workflow.add_node("compliance_check", _node_compliance_check)

    workflow.set_entry_point("validate_context")
    workflow.add_edge("validate_context", "select_template")
    workflow.add_edge("select_template", "draft_letter")
    workflow.add_edge("draft_letter", "compliance_check")
    workflow.add_edge("compliance_check", END)
    return workflow.compile()


def run_letter_generation_graph(
    employee_context: dict[str, Any], letter_type: str, purpose: str
) -> dict[str, Any]:
    """Execute the 4-node LangGraph workflow to generate a verified HR letter."""
    graph = _build_letter_graph()
    result = graph.invoke(
        {
            "employee_context": employee_context,
            "letter_type": letter_type,
            "purpose": purpose.strip() or "General verification",
            "template_heading": "",
            "letter_body": "",
            "compliance_status": "PENDING",
            "graph_trace": [],
        }
    )
    return {
        "letter_title": result["template_heading"],
        "letter_body": result["letter_body"],
        "compliance_status": result["compliance_status"],
        "graph_trace": result["graph_trace"],
    }
