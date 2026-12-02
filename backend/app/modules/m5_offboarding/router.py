"""FastAPI router for Module 5: Governance & Zero-Leakage Offboarding."""

from fastapi import APIRouter

router = APIRouter(tags=["M5 - Offboarding & Governance"])


@router.get("/ping")
async def ping() -> dict[str, str]:
    """Health and module readiness probe for Module 5."""
    return {"module": "m5_offboarding", "status": "ready"}
