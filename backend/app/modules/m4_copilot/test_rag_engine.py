"""Pytest suite for Module 4 AI Engine (rag_engine.py)."""

from __future__ import annotations

import math
from typing import Any

import numpy as np
import pytest

try:
    from app.modules.m4_copilot.rag_engine import (
        DEFAULT_EMBEDDING_MODEL,
        EMBEDDING_DIM,
        SUPPORTED_LETTER_TYPES,
        bm25_retrieve,
        build_letter_generation_graph,
        get_embedding_model,
        hybrid_policy_search,
        reciprocal_rank_fusion,
        run_letter_generation_graph,
        semantic_retrieve,
    )
except ImportError:  # Allows running pytest directly inside m4_copilot/
    from rag_engine import (  # type: ignore[no-redef]
        DEFAULT_EMBEDDING_MODEL,
        EMBEDDING_DIM,
        SUPPORTED_LETTER_TYPES,
        bm25_retrieve,
        build_letter_generation_graph,
        get_embedding_model,
        hybrid_policy_search,
        reciprocal_rank_fusion,
        run_letter_generation_graph,
        semantic_retrieve,
    )


def _sample_policy_chunks() -> list[dict[str, Any]]:
    """Build representative local HR/IT policy chunks matching TalentFlow schema."""
    return [
        {
            "chunk_id": "policy-employment-verification",
            "doc_title": "HR Employment Verification Standard",
            "category": "HR",
            "approved": True,
            "chunk_text": (
                "TalentFlow People Operations issues official Employment Verification "
                "Letters for active employees confirming legal name, employee code, "
                "role title, department, and verified start date."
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
                "Active TalentFlow employees traveling internationally for business or "
                "visa processing may request a Visa Support Letter verifying role, "
                "department, and start date without guaranteeing visa issuance."
            ),
        },
        {
            "chunk_id": "policy-leave-pto",
            "doc_title": "Global Time Off & Leave Handbook",
            "category": "LEAVE",
            "approved": True,
            "chunk_text": (
                "Full-time employees receive 22 days of paid annual leave per calendar "
                "year plus 10 regional public holidays."
            ),
        },
        {
            "chunk_id": "policy-it-offboarding",
            "doc_title": "Zero-Leakage Access & Offboarding Standard",
            "category": "IT_SECURITY",
            "approved": True,
            "chunk_text": (
                "All ADMIN cloud IAM roles and GitHub organization tokens must be "
                "revoked by IT Security within 1 hour of an employee exit timestamp."
            ),
        },
    ]


def _sample_employee() -> dict[str, Any]:
    """Build a verified active employee context matching Employee model fields."""
    return {
        "employee_code": "TF-0891",
        "name": "Claire Bennett",
        "email": "claire.bennett@talentflow.io",
        "department": "Platform Engineering",
        "role_title": "Staff Software Engineer",
        "seniority": "Staff",
        "is_remote": True,
        "start_date": "2025-04-01",
        "lifecycle_stage": "ACTIVE",
    }


class _DeterministicOfflineEmbedder:
    """Offline 384-dim keyword-anchored fixture embedder for isolated unit tests."""

    _TOPICS: dict[str, tuple[str, ...]] = {
        "wfh": ("wfh", "remote", "home", "office", "ergonomic", "desk", "stipend", "internet"),
        "visa": ("visa", "immigration", "consulate", "embassy", "travel", "mobility", "passport"),
        "employment": ("employment", "verification", "active", "mortgage", "tenure", "salary"),
        "leave": ("leave", "pto", "annual", "holiday", "vacation", "parental"),
        "security": ("iam", "revoke", "offboarding", "github", "admin", "security", "laptop"),
    }

    def encode(self, texts: list[str], **_kwargs: Any) -> np.ndarray:
        vectors = np.zeros((len(texts), EMBEDDING_DIM), dtype=np.float64)
        for row_idx, text in enumerate(texts):
            lowered = text.lower()
            for topic_idx, (_, keywords) in enumerate(self._TOPICS.items()):
                score = sum(1.0 for kw in keywords if kw in lowered)
                # Spread each topic across a dedicated orthogonal slice of 384 dims
                start = topic_idx * 32
                vectors[row_idx, start : start + 32] = score + 0.01
            norm = np.linalg.norm(vectors[row_idx]) or 1.0
            vectors[row_idx] /= norm
        return vectors


class TestBM25Retrieval:
    """Tests for rank-bm25 keyword retrieval."""

    def test_bm25_ranks_exact_keyword_policy_first(self) -> None:
        chunks = _sample_policy_chunks()
        results = bm25_retrieve("WFH ergonomic setup reimbursement $1,200 internet stipend", chunks, top_k=3)

        assert len(results) == 3
        assert results[0]["chunk_id"] == "policy-expenses-wfh"
        assert results[0]["doc_title"] == "Remote Work & Home Office Stipend Policy"
        assert results[0]["category"] == "EXPENSES"
        assert results[0]["bm25_rank"] == 1
        assert results[0]["bm25_score"] >= results[1]["bm25_score"] >= results[2]["bm25_score"]

    def test_bm25_handles_empty_corpus_and_validates_inputs(self) -> None:
        assert bm25_retrieve("remote stipend", []) == []

        with pytest.raises(ValueError, match="non-empty string"):
            bm25_retrieve("   ", _sample_policy_chunks())

        with pytest.raises(ValueError, match="positive integer"):
            bm25_retrieve("leave", _sample_policy_chunks(), top_k=0)


class TestSemanticRetrieval:
    """Tests for Sentence Transformers semantic retrieval (all-MiniLM-L6-v2)."""

    def test_semantic_retrieval_with_local_all_minilm_l6_v2(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setenv("HF_HUB_OFFLINE", "1")
        monkeypatch.setenv("TRANSFORMERS_OFFLINE", "1")

        model = get_embedding_model(DEFAULT_EMBEDDING_MODEL)
        assert model.get_sentence_embedding_dimension() == EMBEDDING_DIM

        chunks = _sample_policy_chunks()
        results = semantic_retrieve(
            "home desk chair monitor allowance for remote workers",
            chunks,
            top_k=3,
        )

        assert len(results) == 3
        assert results[0]["chunk_id"] == "policy-expenses-wfh"
        assert results[0]["semantic_rank"] == 1
        assert -1.0 <= results[0]["semantic_score"] <= 1.0
        assert results[0]["semantic_score"] >= results[1]["semantic_score"]

    def test_semantic_retrieval_reuses_precomputed_384_dim_embeddings_offline(self) -> None:
        embedder = _DeterministicOfflineEmbedder()
        chunks = _sample_policy_chunks()
        vecs = embedder.encode([f"{c['doc_title']}: {c['chunk_text']}" for c in chunks])
        for chunk, vec in zip(chunks, vecs):
            chunk["embedding"] = vec.tolist()

        results = semantic_retrieve(
            "embassy visa travel mobility letter",
            chunks,
            top_k=2,
            embedder=embedder,
            use_precomputed_embeddings=True,
        )
        assert len(results) == 2
        assert results[0]["chunk_id"] == "policy-visa-support"
        assert results[0]["metadata"]["approved"] is True


class TestReciprocalRankFusion:
    """Tests for RRF and hybrid BM25 + semantic retrieval."""

    def test_rrf_formula_combines_ranks_accurately(self) -> None:
        bm25_list = [
            {"chunk_id": "doc-a", "doc_title": "A", "chunk_text": "text a", "bm25_score": 4.2, "bm25_rank": 1},
            {"chunk_id": "doc-b", "doc_title": "B", "chunk_text": "text b", "bm25_score": 2.1, "bm25_rank": 2},
        ]
        sem_list = [
            {"chunk_id": "doc-b", "doc_title": "B", "chunk_text": "text b", "semantic_score": 0.91, "semantic_rank": 1},
            {"chunk_id": "doc-c", "doc_title": "C", "chunk_text": "text c", "semantic_score": 0.85, "semantic_rank": 2},
        ]

        fused = reciprocal_rank_fusion(bm25_list, sem_list, k=60)
        assert fused[0]["chunk_id"] == "doc-b"
        expected_b = round((1.0 / (60 + 2)) + (1.0 / (60 + 1)), 6)
        assert math.isclose(fused[0]["hybrid_score"], expected_b, rel_tol=1e-6)
        assert fused[0]["bm25_rank"] == 2
        assert fused[0]["semantic_rank"] == 1

    def test_hybrid_policy_search_returns_metadata_and_component_scores(self) -> None:
        embedder = _DeterministicOfflineEmbedder()
        results = hybrid_policy_search(
            "remote home office ergonomic setup stipend",
            _sample_policy_chunks(),
            top_k=2,
            embedder=embedder,
        )

        assert len(results) == 2
        top = results[0]
        assert top["chunk_id"] == "policy-expenses-wfh"
        assert top["doc_title"] == "Remote Work & Home Office Stipend Policy"
        assert top["category"] == "EXPENSES"
        assert top["hybrid_score"] > 0.0
        assert top["bm25_rank"] is not None
        assert top["semantic_rank"] is not None


class TestLangGraphWorkflowAndTemplates:
    """Tests for the 4-stage LangGraph workflow and all three HR letter templates."""

    def test_compiled_graph_has_exact_four_stages(self) -> None:
        compiled = build_letter_generation_graph()
        node_names = set(compiled.get_graph().nodes.keys())
        for stage in ("validate_context", "select_template", "draft_letter", "compliance_check"):
            assert stage in node_names

    def test_employment_verification_letter_succeeds_without_inventing_salary(self) -> None:
        embedder = _DeterministicOfflineEmbedder()
        result = run_letter_generation_graph(
            _sample_employee(),
            "Employment Verification Letter",
            "Apartment lease verification",
            policy_chunks=_sample_policy_chunks(),
            embedder=embedder,
        )

        assert result["stage_history"] == [
            "validate_context",
            "select_template",
            "draft_letter",
            "compliance_check",
        ]
        assert result["status"] == "APPROVED"
        assert result["compliance_passed"] is True
        assert result["letter_type"] == "EMPLOYMENT_VERIFICATION"
        assert "Claire Bennett" in result["letter_text"]
        assert "TF-0891" in result["letter_text"]
        assert "Staff Software Engineer" in result["letter_text"]
        assert "2025-04-01" in result["letter_text"]
        # Salary was not supplied and must not be fabricated
        assert "$" not in result["letter_text"]

    def test_wfh_allowance_letter_uses_retrieved_policy_terms(self) -> None:
        embedder = _DeterministicOfflineEmbedder()
        result = run_letter_generation_graph(
            _sample_employee(),
            "WFH_ALLOWANCE",
            "Home office ergonomic setup reimbursement",
            policy_chunks=_sample_policy_chunks(),
            embedder=embedder,
        )

        assert result["status"] == "APPROVED"
        assert result["compliance_passed"] is True
        assert result["letter_type"] == "WFH_ALLOWANCE"
        assert "$1,200" in result["letter_text"]
        assert "$75/month" in result["letter_text"]
        assert any(c["chunk_id"] == "policy-expenses-wfh" for c in result["citations"])

    def test_visa_support_letter_grounds_destination_and_employee_details(self) -> None:
        embedder = _DeterministicOfflineEmbedder()
        employee = {
            **_sample_employee(),
            "destination_country": "United Kingdom",
            "embassy_name": "British Consulate General",
            "visa_type": "Business Visitor Visa",
            "travel_dates": "2026-06-10 to 2026-06-20",
        }
        result = run_letter_generation_graph(
            employee,
            "Visa Support Letter",
            "Attend engineering architecture summit in London",
            policy_chunks=_sample_policy_chunks(),
            embedder=embedder,
        )

        assert result["status"] == "APPROVED"
        assert result["compliance_passed"] is True
        assert result["letter_type"] == "VISA_SUPPORT"
        assert "British Consulate General" in result["letter_text"]
        assert "United Kingdom" in result["letter_text"]
        assert "Business Visitor Visa" in result["letter_text"]
        assert "2026-06-10 to 2026-06-20" in result["letter_text"]
        assert len(SUPPORTED_LETTER_TYPES) == 3


class TestComplianceAndMissingContext:
    """Tests for missing context, unsupported claims, contradictions, and unapproved policies."""

    def test_missing_required_fields_blocks_letter_and_requests_input(self) -> None:
        embedder = _DeterministicOfflineEmbedder()
        incomplete_employee = {
            "name": "Arjun Mehta",
            "department": "Platform Engineering",
            # missing employee_code, role_title, start_date
        }
        result = run_letter_generation_graph(
            incomplete_employee,
            "EMPLOYMENT_VERIFICATION",
            "Bank account opening",
            policy_chunks=_sample_policy_chunks(),
            embedder=embedder,
        )

        assert result["compliance_passed"] is False
        assert result["status"] == "MISSING_CONTEXT"
        assert result["letter_text"] == ""
        assert set(result["missing_fields"]) >= {"employee_code", "role_title", "start_date"}
        assert len(result["requested_information"]) >= 3

    def test_salary_verification_without_salary_data_does_not_invent_salary(self) -> None:
        embedder = _DeterministicOfflineEmbedder()
        result = run_letter_generation_graph(
            _sample_employee(),
            "EMPLOYMENT_VERIFICATION",
            "Mortgage lender salary verification",
            policy_chunks=_sample_policy_chunks(),
            embedder=embedder,
        )

        assert result["compliance_passed"] is False
        assert "salary" in result["missing_fields"]
        assert result["letter_text"] == ""

    def test_visa_support_without_destination_country_fails_missing_context(self) -> None:
        embedder = _DeterministicOfflineEmbedder()
        result = run_letter_generation_graph(
            _sample_employee(),
            "VISA_SUPPORT",
            "International conference travel",
            policy_chunks=_sample_policy_chunks(),
            embedder=embedder,
        )

        assert result["compliance_passed"] is False
        assert "destination_country" in result["missing_fields"]
        assert result["letter_text"] == ""

    def test_unsupported_claims_are_rejected_by_compliance_check(self) -> None:
        embedder = _DeterministicOfflineEmbedder()
        result = run_letter_generation_graph(
            {**_sample_employee(), "destination_country": "Germany"},
            "VISA_SUPPORT",
            "Business travel visa application",
            policy_chunks=_sample_policy_chunks(),
            additional_claims=[
                "Employee is guaranteed visa approval and receives $5,000 relocation cash."
            ],
            embedder=embedder,
        )

        assert result["compliance_passed"] is False
        assert result["status"] == "COMPLIANCE_FAILED"
        assert result["letter_text"] == ""
        assert any(
            issue["category"] == "UNSUPPORTED_CLAIM"
            for issue in result["compliance_issues"]
        )

    def test_policy_contradiction_onsite_wfh_and_amount_mismatch(self) -> None:
        embedder = _DeterministicOfflineEmbedder()
        onsite_employee = {
            **_sample_employee(),
            "is_remote": False,
            "requested_allowance": "$2,500",
        }
        result = run_letter_generation_graph(
            onsite_employee,
            "WFH_ALLOWANCE",
            "Home office equipment stipend",
            policy_chunks=_sample_policy_chunks(),
            embedder=embedder,
        )

        assert result["compliance_passed"] is False
        assert result["status"] == "COMPLIANCE_FAILED"
        assert result["letter_text"] == ""
        contradictions = [
            i for i in result["compliance_issues"] if i["category"] == "POLICY_CONTRADICTION"
        ]
        assert len(contradictions) >= 2

    def test_offboarding_employee_contradicts_active_verification(self) -> None:
        embedder = _DeterministicOfflineEmbedder()
        exiting = {
            **_sample_employee(),
            "lifecycle_stage": "OFFBOARDING",
        }
        result = run_letter_generation_graph(
            exiting,
            "EMPLOYMENT_VERIFICATION",
            "Loan application",
            policy_chunks=_sample_policy_chunks(),
            embedder=embedder,
        )

        assert result["compliance_passed"] is False
        assert result["status"] == "COMPLIANCE_FAILED"
        assert result["letter_text"] == ""
        assert any(
            i["category"] == "POLICY_CONTRADICTION" for i in result["compliance_issues"]
        )

    def test_unapproved_or_missing_policy_fails_compliance(self) -> None:
        embedder = _DeterministicOfflineEmbedder()

        missing_policy_res = run_letter_generation_graph(
            _sample_employee(),
            "WFH_ALLOWANCE",
            "Home office setup reimbursement",
            policy_chunks=[],
            embedder=embedder,
        )
        assert missing_policy_res["compliance_passed"] is False
        assert missing_policy_res["letter_text"] == ""
        assert any(
            i["category"] == "MISSING_POLICY_INFO"
            for i in missing_policy_res["compliance_issues"]
        )

        unapproved_chunks = [
            {
                "chunk_id": "draft-wfh",
                "doc_title": "Draft WFH Policy",
                "category": "EXPENSES",
                "approved": False,
                "status": "DRAFT",
                "chunk_text": "Remote employees may receive $1,200 WFH setup reimbursement.",
            }
        ]
        unapproved_res = run_letter_generation_graph(
            _sample_employee(),
            "WFH_ALLOWANCE",
            "Home office setup reimbursement",
            policy_chunks=unapproved_chunks,
            embedder=embedder,
        )
        assert unapproved_res["compliance_passed"] is False
        assert unapproved_res["status"] == "COMPLIANCE_FAILED"
        assert unapproved_res["letter_text"] == ""
        assert any(
            i["category"] == "UNAPPROVED_POLICY"
            for i in unapproved_res["compliance_issues"]
        )


class TestOfflineOperation:
    """Verify M4 executes fully offline with zero external network requests."""

    def test_offline_end_to_end_blocks_socket_connections(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        import socket

        def _deny_network(*_args: Any, **_kwargs: Any) -> Any:
            raise AssertionError("External network access is prohibited during offline M4 execution.")

        monkeypatch.setattr(socket, "create_connection", _deny_network)
        monkeypatch.setenv("HF_HUB_OFFLINE", "1")
        monkeypatch.setenv("TRANSFORMERS_OFFLINE", "1")

        # Run full pipeline with local cached all-MiniLM-L6-v2 and no network
        results = hybrid_policy_search(
            "home office ergonomic setup allowance",
            _sample_policy_chunks(),
            top_k=2,
        )
        assert results[0]["chunk_id"] == "policy-expenses-wfh"

        letter = run_letter_generation_graph(
            _sample_employee(),
            "WFH_ALLOWANCE",
            "Home office setup reimbursement",
            policy_chunks=_sample_policy_chunks(),
        )
        assert letter["compliance_passed"] is True
        assert "$1,200" in letter["letter_text"]
