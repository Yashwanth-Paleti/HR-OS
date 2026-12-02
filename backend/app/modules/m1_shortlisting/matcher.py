"""AI Engine Stub for Module 1: Semantic JD-to-Resume Matcher.

Algorithm to Implement (Developer A):
1. PDF Parsing: Extract raw text from uploaded PDF resumes using `pypdf.PdfReader`.
2. Local Embedding Generation: Encode both `Job.description` and `Candidate.resume_text`
   using `sentence-transformers/all-MiniLM-L6-v2` (384 dimensions) locally with no external APIs.
3. Vector Scoring: Compute cosine similarity between JD embedding and resume embedding
   (and optionally query pgvector `<=>` cosine distance).
4. Explainable Skill-Gap Rationale: Extract normalized skill tokens from the resume,
   diff against `Job.required_skills`, and return:
   `{"matched_skills": [...], "missing_skills": [...], "rationale": "..."}`.
"""

from typing import Any


def parse_pdf_resume(pdf_bytes: bytes) -> str:
    """Extract plain text from an uploaded PDF resume (stub)."""
    raise NotImplementedError("Developer A: Implement PDF parsing via pypdf.")


def compute_semantic_match(
    job_description: str,
    required_skills: list[str],
    resume_text: str,
) -> dict[str, Any]:
    """Compute 384-dim all-MiniLM-L6-v2 cosine match and skill-gap rationale (stub)."""
    raise NotImplementedError(
        "Developer A: Implement all-MiniLM-L6-v2 encoding and skill-gap rationale."
    )
