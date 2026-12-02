"""FastAPI router for Module 2: Smart Interview-to-Offer Manager."""

from fastapi import APIRouter

router = APIRouter(tags=["M2 - Interviews & Offers"])


@router.get("/ping")
async def ping() -> dict[str, str]:
    """Health and module readiness probe for Module 2."""
    return {"module": "m2_interviews", "status": "ready"}
