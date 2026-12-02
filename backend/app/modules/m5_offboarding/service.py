"""Database query and mutation service stubs for Module 5 (M5)."""

from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.models import AssetAndAccess, Employee, LifecycleStage


class OffboardingService:
    """Service layer managing reverse-provisioning across Employee & AssetAndAccess."""

    @staticmethod
    async def list_offboarding_employees(db: AsyncSession) -> list[Employee]:
        """Return employees in OFFBOARDING or EXITED stages."""
        result = await db.execute(
            select(Employee).where(
                Employee.lifecycle_stage.in_(
                    [LifecycleStage.OFFBOARDING.value, LifecycleStage.EXITED.value]
                )
            )
        )
        return list(result.scalars().all())

    @staticmethod
    async def list_unrevoked_assets(
        db: AsyncSession, employee_id: UUID
    ) -> list[AssetAndAccess]:
        """Fetch all hardware, SaaS, IAM, and repo records not yet REVOKED."""
        result = await db.execute(
            select(AssetAndAccess).where(
                AssetAndAccess.employee_id == employee_id,
                AssetAndAccess.status != "REVOKED",
            )
        )
        return list(result.scalars().all())
