"""Database query and mutation service for Module 5 (Offboarding)."""

from datetime import date
from uuid import UUID

from sqlalchemy import case, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.models import AssetAndAccess, AssetStatus, Employee, LifecycleStage
from app.modules.m5_offboarding.exit_scorer import score_exit_risk
from app.modules.m5_offboarding.schemas import (
    ExitRiskAssessmentResponse,
    OffboardingEmployeeBundleResponse,
    RevocationItemResponse,
)


class OffboardingService:
    """Service layer managing reverse-provisioning across Employee & AssetAndAccess."""

    @staticmethod
    def _sort_assets(assets: list[AssetAndAccess]) -> list[AssetAndAccess]:
        """Prioritize unrevoked ADMIN items first, then unrevoked STANDARD, then REVOKED."""
        return sorted(
            assets,
            key=lambda a: (
                1 if a.status == AssetStatus.REVOKED.value else 0,
                0 if a.privilege_level == "ADMIN" else 1,
                a.item_type,
                a.item_name,
            ),
        )

    @staticmethod
    async def list_employees_for_offboarding(
        db: AsyncSession,
    ) -> list[OffboardingEmployeeBundleResponse]:
        """Return OFFBOARDING, ACTIVE, and EXITED employees sorted by exit urgency."""
        stage_order = case(
            (Employee.lifecycle_stage == LifecycleStage.OFFBOARDING.value, 0),
            (Employee.lifecycle_stage == LifecycleStage.ACTIVE.value, 1),
            else_=2,
        )
        result = await db.execute(
            select(Employee)
            .where(
                Employee.lifecycle_stage.in_(
                    [
                        LifecycleStage.OFFBOARDING.value,
                        LifecycleStage.ACTIVE.value,
                        LifecycleStage.EXITED.value,
                    ]
                )
            )
            .options(selectinload(Employee.assets_and_access))
            .order_by(stage_order, Employee.exit_risk_score.desc(), Employee.name.asc())
        )
        employees = list(result.scalars().all())
        bundles: list[OffboardingEmployeeBundleResponse] = []
        for emp in employees:
            sorted_assets = OffboardingService._sort_assets(
                list(emp.assets_and_access or [])
            )
            bundles.append(
                OffboardingEmployeeBundleResponse(
                    id=emp.id,
                    employee_code=emp.employee_code,
                    name=emp.name,
                    email=emp.email,
                    department=emp.department,
                    role_title=emp.role_title,
                    seniority=emp.seniority,
                    is_remote=emp.is_remote,
                    start_date=emp.start_date,
                    exit_date=emp.exit_date,
                    lifecycle_stage=emp.lifecycle_stage,
                    exit_risk_score=emp.exit_risk_score,
                    exit_risk_reasons=dict(emp.exit_risk_reasons or {}),
                    assets_and_access=[
                        RevocationItemResponse.model_validate(a) for a in sorted_assets
                    ],
                )
            )
        return bundles

    @staticmethod
    async def get_employee_with_assets(
        db: AsyncSession, employee_id: UUID
    ) -> Employee | None:
        """Fetch an employee with their provisioned/revoked assets."""
        result = await db.execute(
            select(Employee)
            .where(Employee.id == employee_id)
            .options(selectinload(Employee.assets_and_access))
        )
        return result.scalar_one_or_none()

    @staticmethod
    async def assess_and_persist_exit_risk(
        db: AsyncSession, employee: Employee
    ) -> ExitRiskAssessmentResponse:
        """Score exit security + continuity risk and persist reasons on Employee."""
        emp_dict = {
            "start_date": employee.start_date,
            "seniority": employee.seniority,
            "is_remote": bool(employee.is_remote),
            "exit_date": employee.exit_date,
            "lifecycle_stage": employee.lifecycle_stage,
        }
        assets = list(employee.assets_and_access or [])
        asset_dicts = [
            {
                "item_type": a.item_type,
                "item_name": a.item_name,
                "privilege_level": a.privilege_level,
                "status": a.status,
            }
            for a in assets
        ]
        result = score_exit_risk(emp_dict, asset_dicts)
        unrevoked_count = sum(
            1 for a in assets if a.status != AssetStatus.REVOKED.value
        )
        admin_unrevoked_count = sum(
            1
            for a in assets
            if a.status != AssetStatus.REVOKED.value and a.privilege_level == "ADMIN"
        )

        employee.exit_risk_score = float(result["exit_risk_score"])
        employee.exit_risk_reasons = {
            "risk_tier": result["risk_tier"],
            "reasons": result["reasons"],
            "recommendations": result.get("recommendations", []),
        }
        await db.commit()
        await db.refresh(employee)

        return ExitRiskAssessmentResponse(
            employee_id=employee.id,
            exit_risk_score=employee.exit_risk_score,
            risk_tier=result["risk_tier"],
            reasons=result["reasons"],
            unrevoked_count=unrevoked_count,
            admin_unrevoked_count=admin_unrevoked_count,
        )

    @staticmethod
    async def initiate_offboarding(
        db: AsyncSession, employee: Employee, exit_date: date
    ) -> Employee:
        """Transition an employee into OFFBOARDING and compute initial exit risk."""
        employee.lifecycle_stage = LifecycleStage.OFFBOARDING.value
        employee.exit_date = exit_date
        await db.commit()
        refreshed = await OffboardingService.get_employee_with_assets(db, employee.id)
        assert refreshed is not None
        await OffboardingService.assess_and_persist_exit_risk(db, refreshed)
        return (
            await OffboardingService.get_employee_with_assets(db, employee.id)
            or refreshed
        )

    @staticmethod
    async def revoke_asset(
        db: AsyncSession, asset_id: UUID
    ) -> tuple[AssetAndAccess, ExitRiskAssessmentResponse] | None:
        """Mark an AssetAndAccess item REVOKED and recalculate exit risk."""
        asset = await db.get(AssetAndAccess, asset_id)
        if asset is None:
            return None

        asset.status = AssetStatus.REVOKED.value
        await db.commit()

        employee = await OffboardingService.get_employee_with_assets(
            db, asset.employee_id
        )
        assert employee is not None
        assessment = await OffboardingService.assess_and_persist_exit_risk(
            db, employee
        )
        await db.refresh(asset)
        return asset, assessment

    @staticmethod
    async def complete_zero_leakage_exit(
        db: AsyncSession, employee: Employee
    ) -> tuple[bool, str]:
        """Complete exit only when zero unrevoked ADMIN items remain."""
        unrevoked_admin = [
            a.item_name
            for a in (employee.assets_and_access or [])
            if a.status != AssetStatus.REVOKED.value and a.privilege_level == "ADMIN"
        ]
        if unrevoked_admin:
            return (
                False,
                f"Cannot complete exit: revoke ADMIN access first ({', '.join(unrevoked_admin)}).",
            )

        employee.lifecycle_stage = LifecycleStage.EXITED.value
        await db.commit()
        await OffboardingService.assess_and_persist_exit_risk(db, employee)
        return True, "Employee marked EXITED with zero ADMIN leakage."
