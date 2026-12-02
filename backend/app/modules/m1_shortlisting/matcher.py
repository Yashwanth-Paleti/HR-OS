"""AI Engine for Module 1: Semantic JD-to-Resume Matcher using pypdf & all-MiniLM-L6-v2."""

import io
import re
from functools import lru_cache
from typing import Any

import numpy as np
from pypdf import PdfReader
from sentence_transformers import SentenceTransformer

from app.core.config import settings

# Curated cross-functional skill lexicon for deterministic skill-gap extraction.
SKILL_LEXICON: tuple[str, ...] = (
    "Python",
    "FastAPI",
    "Django",
    "Flask",
    "SQLAlchemy",
    "PostgreSQL",
    "pgvector",
    "Redis",
    "Docker",
    "Kubernetes",
    "AWS",
    "GCP",
    "Azure",
    "Terraform",
    "Linux",
    "CI/CD",
    "Git",
    "REST API",
    "GraphQL",
    "Microservices",
    "TypeScript",
    "JavaScript",
    "React",
    "Next.js",
    "Tailwind CSS",
    "Node.js",
    "SQL",
    "NoSQL",
    "MongoDB",
    "Kafka",
    "PyTorch",
    "TensorFlow",
    "scikit-learn",
    "XGBoost",
    "SHAP",
    "LangGraph",
    "RAG",
    "NLP",
    "Figma",
    "Design Systems",
    "User Research",
    "Prototyping",
    "Accessibility",
    "WCAG",
    "Wireframing",
    "Visual Design",
    "Product Strategy",
    "Agile",
)


@lru_cache(maxsize=1)
def _get_embedding_model() -> SentenceTransformer:
    """Lazily load and cache the local 384-dim all-MiniLM-L6-v2 embedding model."""
    return SentenceTransformer(settings.EMBEDDING_MODEL_NAME)


def embed_text(text: str) -> list[float]:
    """Generate a unit-normalized 384-dimensional local embedding vector."""
    cleaned = text.strip() or "empty"
    model = _get_embedding_model()
    vector = model.encode(cleaned, normalize_embeddings=True)
    return [float(x) for x in vector.tolist()]


def parse_pdf_resume(pdf_bytes: bytes) -> str:
    """Extract readable plain text from an uploaded PDF resume using pypdf."""
    if not pdf_bytes:
        raise ValueError("Uploaded PDF file is empty.")

    try:
        reader = PdfReader(io.BytesIO(pdf_bytes))
    except Exception as exc:
        raise ValueError(f"Could not parse PDF document: {exc}") from exc

    pages_text: list[str] = []
    for page in reader.pages:
        extracted = (page.extract_text() or "").strip()
        if extracted:
            pages_text.append(extracted)

    full_text = "\n\n".join(pages_text).strip()
    if not full_text:
        raise ValueError(
            "No extractable text found in PDF. Upload a text-based PDF or paste resume text."
        )
    return full_text


def _contains_skill(haystack_lower: str, skill: str) -> bool:
    """Match skill token cleanly, supporting symbols like Next.js, Node.js, or CI/CD."""
    token = skill.strip().lower()
    if not token:
        return False
    pattern = rf"(?<![a-z0-9]){re.escape(token)}(?![a-z0-9])"
    return re.search(pattern, haystack_lower) is not None


def extract_skills(
    resume_text: str, extra_skills: list[str] | None = None
) -> list[str]:
    """Extract deduplicated skills from resume text against lexicon and JD skills."""
    haystack_lower = resume_text.lower()
    candidates: list[str] = list(SKILL_LEXICON)
    if extra_skills:
        for sk in extra_skills:
            if sk and sk not in candidates:
                candidates.append(sk)

    found: list[str] = []
    seen_lower: set[str] = set()
    for skill in candidates:
        key = skill.strip().lower()
        if key in seen_lower:
            continue
        if _contains_skill(haystack_lower, skill):
            found.append(skill.strip())
            seen_lower.add(key)
    return found


def compute_semantic_match(
    job_description: str,
    required_skills: list[str],
    resume_text: str,
    jd_embedding: list[float] | None = None,
) -> dict[str, Any]:
    """Compute 384-dim all-MiniLM-L6-v2 cosine similarity and explainable skill gaps."""
    jd_text = f"{job_description}\nRequired skills: {', '.join(required_skills)}".strip()
    jd_vec = (
        np.array(jd_embedding, dtype=np.float32)
        if jd_embedding is not None and len(jd_embedding) == settings.EMBEDDING_DIM
        else np.array(embed_text(jd_text), dtype=np.float32)
    )
    # Re-normalize jd_vec in case a stub vector was stored without unit norm.
    jd_norm = float(np.linalg.norm(jd_vec))
    if jd_norm > 0:
        jd_vec = jd_vec / jd_norm

    resume_emb_list = embed_text(resume_text)
    res_vec = np.array(resume_emb_list, dtype=np.float32)

    raw_cosine = float(np.dot(jd_vec, res_vec))
    semantic_similarity = max(0.0, min(1.0, (raw_cosine + 1.0) / 2.0 if raw_cosine < 0 else raw_cosine))

    parsed_skills = extract_skills(resume_text, extra_skills=required_skills)
    parsed_lower = {s.lower() for s in parsed_skills}

    matched_skills = [s for s in required_skills if s.lower() in parsed_lower]
    missing_skills = [s for s in required_skills if s.lower() not in parsed_lower]

    skill_coverage = (
        len(matched_skills) / len(required_skills) if required_skills else semantic_similarity
    )

    blended_score = round(
        max(0.0, min(1.0, 0.65 * semantic_similarity + 0.35 * skill_coverage)),
        4,
    )

    total_req = len(required_skills)
    if missing_skills:
        rationale = (
            f"Semantic alignment {semantic_similarity:.0%} with {len(matched_skills)}/{total_req} "
            f"required skills verified ({', '.join(matched_skills) or 'none'}). "
            f"Missing: {', '.join(missing_skills)}."
        )
    else:
        rationale = (
            f"Strong semantic alignment ({semantic_similarity:.0%}); all {total_req} "
            f"required skills verified ({', '.join(matched_skills)})."
        )

    return {
        "match_score": blended_score,
        "parsed_skills": parsed_skills,
        "resume_embedding": resume_emb_list,
        "jd_embedding": [float(x) for x in jd_vec.tolist()],
        "match_explanation": {
            "matched_skills": matched_skills,
            "missing_skills": missing_skills,
            "semantic_similarity": round(semantic_similarity, 4),
            "skill_coverage": round(skill_coverage, 4),
            "rationale": rationale,
        },
    }
