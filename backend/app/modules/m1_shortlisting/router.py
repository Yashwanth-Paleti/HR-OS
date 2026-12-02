"""FastAPI router for Module 1: AI Talent Shortlisting & ATS."""

from fastapi import APIRouter

router = APIRouter(tags=["M1 - Shortlisting & ATS"])


@router.get("/ping")
async def ping() -> dict[str, str]:
    """Health and module readiness probe for Module 1."""
    return {"module": "m1_shortlisting", "status": "ready"}
