"""Unit tests for Module 4 hybrid BM25+MiniLM search and LangGraph letter workflow."""

import uuid

from app.modules.m4_copilot.rag_engine import (
    hybrid_policy_search,
    run_letter_generation_graph,
)


def test_hybrid_policy_search_ranks_wfh_stipend_first() -> None:
    chunks = [
        {
            "id": str(uuid.uuid4()),
            "doc_title": "Global Time Off & Leave Handbook",
            "category": "LEAVE",
            "chunk_text": "Employees receive 22 days of paid annual leave per year.",
        },
        {
            "id": str(uuid.uuid4()),
            "doc_title": "Remote Work & Home Office Stipend Policy",
            "category": "EXPENSES",
            "chunk_text": "Remote employees receive a $1,200 WFH ergonomic setup reimbursement.",
        },
        {
            "id": str(uuid.uuid4()),
            "doc_title": "Zero-Leakage Offboarding Standard",
            "category": "IT_SECURITY",
            "chunk_text": "ADMIN IAM roles must be revoked within 1 hour of exit.",
        },
    ]
    results = hybrid_policy_search("What is the WFH equipment stipend?", chunks, top_k=2)
    assert len(results) == 2
    assert results[0]["category"] == "EXPENSES"
    assert results[0]["hybrid_score"] > 0


def test_langgraph_letter_generation_runs_all_four_nodes() -> None:
    res = run_letter_generation_graph(
        employee_context={
            "name": "Claire Bennett",
            "employee_code": "TF-0891",
            "role_title": "Staff Software Engineer",
            "department": "Platform Engineering",
            "start_date": "2026-04-06",
            "is_remote": False,
        },
        letter_type="EMPLOYMENT_VERIFICATION",
        purpose="Mortgage Application",
    )
    assert res["compliance_status"] == "VERIFIED"
    assert res["graph_trace"] == [
        "validate_context",
        "select_template",
        "draft_letter",
        "compliance_check",
    ]
    assert "Claire Bennett" in res["letter_body"]
    assert "TF-0891" in res["letter_body"]
