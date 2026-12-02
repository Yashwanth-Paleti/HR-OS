"""AI Engine for Module 4: Hybrid BM25 + Sentence-Transformer RAG & LangGraph Letters.

Algorithms implemented for M4 (Employee Policy & Document Copilot):
1. Hybrid Policy Retrieval (``rank-bm25`` + ``all-MiniLM-L6-v2`` + RRF):
   - Tokenizes ``PolicyDocumentChunk.chunk_text`` and metadata to score lexical
     relevance via ``rank_bm25.BM25Okapi``.
   - Encodes queries and chunks with local ``sentence-transformers/all-MiniLM-L6-v2``
     (384-dim) or reuses precomputed 384-dim embeddings to score cosine similarity.
   - Fuses lexical and semantic rankings using Reciprocal Rank Fusion (RRF) and
     returns grounded documents with metadata and explicit component scores.
2. Automated HR Letter Workflow (``langgraph``):
   - Stateful ``StateGraph`` with exact stages:
     ``validate_context`` -> ``select_template`` -> ``draft_letter`` -> ``compliance_check``.
   - Supports ``EMPLOYMENT_VERIFICATION``, ``WFH_ALLOWANCE``, and ``VISA_SUPPORT``.
   - Operates strictly offline without paid/external LLM APIs and never invents
     employee attributes, salary details, employment dates, or policy terms.
"""

from __future__ import annotations

import math
import re
from collections.abc import Mapping, Sequence
from datetime import date, datetime
from functools import lru_cache
from typing import Any, TypedDict

import numpy as np
from langgraph.graph import END, START, StateGraph
from rank_bm25 import BM25Okapi

DEFAULT_EMBEDDING_MODEL: str = "sentence-transformers/all-MiniLM-L6-v2"
EMBEDDING_DIM: int = 384
DEFAULT_RRF_K: int = 60

SUPPORTED_LETTER_TYPES: tuple[str, ...] = (
    "EMPLOYMENT_VERIFICATION",
    "WFH_ALLOWANCE",
    "VISA_SUPPORT",
)

LETTER_TYPE_ALIASES: dict[str, str] = {
    "EMPLOYMENT_VERIFICATION": "EMPLOYMENT_VERIFICATION",
    "EMPLOYMENT VERIFICATION": "EMPLOYMENT_VERIFICATION",
    "EMPLOYMENT VERIFICATION LETTER": "EMPLOYMENT_VERIFICATION",
    "EMPLOYMENT_VERIFICATION_LETTER": "EMPLOYMENT_VERIFICATION",
    "WFH_ALLOWANCE": "WFH_ALLOWANCE",
    "WFH ALLOWANCE": "WFH_ALLOWANCE",
    "WFH ALLOWANCE LETTER": "WFH_ALLOWANCE",
    "WFH_ALLOWANCE_LETTER": "WFH_ALLOWANCE",
    "VISA_SUPPORT": "VISA_SUPPORT",
    "VISA SUPPORT": "VISA_SUPPORT",
    "VISA SUPPORT LETTER": "VISA_SUPPORT",
    "VISA_SUPPORT_LETTER": "VISA_SUPPORT",
}

UNAPPROVED_POLICY_STATUSES: frozenset[str] = frozenset(
    {"DRAFT", "UNAPPROVED", "DEPRECATED", "REVOKED", "ARCHIVED", "PENDING"}
)

INACTIVE_LIFECYCLE_STAGES: frozenset[str] = frozenset({"OFFBOARDING", "EXITED"})

TEMPLATE_REGISTRY: dict[str, dict[str, Any]] = {
    "EMPLOYMENT_VERIFICATION": {
        "template_id": "tpl_employment_verification_v1",
        "title": "Employment Verification Letter",
        "required_fields": ("name", "employee_code", "role_title", "department", "start_date"),
        "optional_fields": ("seniority", "email", "salary", "employment_type", "lifecycle_stage"),
        "policy_query": "employment verification full-time employee status payroll schedule",
        "relevant_categories": ("HR", "PAYROLL", "LEAVE"),
    },
    "WFH_ALLOWANCE": {
        "template_id": "tpl_wfh_allowance_v1",
        "title": "WFH Allowance Letter",
        "required_fields": (
            "name",
            "employee_code",
            "role_title",
            "department",
            "start_date",
            "is_remote",
        ),
        "optional_fields": ("work_mode", "seniority", "email", "lifecycle_stage"),
        "policy_query": "remote work WFH home office stipend allowance ergonomic reimbursement",
        "relevant_categories": ("EXPENSES", "REMOTE_WORK", "HR"),
    },
    "VISA_SUPPORT": {
        "template_id": "tpl_visa_support_v1",
        "title": "Visa Support Letter",
        "required_fields": (
            "name",
            "employee_code",
            "role_title",
            "department",
            "start_date",
            "destination_country",
        ),
        "optional_fields": (
            "embassy_name",
            "visa_type",
            "travel_dates",
            "seniority",
            "salary",
            "lifecycle_stage",
        ),
        "policy_query": "visa support business travel immigration employment sponsorship letter",
        "relevant_categories": ("IMMIGRATION", "TRAVEL", "HR", "LEAVE"),
    },
}

DEFAULT_COMPANY_POLICIES: tuple[dict[str, Any], ...] = (
    {
        "chunk_id": "policy-employment-verification",
        "doc_title": "HR Employment Verification Standard",
        "category": "HR",
        "approved": True,
        "chunk_text": (
            "TalentFlow People Operations issues official Employment Verification Letters "
            "for active employees confirming legal name, employee code, role title, "
            "department, and verified start date. Compensation details are included only "
            "when verified payroll data is supplied."
        ),
    },
    {
        "chunk_id": "policy-expenses-wfh",
        "doc_title": "Remote Work & Home Office Stipend Policy",
        "category": "EXPENSES",
        "approved": True,
        "chunk_text": (
            "Remote and hybrid employees are eligible for a one-time $1,200 WFH "
            "ergonomic setup reimbursement (desk, chair, monitor) within 90 days of "
            "start date, plus a $75/month internet stipend."
        ),
    },
    {
        "chunk_id": "policy-visa-support",
        "doc_title": "Global Mobility & Visa Support Policy",
        "category": "IMMIGRATION",
        "approved": True,
        "chunk_text": (
            "Active TalentFlow employees traveling internationally for business or visa "
            "processing may request a Visa Support Letter verifying current role, "
            "department, start date, and stated purpose without guaranteeing visa issuance."
        ),
    },
    {
        "chunk_id": "policy-payroll-cycle",
        "doc_title": "Payroll & Direct Deposit Schedule",
        "category": "PAYROLL",
        "approved": True,
        "chunk_text": (
            "Salaried employees are paid semi-monthly on the 15th and last business "
            "day of each month. Expense reimbursements approved before the 10th are "
            "included in the mid-month payroll run."
        ),
    },
    {
        "chunk_id": "policy-leave-pto",
        "doc_title": "Global Time Off & Leave Handbook",
        "category": "LEAVE",
        "approved": True,
        "chunk_text": (
            "Full-time employees receive 22 days of paid annual leave per calendar "
            "year plus 10 regional public holidays. Leave requests exceeding 5 "
            "consecutive business days require manager approval at least 14 days prior."
        ),
    },
)

_TOKEN_RE = re.compile(r"[a-z0-9]+")
_MONEY_RE = re.compile(r"\$\s*\d[\d,]*(?:\.\d+)?(?:\s*/\s*(?:month|year|yr|mo))?", re.IGNORECASE)
_DURATION_NUM_RE = re.compile(
    r"\b\d+(?:\.\d+)?\s+(?:days?|weeks?|months?|years?|hours?)\b", re.IGNORECASE
)
_SALARY_PURPOSE_KEYWORDS = ("salary", "compensation", "income", "wage", "pay")
_UNSUPPORTED_GUARANTEE_PATTERNS = (
    "guaranteed visa approval",
    "guarantees visa issuance",
    "permanent residency guaranteed",
    "unlimited allowance",
)


class LetterGraphState(TypedDict, total=False):
    """State passed across the 4-stage LangGraph HR letter workflow."""

    employee_context: dict[str, Any]
    letter_type: str
    purpose: str
    policy_chunks: list[dict[str, Any]]
    additional_claims: list[str]
    top_k: int
    embedder: Any

    normalized_letter_type: str
    normalized_employee: dict[str, Any]
    missing_fields: list[str]
    validation_errors: list[str]
    retrieved_chunks: list[dict[str, Any]]
    context_valid: bool

    template_id: str
    template_title: str
    template_spec: dict[str, Any]
    bound_fields: dict[str, Any]

    draft_text: str
    draft_status: str
    claims_made: list[str]
    citations: list[dict[str, Any]]

    compliance_passed: bool
    compliance_issues: list[dict[str, str]]
    status: str
    letter_text: str
    requested_information: list[str]
    stage_history: list[str]


def tokenize_text(text: str) -> list[str]:
    """Lowercase alphanumeric tokenizer for BM25 lexical matching and claim checks."""
    if not isinstance(text, str):
        raise TypeError("text must be a string.")
    return _TOKEN_RE.findall(text.lower())


def normalize_letter_type(letter_type: str) -> str:
    """Normalize a requested HR letter type to its canonical identifier."""
    if not isinstance(letter_type, str) or not letter_type.strip():
        raise ValueError("letter_type must be a non-empty string.")
    cleaned = re.sub(r"\s+", " ", letter_type.strip()).upper()
    canonical = LETTER_TYPE_ALIASES.get(cleaned) or LETTER_TYPE_ALIASES.get(
        cleaned.replace("-", "_")
    )
    if canonical is None:
        supported = ", ".join(SUPPORTED_LETTER_TYPES)
        raise ValueError(
            f"Unsupported letter_type {letter_type!r}. Supported types: {supported}"
        )
    return canonical


@lru_cache(maxsize=2)
def get_embedding_model(model_name: str = DEFAULT_EMBEDDING_MODEL) -> Any:
    """Load and cache the local SentenceTransformer model with offline-first priority."""
    from sentence_transformers import SentenceTransformer

    try:
        return SentenceTransformer(model_name, local_files_only=True)
    except Exception:
        return SentenceTransformer(model_name)


def _is_chunk_approved(chunk: Mapping[str, Any], metadata: Mapping[str, Any]) -> bool:
    """Determine whether a policy chunk is approved for compliance grounding."""
    if "approved" in chunk and chunk["approved"] is not None:
        return bool(chunk["approved"])
    if "approved" in metadata and metadata["approved"] is not None:
        return bool(metadata["approved"])

    raw_status = chunk.get("status", metadata.get("status"))
    if isinstance(raw_status, str) and raw_status.strip().upper() in UNAPPROVED_POLICY_STATUSES:
        return False
    return True


def _normalize_chunk(chunk: Mapping[str, Any], index: int) -> dict[str, Any]:
    """Normalize heterogeneous policy chunk dicts/ORM-like dicts to a canonical shape."""
    if not isinstance(chunk, Mapping):
        raise TypeError(f"chunks[{index}] must be a mapping/dict.")

    raw_id = chunk.get("chunk_id", chunk.get("id"))
    chunk_id = str(raw_id) if raw_id is not None and str(raw_id).strip() else f"chunk-{index}"

    raw_text = chunk.get("chunk_text", chunk.get("text", chunk.get("content", "")))
    if not isinstance(raw_text, str) or not raw_text.strip():
        raise ValueError(f"chunks[{index}] must include non-empty chunk_text.")
    chunk_text = raw_text.strip()

    raw_meta = chunk.get("metadata")
    metadata: dict[str, Any] = dict(raw_meta) if isinstance(raw_meta, Mapping) else {}

    doc_title = str(
        chunk.get("doc_title", chunk.get("title", metadata.get("doc_title", "Untitled Policy")))
    ).strip()
    category = str(
        chunk.get("category", metadata.get("category", "GENERAL"))
    ).strip().upper()
    approved = _is_chunk_approved(chunk, metadata)

    metadata.setdefault("doc_title", doc_title)
    metadata.setdefault("category", category)
    metadata["approved"] = approved

    if "status" in chunk and "status" not in metadata:
        metadata["status"] = chunk["status"]

    return {
        "chunk_id": chunk_id,
        "doc_title": doc_title,
        "category": category,
        "chunk_text": chunk_text,
        "excerpt": chunk_text[:280].rstrip() + ("..." if len(chunk_text) > 280 else ""),
        "approved": approved,
        "metadata": metadata,
        "embedding": chunk.get("embedding"),
        "_source_index": index,
    }


def _validate_query_and_top_k(query: str, top_k: int | None) -> int | None:
    """Validate non-empty query string and positive integer top_k if provided."""
    if not isinstance(query, str) or not query.strip():
        raise ValueError("query must be a non-empty string.")
    if top_k is not None and (isinstance(top_k, bool) or not isinstance(top_k, int) or top_k < 1):
        raise ValueError("top_k must be a positive integer.")
    return top_k


def _l2_normalize_matrix(vectors: np.ndarray) -> np.ndarray:
    """L2-normalize a 2D array row-wise while safely handling zero vectors."""
    norms = np.linalg.norm(vectors, axis=1, keepdims=True)
    safe_norms = np.where(norms > 1e-12, norms, 1.0)
    return vectors / safe_norms


def _encode_texts(embedder: Any, texts: list[str]) -> np.ndarray:
    """Encode strings via a SentenceTransformer or compatible custom embedder."""
    if hasattr(embedder, "encode"):
        try:
            encoded = embedder.encode(
                texts,
                normalize_embeddings=True,
                show_progress_bar=False,
            )
        except TypeError:
            encoded = embedder.encode(texts)
    elif callable(embedder):
        encoded = embedder(texts)
    else:
        raise TypeError("embedder must provide .encode(texts) or be callable.")

    arr = np.asarray(encoded, dtype=np.float64)
    if arr.ndim == 1:
        arr = arr.reshape(1, -1)
    return _l2_normalize_matrix(arr)


def bm25_retrieve(
    query: str,
    chunks: Sequence[Mapping[str, Any]],
    top_k: int | None = None,
) -> list[dict[str, Any]]:
    """Rank policy chunks lexically using ``rank_bm25.BM25Okapi``."""
    _validate_query_and_top_k(query, top_k)
    if not chunks:
        return []

    normalized = [_normalize_chunk(chunk, idx) for idx, chunk in enumerate(chunks)]
    corpus_tokens = [
        tokenize_text(f"{item['doc_title']} {item['category']} {item['chunk_text']}")
        for item in normalized
    ]
    query_tokens = tokenize_text(query)

    bm25 = BM25Okapi(corpus_tokens)
    raw_scores = bm25.get_scores(query_tokens) if query_tokens else np.zeros(len(normalized))

    scored: list[dict[str, Any]] = []
    for item, score in zip(normalized, raw_scores):
        entry = {
            k: v for k, v in item.items() if k not in {"embedding", "_source_index"}
        }
        entry["bm25_score"] = round(float(score), 6)
        entry["_source_index"] = item["_source_index"]
        scored.append(entry)

    scored.sort(key=lambda row: (-row["bm25_score"], row["_source_index"]))
    for rank, row in enumerate(scored, start=1):
        row["bm25_rank"] = rank
        row.pop("_source_index", None)

    return scored[:top_k] if top_k is not None else scored


def _is_valid_vector(vec: Any, expected_dim: int) -> bool:
    """Check whether a precomputed embedding is a finite numeric vector of expected_dim."""
    if vec is None or isinstance(vec, (str, bytes)):
        return False
    try:
        arr = np.asarray(vec, dtype=np.float64)
    except (TypeError, ValueError):
        return False
    return (
        arr.ndim == 1
        and arr.shape[0] == expected_dim
        and bool(np.all(np.isfinite(arr)))
        and float(np.linalg.norm(arr)) > 1e-12
    )


def semantic_retrieve(
    query: str,
    chunks: Sequence[Mapping[str, Any]],
    top_k: int | None = None,
    *,
    model_name: str = DEFAULT_EMBEDDING_MODEL,
    embedder: Any | None = None,
    use_precomputed_embeddings: bool = True,
) -> list[dict[str, Any]]:
    """Rank policy chunks semantically via ``all-MiniLM-L6-v2`` cosine similarity."""
    _validate_query_and_top_k(query, top_k)
    if not chunks:
        return []

    normalized = [_normalize_chunk(chunk, idx) for idx, chunk in enumerate(chunks)]
    active_embedder = embedder if embedder is not None else get_embedding_model(model_name)

    query_vec = _encode_texts(active_embedder, [query])[0]
    expected_dim = int(query_vec.shape[0])

    doc_vectors: list[np.ndarray | None] = [None] * len(normalized)
    missing_indices: list[int] = []
    missing_texts: list[str] = []

    for idx, item in enumerate(normalized):
        precomputed = item.get("embedding")
        if use_precomputed_embeddings and _is_valid_vector(precomputed, expected_dim):
            vec = np.asarray(precomputed, dtype=np.float64).reshape(1, -1)
            doc_vectors[idx] = _l2_normalize_matrix(vec)[0]
        else:
            missing_indices.append(idx)
            missing_texts.append(f"{item['doc_title']}: {item['chunk_text']}")

    if missing_texts:
        encoded_missing = _encode_texts(active_embedder, missing_texts)
        for pos, orig_idx in enumerate(missing_indices):
            doc_vectors[orig_idx] = encoded_missing[pos]

    doc_matrix = np.vstack([vec for vec in doc_vectors if vec is not None])
    similarities = np.clip(doc_matrix @ query_vec, -1.0, 1.0)

    scored: list[dict[str, Any]] = []
    for item, sim in zip(normalized, similarities):
        entry = {
            k: v for k, v in item.items() if k not in {"embedding", "_source_index"}
        }
        entry["semantic_score"] = round(float(sim), 6)
        entry["_source_index"] = item["_source_index"]
        scored.append(entry)

    scored.sort(key=lambda row: (-row["semantic_score"], row["_source_index"]))
    for rank, row in enumerate(scored, start=1):
        row["semantic_rank"] = rank
        row.pop("_source_index", None)

    return scored[:top_k] if top_k is not None else scored


def reciprocal_rank_fusion(
    *ranked_lists: Sequence[Mapping[str, Any]],
    k: int = DEFAULT_RRF_K,
    top_k: int | None = None,
) -> list[dict[str, Any]]:
    """Combine multiple ranked retrieval lists using Reciprocal Rank Fusion (RRF)."""
    if isinstance(k, bool) or not isinstance(k, int) or k < 1:
        raise ValueError("RRF smoothing constant k must be a positive integer.")
    if top_k is not None and (isinstance(top_k, bool) or not isinstance(top_k, int) or top_k < 1):
        raise ValueError("top_k must be a positive integer.")

    fused: dict[str, dict[str, Any]] = {}
    first_seen: dict[str, int] = {}
    counter = 0

    for ranked_list in ranked_lists:
        for rank_idx, doc in enumerate(ranked_list, start=1):
            doc_id = str(doc.get("chunk_id", doc.get("id", f"rank-item-{counter}")))
            if doc_id not in fused:
                first_seen[doc_id] = counter
                counter += 1
                fused[doc_id] = {
                    "chunk_id": doc_id,
                    "doc_title": doc.get("doc_title", ""),
                    "category": doc.get("category", "GENERAL"),
                    "chunk_text": doc.get("chunk_text", ""),
                    "excerpt": doc.get("excerpt", doc.get("chunk_text", "")[:280]),
                    "approved": doc.get("approved", True),
                    "metadata": dict(doc.get("metadata", {})),
                    "bm25_score": 0.0,
                    "bm25_rank": None,
                    "semantic_score": 0.0,
                    "semantic_rank": None,
                    "hybrid_score": 0.0,
                }

            entry = fused[doc_id]
            entry["hybrid_score"] += 1.0 / (k + rank_idx)

            if "bm25_score" in doc:
                entry["bm25_score"] = float(doc["bm25_score"])
                entry["bm25_rank"] = doc.get("bm25_rank", rank_idx)
            if "semantic_score" in doc:
                entry["semantic_score"] = float(doc["semantic_score"])
                entry["semantic_rank"] = doc.get("semantic_rank", rank_idx)

    results = list(fused.values())
    for item in results:
        item["hybrid_score"] = round(float(item["hybrid_score"]), 6)
        item["rrf_score"] = item["hybrid_score"]

    results.sort(
        key=lambda row: (
            -row["hybrid_score"],
            -row["semantic_score"],
            -row["bm25_score"],
            first_seen[row["chunk_id"]],
        )
    )
    return results[:top_k] if top_k is not None else results


def hybrid_policy_search(
    query: str,
    chunks: Sequence[Mapping[str, Any]],
    top_k: int = 3,
    *,
    rrf_k: int = DEFAULT_RRF_K,
    model_name: str = DEFAULT_EMBEDDING_MODEL,
    embedder: Any | None = None,
    use_precomputed_embeddings: bool = True,
) -> list[dict[str, Any]]:
    """Run hybrid BM25 + all-MiniLM-L6-v2 retrieval combined via Reciprocal Rank Fusion."""
    _validate_query_and_top_k(query, top_k)
    if not chunks:
        return []

    bm25_ranked = bm25_retrieve(query, chunks)
    semantic_ranked = semantic_retrieve(
        query,
        chunks,
        model_name=model_name,
        embedder=embedder,
        use_precomputed_embeddings=use_precomputed_embeddings,
    )
    return reciprocal_rank_fusion(bm25_ranked, semantic_ranked, k=rrf_k, top_k=top_k)


def _format_verified_date(value: Any) -> str | None:
    """Parse and format a verified date without inventing missing dates."""
    if isinstance(value, datetime):
        return value.date().isoformat()
    if isinstance(value, date):
        return value.isoformat()
    if isinstance(value, str) and value.strip():
        cleaned = value.strip()
        try:
            return date.fromisoformat(cleaned[:10]).isoformat()
        except ValueError:
            return None
    return None


def _normalize_bool_optional(value: Any) -> bool | None:
    """Parse an explicit boolean value or return None if missing/invalid."""
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        lowered = value.strip().lower()
        if lowered in {"true", "yes", "1"}:
            return True
        if lowered in {"false", "no", "0"}:
            return False
    return None


def _format_salary_value(value: Any) -> str | None:
    """Format a verified salary field if explicitly provided."""
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        if not math.isfinite(float(value)) or float(value) <= 0:
            return None
        return f"${value:,.2f}"
    if isinstance(value, str) and value.strip():
        return value.strip()
    return None


def _filter_relevant_chunks(
    chunks: Sequence[Mapping[str, Any]],
    letter_type: str,
) -> list[dict[str, Any]]:
    """Identify chunks relevant to the requested HR letter type."""
    spec = TEMPLATE_REGISTRY[letter_type]
    categories = set(spec["relevant_categories"])
    keywords = set(tokenize_text(spec["policy_query"]))

    relevant: list[dict[str, Any]] = []
    for chunk in chunks:
        cat = str(chunk.get("category", "")).upper()
        tokens = set(tokenize_text(f"{chunk.get('doc_title', '')} {chunk.get('chunk_text', '')}"))
        bm25_score = float(chunk.get("bm25_score", 0.0))
        semantic_score = float(chunk.get("semantic_score", 0.0))
        overlap = len(keywords & tokens)

        if cat in categories or overlap >= 1 or bm25_score > 0.2 or semantic_score >= 0.25:
            relevant.append(dict(chunk))
    return relevant


def _stage_validate_context(state: LetterGraphState) -> dict[str, Any]:
    """LangGraph Stage 1: Validate employee context, letter type, and retrieve policies."""
    history = [*state.get("stage_history", []), "validate_context"]
    raw_employee = state.get("employee_context") or {}
    raw_letter_type = state.get("letter_type", "")
    purpose = state.get("purpose", "")
    top_k = int(state.get("top_k", 3))
    embedder = state.get("embedder")
    source_chunks = state.get("policy_chunks")
    if source_chunks is None:
        source_chunks = list(DEFAULT_COMPANY_POLICIES)

    missing_fields: list[str] = []
    validation_errors: list[str] = []

    try:
        canonical_type = normalize_letter_type(raw_letter_type)
    except ValueError as exc:
        canonical_type = ""
        validation_errors.append(str(exc))

    if not isinstance(purpose, str) or not purpose.strip():
        missing_fields.append("purpose")
        clean_purpose = ""
    else:
        clean_purpose = purpose.strip()

    normalized_employee: dict[str, Any] = {}
    if not isinstance(raw_employee, Mapping):
        validation_errors.append("employee_context must be a mapping/dict.")
    else:
        for field in ("name", "employee_code", "role_title", "department", "seniority", "email"):
            val = raw_employee.get(field)
            if isinstance(val, str) and val.strip():
                normalized_employee[field] = val.strip()

        parsed_start = _format_verified_date(raw_employee.get("start_date"))
        if parsed_start is not None:
            normalized_employee["start_date"] = parsed_start
        elif raw_employee.get("start_date") is not None:
            validation_errors.append("start_date must be a valid ISO date (YYYY-MM-DD).")

        parsed_exit = _format_verified_date(raw_employee.get("exit_date"))
        if parsed_exit is not None:
            normalized_employee["exit_date"] = parsed_exit

        is_remote = _normalize_bool_optional(raw_employee.get("is_remote"))
        if is_remote is not None:
            normalized_employee["is_remote"] = is_remote

        work_mode = raw_employee.get("work_mode")
        if isinstance(work_mode, str) and work_mode.strip():
            normalized_employee["work_mode"] = work_mode.strip().lower()
            if "is_remote" not in normalized_employee:
                if normalized_employee["work_mode"] in {"remote", "hybrid"}:
                    normalized_employee["is_remote"] = True
                elif normalized_employee["work_mode"] == "onsite":
                    normalized_employee["is_remote"] = False

        lifecycle = raw_employee.get("lifecycle_stage")
        if isinstance(lifecycle, str) and lifecycle.strip():
            normalized_employee["lifecycle_stage"] = lifecycle.strip().upper()

        salary_val = _format_salary_value(
            raw_employee.get(
                "salary",
                raw_employee.get("annual_salary", raw_employee.get("compensation")),
            )
        )
        if salary_val is not None:
            normalized_employee["salary"] = salary_val

        for extra_field in (
            "destination_country",
            "embassy_name",
            "consulate",
            "visa_type",
            "travel_dates",
            "employment_type",
            "requested_allowance",
        ):
            val = raw_employee.get(extra_field)
            if val is not None and str(val).strip():
                normalized_employee[extra_field] = (
                    str(val).strip() if not isinstance(val, (int, float)) else val
                )

    retrieved_chunks: list[dict[str, Any]] = []
    if canonical_type and source_chunks:
        spec = TEMPLATE_REGISTRY[canonical_type]
        retrieval_query = f"{spec['policy_query']} {clean_purpose}".strip()
        candidates = hybrid_policy_search(
            retrieval_query,
            source_chunks,
            top_k=max(top_k, len(source_chunks)),
            embedder=embedder,
        )
        relevant = _filter_relevant_chunks(candidates, canonical_type)
        retrieved_chunks = relevant[:top_k] if relevant else []

    if canonical_type:
        spec = TEMPLATE_REGISTRY[canonical_type]
        for req_field in spec["required_fields"]:
            if req_field == "destination_country":
                has_dest = any(
                    normalized_employee.get(k)
                    for k in ("destination_country", "embassy_name", "consulate")
                )
                if not has_dest:
                    missing_fields.append("destination_country")
            elif req_field not in normalized_employee:
                missing_fields.append(req_field)

        if canonical_type == "EMPLOYMENT_VERIFICATION":
            lowered_purpose = clean_purpose.lower()
            if (
                any(kw in lowered_purpose for kw in _SALARY_PURPOSE_KEYWORDS)
                and "salary" not in normalized_employee
            ):
                missing_fields.append("salary")

    dedup_missing = list(dict.fromkeys(missing_fields))
    context_valid = bool(canonical_type) and not dedup_missing and not validation_errors

    return {
        "normalized_letter_type": canonical_type,
        "normalized_employee": normalized_employee,
        "purpose": clean_purpose,
        "missing_fields": dedup_missing,
        "validation_errors": validation_errors,
        "retrieved_chunks": retrieved_chunks,
        "context_valid": context_valid,
        "stage_history": history,
    }


def _stage_select_template(state: LetterGraphState) -> dict[str, Any]:
    """LangGraph Stage 2: Select the HR letter template and bind verified fields."""
    history = [*state.get("stage_history", []), "select_template"]
    canonical_type = state.get("normalized_letter_type", "")
    employee = state.get("normalized_employee", {})

    if canonical_type not in TEMPLATE_REGISTRY:
        return {
            "template_id": "tpl_unsupported",
            "template_title": "Unsupported Letter Request",
            "template_spec": {},
            "bound_fields": {},
            "stage_history": history,
        }

    spec = TEMPLATE_REGISTRY[canonical_type]
    bound_fields: dict[str, Any] = {}
    for field in (*spec["required_fields"], *spec["optional_fields"]):
        bound_fields[field] = employee.get(field)

    if canonical_type == "WFH_ALLOWANCE" and "is_remote" in employee:
        if employee.get("work_mode"):
            bound_fields["work_mode_label"] = employee["work_mode"]
        else:
            bound_fields["work_mode_label"] = "remote" if employee["is_remote"] else "on-site"

    if canonical_type == "VISA_SUPPORT":
        bound_fields["destination_label"] = (
            employee.get("destination_country")
            or employee.get("embassy_name")
            or employee.get("consulate")
        )

    return {
        "template_id": spec["template_id"],
        "template_title": spec["title"],
        "template_spec": spec,
        "bound_fields": bound_fields,
        "stage_history": history,
    }


def _build_policy_grounding_lines(
    retrieved_chunks: Sequence[Mapping[str, Any]],
) -> tuple[list[str], list[dict[str, Any]]]:
    """Extract approved policy excerpts and structured citations."""
    approved_excerpts: list[str] = []
    citations: list[dict[str, Any]] = []
    for chunk in retrieved_chunks:
        citation = {
            "chunk_id": chunk["chunk_id"],
            "doc_title": chunk["doc_title"],
            "category": chunk["category"],
            "excerpt": chunk["excerpt"],
            "hybrid_score": chunk.get("hybrid_score", 0.0),
            "approved": bool(chunk.get("approved", True)),
        }
        citations.append(citation)
        if citation["approved"]:
            approved_excerpts.append(f"{chunk['doc_title']}: {chunk['chunk_text']}")
    return approved_excerpts, citations


def _stage_draft_letter(state: LetterGraphState) -> dict[str, Any]:
    """LangGraph Stage 3: Draft the letter strictly from verified context and retrieved policies."""
    history = [*state.get("stage_history", []), "draft_letter"]
    canonical_type = state.get("normalized_letter_type", "")
    employee = state.get("normalized_employee", {})
    bound = state.get("bound_fields", {})
    missing_fields = state.get("missing_fields", [])
    validation_errors = state.get("validation_errors", [])
    retrieved_chunks = state.get("retrieved_chunks", [])
    purpose = state.get("purpose", "")
    additional_claims = [
        c.strip()
        for c in (state.get("additional_claims") or [])
        if isinstance(c, str) and c.strip()
    ]

    approved_excerpts, citations = _build_policy_grounding_lines(retrieved_chunks)
    has_approved_policy = len(approved_excerpts) > 0

    if not canonical_type or validation_errors or missing_fields or not has_approved_policy:
        unavailable_items = list(missing_fields)
        if not has_approved_policy:
            unavailable_items.append("approved_policy_document")

        draft_lines = [
            f"DRAFT BLOCKED - {state.get('template_title', 'HR Letter Request')}",
            "Required verified information or approved policy backing is unavailable:",
        ]
        for field in unavailable_items:
            draft_lines.append(f"- [UNAVAILABLE / REQUESTED]: {field}")
        for err in validation_errors:
            draft_lines.append(f"- [VALIDATION ERROR]: {err}")

        return {
            "draft_text": "\n".join(draft_lines),
            "draft_status": "BLOCKED_MISSING_CONTEXT",
            "claims_made": additional_claims,
            "citations": citations,
            "stage_history": history,
        }

    today_str = date.today().isoformat()
    claims_made: list[str] = []
    lines: list[str] = [
        "TalentFlow People Operations",
        f"Date: {today_str}",
        f"Subject: {state['template_title']} - {bound['name']} ({bound['employee_code']})",
        "",
        "To Whom It May Concern,",
        "",
    ]

    if canonical_type == "EMPLOYMENT_VERIFICATION":
        role_line = (
            f"This letter confirms that {bound['name']} (Employee ID: {bound['employee_code']}) "
            f"is employed with TalentFlow as {bound['role_title']} in the {bound['department']} "
            f"department, with a verified start date of {bound['start_date']}."
        )
        lines.append(role_line)
        claims_made.append(role_line)
        if bound.get("salary"):
            salary_line = f"Verified annual compensation on record: {bound['salary']}."
            lines.append(salary_line)
            claims_made.append(salary_line)
        lines.append(f"Purpose stated for verification: {purpose}.")

    elif canonical_type == "WFH_ALLOWANCE":
        work_mode_label = bound.get("work_mode_label", "remote")
        emp_line = (
            f"This letter confirms that {bound['name']} (Employee ID: {bound['employee_code']}), "
            f"{bound['role_title']} in {bound['department']} (start date: {bound['start_date']}), "
            f"is recorded with a {work_mode_label} work arrangement."
        )
        lines.append(emp_line)
        claims_made.append(emp_line)
        lines.append("")
        lines.append("Applicable Approved Company Policy:")
        for excerpt in approved_excerpts:
            lines.append(f"- {excerpt}")
            claims_made.append(excerpt)
        if employee.get("requested_allowance") is not None:
            req_line = f"Requested allowance reference: {employee['requested_allowance']}."
            lines.append(req_line)
            claims_made.append(req_line)
        lines.append("")
        lines.append(f"Stated purpose: {purpose}.")

    elif canonical_type == "VISA_SUPPORT":
        dest = bound.get("destination_label")
        salutation_target = (
            bound.get("embassy_name")
            or bound.get("consulate")
            or f"Consular / Immigration Authorities ({dest})"
        )
        lines[4] = f"To: {salutation_target},"
        emp_line = (
            f"This letter confirms that {bound['name']} (Employee ID: {bound['employee_code']}) "
            f"serves as {bound['role_title']} in the {bound['department']} department at TalentFlow, "
            f"having commenced employment on {bound['start_date']}."
        )
        lines.append(emp_line)
        claims_made.append(emp_line)

        purpose_line = (
            f"This support letter is issued for {purpose} regarding travel/processing for {dest}."
        )
        lines.append(purpose_line)
        claims_made.append(purpose_line)

        if bound.get("visa_type"):
            visa_line = f"Visa category referenced: {bound['visa_type']}."
            lines.append(visa_line)
            claims_made.append(visa_line)
        if bound.get("travel_dates"):
            travel_line = f"Stated travel window: {bound['travel_dates']}."
            lines.append(travel_line)
            claims_made.append(travel_line)

        lines.append("")
        lines.append("Policy Reference:")
        for excerpt in approved_excerpts:
            lines.append(f"- {excerpt}")
            claims_made.append(excerpt)

    if additional_claims:
        lines.append("")
        lines.append("Additional Statements:")
        for claim in additional_claims:
            lines.append(f"- {claim}")
            claims_made.append(claim)

    lines.extend(
        [
            "",
            "Sincerely,",
            "People Operations Compliance Team",
            "TalentFlow",
        ]
    )

    return {
        "draft_text": "\n".join(lines),
        "draft_status": "DRAFTED",
        "claims_made": claims_made,
        "citations": citations,
        "stage_history": history,
    }


def _extract_money_values(text: str) -> set[str]:
    """Extract normalized dollar amounts such as '$1,200' -> '1200' for comparison."""
    found: set[str] = set()
    for match in _MONEY_RE.findall(text):
        digits = re.sub(r"[^0-9.]", "", match)
        if digits:
            try:
                val = float(digits)
                found.add(f"{val:g}")
            except ValueError:
                continue
    return found


def _stage_compliance_check(state: LetterGraphState) -> dict[str, Any]:
    """LangGraph Stage 4: Verify completeness, policy backing, contradictions, and claims."""
    history = [*state.get("stage_history", []), "compliance_check"]
    canonical_type = state.get("normalized_letter_type", "")
    employee = state.get("normalized_employee", {})
    missing_fields = list(state.get("missing_fields", []))
    validation_errors = list(state.get("validation_errors", []))
    retrieved_chunks = state.get("retrieved_chunks", [])
    claims_made = state.get("claims_made", [])
    draft_text = state.get("draft_text", "")
    additional_claims = [
        c.strip()
        for c in (state.get("additional_claims") or [])
        if isinstance(c, str) and c.strip()
    ]

    issues: list[dict[str, str]] = []

    for err in validation_errors:
        issues.append({"category": "VALIDATION_ERROR", "detail": err})

    for field in missing_fields:
        issues.append(
            {
                "category": "MISSING_REQUIRED_INFO",
                "detail": f"Required field '{field}' is missing from verified records.",
            }
        )

    # 1. Unapproved or missing policy information
    approved_chunks = [c for c in retrieved_chunks if c.get("approved", True)]
    unapproved_chunks = [c for c in retrieved_chunks if not c.get("approved", True)]
    if unapproved_chunks:
        titles = ", ".join(c["doc_title"] for c in unapproved_chunks)
        issues.append(
            {
                "category": "UNAPPROVED_POLICY",
                "detail": f"Retrieved policy document(s) are not approved: {titles}.",
            }
        )
    if not approved_chunks:
        issues.append(
            {
                "category": "MISSING_POLICY_INFO",
                "detail": "No approved company policy chunks were retrieved to ground this letter.",
            }
        )

    # 2. Contradictions with employee record or retrieved policy documents
    lifecycle = employee.get("lifecycle_stage", "")
    if lifecycle in INACTIVE_LIFECYCLE_STAGES or employee.get("exit_date"):
        issues.append(
            {
                "category": "POLICY_CONTRADICTION",
                "detail": (
                    f"Employee lifecycle_stage={lifecycle or 'EXIT_RECORDED'} contradicts "
                    "issuing an active-employment HR letter."
                ),
            }
        )

    if canonical_type == "WFH_ALLOWANCE" and "is_remote" in employee:
        if not employee["is_remote"] and employee.get("work_mode") != "hybrid":
            policy_blob = " ".join(c["chunk_text"].lower() for c in approved_chunks)
            if "remote" in policy_blob or "hybrid" in policy_blob:
                issues.append(
                    {
                        "category": "POLICY_CONTRADICTION",
                        "detail": (
                            "Employee is marked on-site (is_remote=False), which contradicts "
                            "the Remote Work & Home Office Stipend Policy eligibility."
                        ),
                    }
                )

    # Check numeric/monetary claims against verified employee + approved policy text
    verified_corpus = " ".join(
        [
            *(str(v) for v in employee.values()),
            *(c["chunk_text"] for c in approved_chunks),
        ]
    )
    verified_money = _extract_money_values(verified_corpus)
    verified_durations = {m.lower() for m in _DURATION_NUM_RE.findall(verified_corpus)}
    verified_tokens = set(tokenize_text(verified_corpus))

    # Detect explicit requested_allowance contradictions
    req_allowance = employee.get("requested_allowance")
    if req_allowance is not None:
        req_money = _extract_money_values(str(req_allowance))
        if not req_money and isinstance(req_allowance, (int, float)):
            req_money = {f"{float(req_allowance):g}"}
        policy_money = _extract_money_values(
            " ".join(c["chunk_text"] for c in approved_chunks)
        )
        if req_money and policy_money and not req_money.issubset(policy_money):
            issues.append(
                {
                    "category": "POLICY_CONTRADICTION",
                    "detail": (
                        f"Requested allowance {req_allowance!r} contradicts approved policy "
                        f"amounts ({', '.join(sorted(policy_money))})."
                    ),
                }
            )

    # 3. Unsupported claims check (draft + caller-supplied additional claims)
    for claim in additional_claims:
        lowered_claim = claim.lower()
        if any(pattern in lowered_claim for pattern in _UNSUPPORTED_GUARANTEE_PATTERNS):
            issues.append(
                {
                    "category": "UNSUPPORTED_CLAIM",
                    "detail": f"Claim makes an unapproved guarantee: {claim!r}.",
                }
            )
            continue

        claim_money = _extract_money_values(claim)
        if claim_money and not claim_money.issubset(verified_money):
            issues.append(
                {
                    "category": "UNSUPPORTED_CLAIM",
                    "detail": (
                        f"Monetary figure in claim {claim!r} is unsupported or contradicts "
                        "verified policy/employee records."
                    ),
                }
            )
            continue

        claim_durations = {m.lower() for m in _DURATION_NUM_RE.findall(claim)}
        if claim_durations and not claim_durations.issubset(verified_durations):
            issues.append(
                {
                    "category": "UNSUPPORTED_CLAIM",
                    "detail": f"Duration in claim {claim!r} is unsupported by retrieved policy.",
                }
            )
            continue

        claim_tokens = {tok for tok in tokenize_text(claim) if len(tok) > 3}
        if claim_tokens:
            overlap_ratio = len(claim_tokens & verified_tokens) / len(claim_tokens)
            if overlap_ratio < 0.45:
                issues.append(
                    {
                        "category": "UNSUPPORTED_CLAIM",
                        "detail": (
                            f"Statement {claim!r} lacks sufficient grounding in verified "
                            "employee or policy records."
                        ),
                    }
                )

    # Also verify the drafted text itself contains no unverified dollar amounts or markers
    if "[UNAVAILABLE" in draft_text:
        issues.append(
            {
                "category": "MISSING_REQUIRED_INFO",
                "detail": "Draft contains unresolved unavailable fields and cannot be finalized.",
            }
        )

    draft_money = _extract_money_values(draft_text)
    if draft_money and not draft_money.issubset(verified_money):
        issues.append(
            {
                "category": "UNSUPPORTED_CLAIM",
                "detail": "Draft includes monetary figures absent from verified context/policies.",
            }
        )

    # Deduplicate issues preserving order
    dedup_issues: list[dict[str, str]] = []
    seen_issue_keys: set[tuple[str, str]] = set()
    for issue in issues:
        key = (issue["category"], issue["detail"])
        if key not in seen_issue_keys:
            seen_issue_keys.add(key)
            dedup_issues.append(issue)

    compliance_passed = len(dedup_issues) == 0
    if compliance_passed:
        status = "APPROVED"
        letter_text = draft_text
        requested_information: list[str] = []
    else:
        categories_only = {item["category"] for item in dedup_issues}
        status = (
            "MISSING_CONTEXT"
            if categories_only <= {"MISSING_REQUIRED_INFO", "MISSING_POLICY_INFO"}
            else "COMPLIANCE_FAILED"
        )
        letter_text = ""
        requested_information = [
            f"Please provide verified '{field}'." for field in missing_fields
        ]
        if any(i["category"] == "MISSING_POLICY_INFO" for i in dedup_issues):
            requested_information.append(
                "Please supply or approve an applicable company policy document."
            )

    return {
        "compliance_passed": compliance_passed,
        "compliance_issues": dedup_issues,
        "status": status,
        "letter_text": letter_text,
        "requested_information": requested_information,
        "claims_made": claims_made,
        "stage_history": history,
    }


@lru_cache(maxsize=1)
def build_letter_generation_graph() -> Any:
    """Construct and compile the 4-stage LangGraph HR letter workflow."""
    graph = StateGraph(LetterGraphState)
    graph.add_node("validate_context", _stage_validate_context)
    graph.add_node("select_template", _stage_select_template)
    graph.add_node("draft_letter", _stage_draft_letter)
    graph.add_node("compliance_check", _stage_compliance_check)

    graph.add_edge(START, "validate_context")
    graph.add_edge("validate_context", "select_template")
    graph.add_edge("select_template", "draft_letter")
    graph.add_edge("draft_letter", "compliance_check")
    graph.add_edge("compliance_check", END)

    return graph.compile()


def run_letter_generation_graph(
    employee_context: dict[str, Any],
    letter_type: str,
    purpose: str,
    *,
    policy_chunks: Sequence[Mapping[str, Any]] | None = None,
    additional_claims: Sequence[str] | None = None,
    top_k: int = 3,
    embedder: Any | None = None,
) -> dict[str, Any]:
    """Execute the LangGraph workflow to generate and compliance-check HR letters."""
    compiled = build_letter_generation_graph()
    initial_state: LetterGraphState = {
        "employee_context": dict(employee_context) if isinstance(employee_context, Mapping) else employee_context,
        "letter_type": letter_type,
        "purpose": purpose,
        "top_k": top_k,
        "stage_history": [],
    }
    if policy_chunks is not None:
        initial_state["policy_chunks"] = [dict(chunk) for chunk in policy_chunks]
    if additional_claims is not None:
        initial_state["additional_claims"] = list(additional_claims)
    if embedder is not None:
        initial_state["embedder"] = embedder

    final_state = compiled.invoke(initial_state)
    return {
        "status": final_state["status"],
        "compliance_passed": final_state["compliance_passed"],
        "letter_type": final_state.get("normalized_letter_type", ""),
        "template_id": final_state.get("template_id", ""),
        "template_title": final_state.get("template_title", ""),
        "letter_text": final_state["letter_text"],
        "draft_text": final_state.get("draft_text", ""),
        "missing_fields": final_state.get("missing_fields", []),
        "requested_information": final_state.get("requested_information", []),
        "compliance_issues": final_state.get("compliance_issues", []),
        "citations": final_state.get("citations", []),
        "stage_history": final_state.get("stage_history", []),
    }
