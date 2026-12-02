"""FastAPI router for Module 3: AI New-Hire Readiness & Onboarding."""

from fastapi import APIRouter

router = APIRouter(tags=["M3 - Onboarding & Readiness"])


@router.get("/ping")
async def ping() -> dict[str, str]:
    """Health and module readiness probe for Module 3."""
    return {"module": "m3_onboarding", "status": "ready"}
