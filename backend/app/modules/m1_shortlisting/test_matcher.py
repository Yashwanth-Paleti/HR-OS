"""Unit tests for Module 1 semantic JD-to-resume matching and PDF parsing."""

import io
from pypdf import PdfWriter

from app.modules.m1_shortlisting.matcher import (
    compute_semantic_match,
    extract_skills,
    parse_pdf_resume,
)


def test_extract_skills_normalizes_lexicon_and_extra_skills() -> None:
    resume = (
        "Built async Python and FastAPI APIs backed by PostgreSQL, pgvector, "
        "Redis, and Next.js dashboards."
    )
    skills = extract_skills(resume, extra_skills=["pgvector", "Kubernetes"])
    lower = {s.lower() for s in skills}
    assert {"python", "fastapi", "postgresql", "pgvector", "redis", "next.js"}.issubset(
        lower
    )
    assert "kubernetes" not in lower


def test_compute_semantic_match_returns_explainable_skill_gaps() -> None:
    jd = "Looking for a Senior Backend Engineer skilled in Python, FastAPI, and Kubernetes."
    required = ["Python", "FastAPI", "Kubernetes"]
    resume = "6 years building Python and FastAPI microservices with PostgreSQL and Docker."

    result = compute_semantic_match(jd, required, resume)
    assert 0.0 <= result["match_score"] <= 1.0
    assert len(result["resume_embedding"]) == 384
    assert len(result["jd_embedding"]) == 384
    exp = result["match_explanation"]
    assert exp["matched_skills"] == ["Python", "FastAPI"]
    assert exp["missing_skills"] == ["Kubernetes"]
    assert "Missing: Kubernetes" in exp["rationale"]


def test_parse_pdf_resume_rejects_empty_bytes() -> None:
    try:
        parse_pdf_resume(b"")
    except ValueError as exc:
        assert "empty" in str(exc).lower()
    else:
        raise AssertionError("Expected ValueError for empty PDF bytes")


def test_parse_pdf_resume_handles_blank_pdf_cleanly() -> None:
    writer = PdfWriter()
    writer.add_blank_page(width=200, height=200)
    buf = io.BytesIO()
    writer.write(buf)
    try:
        parse_pdf_resume(buf.getvalue())
    except ValueError as exc:
        assert "no extractable text" in str(exc).lower()
    else:
        raise AssertionError("Expected ValueError for blank PDF without text")
