"""Database query and mutation service for Module 3 (Onboarding & Readiness)."""

from datetime import date
from uuid import UUID

from sqlalchemy import case, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.models import (
    AssetAndAccess,
    AssetItemType,
    AssetStatus,
    Employee,
    LifecycleStage,
    OnboardingTask,
    TaskOwnerTeam,
    TaskStatus,
)
from app.modules.m3_onboarding.risk_engine import (
    predict_day1_delay_risk,
    recommend_onboarding_kit,
)
from app.modules.m3_onboarding.schemas import (
    Day1RiskPredictionResponse,
    HardwareAccessKitRecommendation,
    ProvisionKitItemRequest,
    RecommendedKitItem,
    ShapFeatureReason,
)


class OnboardingService:
    """Service layer querying Employee, OnboardingTask, and AssetAndAccess tables."""

    @staticmethod
    async def list_onboarding_employees(db: AsyncSession) -> list[Employee]:
        """Fetch PREBOARDING and ACTIVE employees with tasks and assets loaded."""
        stage_priority = case(
            (Employee.lifecycle_stage == LifecycleStage.PREBOARDING.value, 0),
            else_=1,
        )
        result = await db.execute(
            select(Employee)
            .where(
                Employee.lifecycle_stage.in_(
                    [LifecycleStage.PREBOARDING.value, LifecycleStage.ACTIVE.value]
                )
            )
            .options(
                selectinload(Employee.onboarding_tasks),
                selectinload(Employee.assets_and_access),
            )
            .order_by(stage_priority, Employee.day1_risk_score.desc(), Employee.start_date.asc())
        )
        return list(result.scalars().all())

    @staticmethod
    async def get_employee_with_details(
        db: AsyncSession, employee_id: UUID
    ) -> Employee | None:
        """Fetch a single employee with onboarding tasks and assets loaded."""
        result = await db.execute(
            select(Employee)
            .where(Employee.id == employee_id)
            .options(
                selectinload(Employee.onboarding_tasks),
                selectinload(Employee.assets_and_access),
            )
        )
        return result.scalar_one_or_none()

    @staticmethod
    def _build_risk_features(employee: Employee) -> dict[str, object]:
        """Compute engineered feature dict expected by risk_engine.predict_day1_delay_risk."""
        days_until_start = (employee.start_date - date.today()).days
        tasks = list(employee.onboarding_tasks or [])
        assets = list(employee.assets_and_access or [])

        pending_hardware_count = sum(
            1
            for a in assets
            if a.item_type == AssetItemType.HARDWARE.value
            and a.status == AssetStatus.REQUESTED.value
        )
        sla_breached_count = sum(
            1
            for t in tasks
            if t.sla_breached and t.status != TaskStatus.COMPLETED.value
        )
        incomplete_it_tasks = sum(
            1
            for t in tasks
            if t.owner_team == TaskOwnerTeam.IT.value
            and t.status != TaskStatus.COMPLETED.value
        )
        incomplete_hr_tasks = sum(
            1
            for t in tasks
            if t.owner_team == TaskOwnerTeam.HR.value
            and t.status != TaskStatus.COMPLETED.value
        )

        return {
            "days_until_start": days_until_start,
            "is_remote": bool(employee.is_remote),
            "pending_hardware_count": pending_hardware_count,
            "sla_breached_count": sla_breached_count,
            "incomplete_it_tasks": incomplete_it_tasks,
            "incomplete_hr_tasks": incomplete_hr_tasks,
        }

    @staticmethod
    async def predict_and_persist_risk(
        db: AsyncSession, employee: Employee
    ) -> Day1RiskPredictionResponse:
        """Run Developer B's XGBoost + SHAP engine and persist results on Employee."""
        features = OnboardingService._build_risk_features(employee)
        prediction = predict_day1_delay_risk(features)

        employee.day1_risk_score = float(prediction["day1_risk_score"])
        employee.day1_shap_reasons = {
            "risk_tier": prediction["risk_tier"],
            "top_factors": prediction["top_factors"],
        }
        await db.commit()
        await db.refresh(employee)

        return Day1RiskPredictionResponse(
            employee_id=employee.id,
            day1_risk_score=employee.day1_risk_score,
            risk_tier=str(prediction["risk_tier"]),
            top_factors=[
                ShapFeatureReason(**factor) for factor in prediction["top_factors"]
            ],
        )

    @staticmethod
    async def recommend_kit_for_employee(
        db: AsyncSession, employee: Employee
    ) -> HardwareAccessKitRecommendation:
        """Load ACTIVE peer employees and run Developer B's KNN kit recommender."""
        peers_result = await db.execute(
            select(Employee)
            .where(
                Employee.lifecycle_stage == LifecycleStage.ACTIVE.value,
                Employee.id != employee.id,
            )
            .options(selectinload(Employee.assets_and_access))
        )
        peers = list(peers_result.scalars().all())

        peer_history = [
            {
                "department": peer.department,
                "role_title": peer.role_title,
                "seniority": peer.seniority,
                "is_remote": bool(peer.is_remote),
                "assets": [
                    {
                        "item_type": asset.item_type,
                        "item_name": asset.item_name,
                        "privilege_level": asset.privilege_level,
                        "status": asset.status,
                    }
                    for asset in (peer.assets_and_access or [])
                ],
            }
            for peer in peers
        ]

        target_profile = {
            "department": employee.department,
            "role_title": employee.role_title,
            "seniority": employee.seniority,
            "is_remote": bool(employee.is_remote),
        }

        recommendations = recommend_onboarding_kit(target_profile, peer_history)
        return HardwareAccessKitRecommendation(
            employee_id=employee.id,
            peer_cluster=f"{employee.department} / {employee.role_title} / {employee.seniority}",
            peer_count=len(peer_history),
            recommended_items=[RecommendedKitItem(**item) for item in recommendations],
        )

    @staticmethod
    async def provision_kit(
        db: AsyncSession,
        employee: Employee,
        items: list[ProvisionKitItemRequest],
    ) -> Employee:
        """Provision or add AssetAndAccess rows and recalculate Day-1 risk."""
        existing_by_key = {
            (asset.item_type, asset.item_name.lower()): asset
            for asset in (employee.assets_and_access or [])
        }

        for item in items:
            key = (item.item_type, item.item_name.strip().lower())
            existing = existing_by_key.get(key)
            if existing is not None:
                existing.status = AssetStatus.PROVISIONED.value
                existing.privilege_level = item.privilege_level
            else:
                db.add(
                    AssetAndAccess(
                        employee_id=employee.id,
                        item_type=item.item_type,
                        item_name=item.item_name.strip(),
                        privilege_level=item.privilege_level,
                        status=AssetStatus.PROVISIONED.value,
                    )
                )

        await db.commit()
        refreshed = await OnboardingService.get_employee_with_details(db, employee.id)
        assert refreshed is not None
        await OnboardingService.predict_and_persist_risk(db, refreshed)
        return (await OnboardingService.get_employee_with_details(db, employee.id)) or refreshed

    @staticmethod
    async def update_task_status(
        db: AsyncSession, task_id: UUID, new_status: str
    ) -> OnboardingTask | None:
        """Update an onboarding task status and recalculate parent employee risk."""
        task = await db.get(OnboardingTask, task_id)
        if task is None:
            return None

        task.status = new_status
        task.sla_breached = (
            False
            if new_status == TaskStatus.COMPLETED.value
            else task.due_date < date.today()
        )
        await db.commit()

        employee = await OnboardingService.get_employee_with_details(
            db, task.employee_id
        )
        if employee is not None:
            await OnboardingService.predict_and_persist_risk(db, employee)

        await db.refresh(task)
        return task

    @staticmethod
    async def update_asset_status(
        db: AsyncSession, asset_id: UUID, new_status: str
    ) -> AssetAndAccess | None:
        """Update an asset status and recalculate parent employee Day-1 risk."""
        asset = await db.get(AssetAndAccess, asset_id)
        if asset is None:
            return None

        asset.status = new_status
        await db.commit()

        employee = await OnboardingService.get_employee_with_details(
            db, asset.employee_id
        )
        if employee is not None:
            await OnboardingService.predict_and_persist_risk(db, employee)

        await db.refresh(asset)
        return asset

    @staticmethod
    async def activate_employee(
        db: AsyncSession, employee: Employee
    ) -> Employee:
        """Transition a PREBOARDING employee into ACTIVE lifecycle stage."""
        employee.lifecycle_stage = LifecycleStage.ACTIVE.value
        await db.commit()
        refreshed = await OnboardingService.get_employee_with_details(db, employee.id)
        return refreshed or employee
