"""TalentFlow OS FastAPI entrypoint and module router registry."""

from contextlib import asynccontextmanager
from typing import Any

from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.database import get_db, init_db
from app.core.models import (
    AssetAndAccess,
    Candidate,
    Employee,
    InterviewScorecard,
    Job,
    LifecycleStage,
    OnboardingTask,
    PolicyDocumentChunk,
)
from app.core.seed import seed_demo_data
from app.modules.m1_shortlisting.router import router as m1_router
from app.modules.m2_interviews.router import router as m2_router
from app.modules.m3_onboarding.router import router as m3_router
from app.modules.m4_copilot.router import router as m4_router
from app.modules.m5_offboarding.router import router as m5_router


@asynccontextmanager
async def lifespan(_: FastAPI):
    """Initialize PostgreSQL pgvector extension and unified schema on startup."""
    await init_db()
    yield


app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    description=(
        "End-to-end B2B SaaS AI Employee Lifecycle Platform built on a unified "
        "Employee & Access Graph."
    ),
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health", tags=["Core"])
async def health() -> dict[str, str]:
    """Liveness check endpoint."""
    return {"status": "ok", "service": "talentflow-os"}


@app.post("/api/seed", tags=["Core"])
async def seed_database(db: AsyncSession = Depends(get_db)) -> dict[str, Any]:
    """Idempotently populate demo jobs, candidates, employees, tasks, assets, and policies."""
    return await seed_demo_data(db)


@app.get("/api/overview", tags=["Core"])
async def get_graph_overview(db: AsyncSession = Depends(get_db)) -> dict[str, Any]:
    """Return live entity counts from the unified Employee & Access Graph."""
    open_jobs = await db.scalar(
        select(func.count(Job.id)).where(Job.status == "OPEN")
    )
    total_candidates = await db.scalar(select(func.count(Candidate.id)))
    total_scorecards = await db.scalar(select(func.count(InterviewScorecard.id)))
    preboarding = await db.scalar(
        select(func.count(Employee.id)).where(
            Employee.lifecycle_stage == LifecycleStage.PREBOARDING.value
        )
    )
    active = await db.scalar(
        select(func.count(Employee.id)).where(
            Employee.lifecycle_stage == LifecycleStage.ACTIVE.value
        )
    )
    offboarding = await db.scalar(
        select(func.count(Employee.id)).where(
            Employee.lifecycle_stage == LifecycleStage.OFFBOARDING.value
        )
    )
    pending_tasks = await db.scalar(
        select(func.count(OnboardingTask.id)).where(
            OnboardingTask.status != "COMPLETED"
        )
    )
    active_assets = await db.scalar(
        select(func.count(AssetAndAccess.id)).where(
            AssetAndAccess.status != "REVOKED"
        )
    )
    policy_chunks = await db.scalar(select(func.count(PolicyDocumentChunk.id)))

    return {
        "open_jobs": open_jobs or 0,
        "candidates": total_candidates or 0,
        "interview_scorecards": total_scorecards or 0,
        "employees_preboarding": preboarding or 0,
        "employees_active": active or 0,
        "employees_offboarding": offboarding or 0,
        "pending_onboarding_tasks": pending_tasks or 0,
        "active_assets_and_access": active_assets or 0,
        "policy_chunks": policy_chunks or 0,
    }


app.include_router(m1_router, prefix="/api/v1/m1")
app.include_router(m2_router, prefix="/api/v1/m2")
app.include_router(m3_router, prefix="/api/v1/m3")
app.include_router(m4_router, prefix="/api/v1/m4")
app.include_router(m5_router, prefix="/api/v1/m5")
