"""FastAPI router for Module 3: AI New-Hire Readiness & Onboarding."""

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.modules.m3_onboarding.schemas import (
    AssetAndAccessResponse,
    AssetStatusUpdateRequest,
    Day1RiskPredictionResponse,
    EmployeeOnboardingDetailResponse,
    HardwareAccessKitRecommendation,
    OnboardingTaskResponse,
    OnboardingTaskUpdateRequest,
    ProvisionKitRequest,
)
from app.modules.m3_onboarding.service import OnboardingService

router = APIRouter(tags=["M3 - Onboarding & Readiness"])


@router.get("/ping")
async def ping() -> dict[str, str]:
    """Health and module readiness probe for Module 3."""
    return {"module": "m3_onboarding", "status": "ready"}


@router.get("/employees", response_model=list[EmployeeOnboardingDetailResponse])
async def list_onboarding_employees(
    db: AsyncSession = Depends(get_db),
) -> list[EmployeeOnboardingDetailResponse]:
    """List PREBOARDING and ACTIVE employees with onboarding tasks and assets."""
    employees = await OnboardingService.list_onboarding_employees(db)
    return [EmployeeOnboardingDetailResponse.model_validate(emp) for emp in employees]


@router.post(
    "/employees/{employee_id}/predict-risk",
    response_model=Day1RiskPredictionResponse,
)
async def predict_employee_day1_risk(
    employee_id: UUID, db: AsyncSession = Depends(get_db)
) -> Day1RiskPredictionResponse:
    """Run XGBoost + SHAP Day-1 delay risk prediction and persist to Employee."""
    employee = await OnboardingService.get_employee_with_details(db, employee_id)
    if employee is None:
        raise HTTPException(status_code=404, detail="Employee not found.")
    return await OnboardingService.predict_and_persist_risk(db, employee)


@router.get(
    "/employees/{employee_id}/recommend-kit",
    response_model=HardwareAccessKitRecommendation,
)
async def recommend_employee_kit(
    employee_id: UUID, db: AsyncSession = Depends(get_db)
) -> HardwareAccessKitRecommendation:
    """Recommend hardware, SaaS, IAM, and repo access via KNN peer matching."""
    employee = await OnboardingService.get_employee_with_details(db, employee_id)
    if employee is None:
        raise HTTPException(status_code=404, detail="Employee not found.")
    return await OnboardingService.recommend_kit_for_employee(db, employee)


@router.post(
    "/employees/{employee_id}/provision-kit",
    response_model=EmployeeOnboardingDetailResponse,
)
async def provision_employee_kit(
    employee_id: UUID,
    payload: ProvisionKitRequest,
    db: AsyncSession = Depends(get_db),
) -> EmployeeOnboardingDetailResponse:
    """Provision recommended hardware/access items and recalculate Day-1 risk."""
    employee = await OnboardingService.get_employee_with_details(db, employee_id)
    if employee is None:
        raise HTTPException(status_code=404, detail="Employee not found.")
    updated = await OnboardingService.provision_kit(db, employee, payload.items)
    return EmployeeOnboardingDetailResponse.model_validate(updated)


@router.post(
    "/employees/{employee_id}/activate",
    response_model=EmployeeOnboardingDetailResponse,
)
async def activate_employee(
    employee_id: UUID, db: AsyncSession = Depends(get_db)
) -> EmployeeOnboardingDetailResponse:
    """Transition an onboarding employee from PREBOARDING to ACTIVE."""
    employee = await OnboardingService.get_employee_with_details(db, employee_id)
    if employee is None:
        raise HTTPException(status_code=404, detail="Employee not found.")
    updated = await OnboardingService.activate_employee(db, employee)
    return EmployeeOnboardingDetailResponse.model_validate(updated)


@router.patch("/tasks/{task_id}", response_model=OnboardingTaskResponse)
async def update_onboarding_task(
    task_id: UUID,
    payload: OnboardingTaskUpdateRequest,
    db: AsyncSession = Depends(get_db),
) -> OnboardingTaskResponse:
    """Update onboarding task status and refresh employee Day-1 risk."""
    task = await OnboardingService.update_task_status(db, task_id, payload.status)
    if task is None:
        raise HTTPException(status_code=404, detail="Onboarding task not found.")
    return OnboardingTaskResponse.model_validate(task)


@router.patch("/assets/{asset_id}", response_model=AssetAndAccessResponse)
async def update_asset_status(
    asset_id: UUID,
    payload: AssetStatusUpdateRequest,
    db: AsyncSession = Depends(get_db),
) -> AssetAndAccessResponse:
    """Update asset provisioning status and refresh employee Day-1 risk."""
    asset = await OnboardingService.update_asset_status(db, asset_id, payload.status)
    if asset is None:
        raise HTTPException(status_code=404, detail="Asset record not found.")
    return AssetAndAccessResponse.model_validate(asset)
