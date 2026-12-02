"""FastAPI router for Module 5: Governance & Zero-Leakage Offboarding."""

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.modules.m5_offboarding.schemas import (
    ExitRiskAssessmentResponse,
    InitiateOffboardingRequest,
    OffboardingEmployeeBundleResponse,
    RevocationItemResponse,
)
from app.modules.m5_offboarding.service import OffboardingService

router = APIRouter(tags=["M5 - Offboarding & Governance"])


@router.get("/ping")
async def ping() -> dict[str, str]:
    """Health and module readiness probe for Module 5."""
    return {"module": "m5_offboarding", "status": "ready"}


@router.get("/employees", response_model=list[OffboardingEmployeeBundleResponse])
async def list_offboarding_employees(
    db: AsyncSession = Depends(get_db),
) -> list[OffboardingEmployeeBundleResponse]:
    """List OFFBOARDING, ACTIVE, and EXITED employees with prioritized assets."""
    return await OffboardingService.list_employees_for_offboarding(db)


@router.post(
    "/employees/{employee_id}/initiate",
    response_model=ExitRiskAssessmentResponse,
)
async def initiate_offboarding(
    employee_id: UUID,
    payload: InitiateOffboardingRequest,
    db: AsyncSession = Depends(get_db),
) -> ExitRiskAssessmentResponse:
    """Move an employee into OFFBOARDING and generate initial exit risk assessment."""
    employee = await OffboardingService.get_employee_with_assets(db, employee_id)
    if employee is None:
        raise HTTPException(status_code=404, detail="Employee not found.")
    updated = await OffboardingService.initiate_offboarding(
        db, employee, payload.exit_date
    )
    return await OffboardingService.assess_and_persist_exit_risk(db, updated)


@router.post(
    "/employees/{employee_id}/assess-risk",
    response_model=ExitRiskAssessmentResponse,
)
async def assess_exit_risk(
    employee_id: UUID, db: AsyncSession = Depends(get_db)
) -> ExitRiskAssessmentResponse:
    """Recompute continuity & security exit risk score with structured reasons."""
    employee = await OffboardingService.get_employee_with_assets(db, employee_id)
    if employee is None:
        raise HTTPException(status_code=404, detail="Employee not found.")
    return await OffboardingService.assess_and_persist_exit_risk(db, employee)


@router.post("/assets/{asset_id}/revoke")
async def revoke_asset(
    asset_id: UUID, db: AsyncSession = Depends(get_db)
) -> dict[str, object]:
    """Revoke an asset/IAM item and immediately recalculate employee exit risk."""
    outcome = await OffboardingService.revoke_asset(db, asset_id)
    if outcome is None:
        raise HTTPException(status_code=404, detail="Asset record not found.")
    asset, assessment = outcome
    return {
        "revoked_asset": RevocationItemResponse.model_validate(asset),
        "updated_assessment": assessment,
    }


@router.post("/employees/{employee_id}/complete-exit")
async def complete_exit(
    employee_id: UUID, db: AsyncSession = Depends(get_db)
) -> dict[str, str]:
    """Finalize EXITED stage once zero unrevoked ADMIN permissions remain."""
    employee = await OffboardingService.get_employee_with_assets(db, employee_id)
    if employee is None:
        raise HTTPException(status_code=404, detail="Employee not found.")
    ok, message = await OffboardingService.complete_zero_leakage_exit(db, employee)
    if not ok:
        raise HTTPException(status_code=400, detail=message)
    return {"employee_id": str(employee.id), "status": "EXITED", "message": message}
