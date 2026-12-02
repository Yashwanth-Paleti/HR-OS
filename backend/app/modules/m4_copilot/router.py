"""FastAPI router for Module 4: Employee Policy & Document Copilot."""

from fastapi import APIRouter

router = APIRouter(tags=["M4 - Policy & Document Copilot"])


@router.get("/ping")
async def ping() -> dict[str, str]:
    """Health and module readiness probe for Module 4."""
    return {"module": "m4_copilot", "status": "ready"}
