"""Database query and mutation service stubs for Module 3 (M3)."""

from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.models import AssetAndAccess, Employee, LifecycleStage, OnboardingTask


class OnboardingService:
    """Service layer querying Employee, OnboardingTask, and AssetAndAccess tables."""

    @staticmethod
    async def list_preboarding_employees(db: AsyncSession) -> list[Employee]:
        """Fetch all employees currently in PREBOARDING stage."""
        result = await db.execute(
            select(Employee).where(
                Employee.lifecycle_stage == LifecycleStage.PREBOARDING.value
            )
        )
        return list(result.scalars().all())

    @staticmethod
    async def list_tasks_for_employee(
        db: AsyncSession, employee_id: UUID
    ) -> list[OnboardingTask]:
        """Return onboarding tasks ordered by due date."""
        result = await db.execute(
            select(OnboardingTask)
            .where(OnboardingTask.employee_id == employee_id)
            .order_by(OnboardingTask.due_date.asc())
        )
        return list(result.scalars().all())

    @staticmethod
    async def list_assets_for_employee(
        db: AsyncSession, employee_id: UUID
    ) -> list[AssetAndAccess]:
        """Return hardware and access assets linked to an employee."""
        result = await db.execute(
            select(AssetAndAccess).where(AssetAndAccess.employee_id == employee_id)
        )
        return list(result.scalars().all())
