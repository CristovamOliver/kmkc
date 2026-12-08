from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.modules.reports.models import FiscalReport


class ReportRepository:
    """Data access layer for persisted fiscal reports."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def create(self, report: FiscalReport) -> FiscalReport:
        self.session.add(report)
        await self.session.flush()
        return report

    async def get_by_id(self, report_id: UUID, unit_id: UUID | None = None) -> FiscalReport | None:
        stmt = (
            select(FiscalReport)
            .where(FiscalReport.id == report_id)
            .options(selectinload(FiscalReport.generator))
        )
        if unit_id is not None:
            stmt = stmt.where(FiscalReport.unit_id == unit_id)
        return (await self.session.execute(stmt)).scalar_one_or_none()

    async def list_paginated(
        self, unit_id: UUID, page: int = 1, page_size: int = 20
    ) -> tuple[list[FiscalReport], int]:
        total = (
            await self.session.execute(
                select(func.count(FiscalReport.id)).where(FiscalReport.unit_id == unit_id)
            )
        ).scalar_one()

        stmt = (
            select(FiscalReport)
            .where(FiscalReport.unit_id == unit_id)
            .options(selectinload(FiscalReport.generator))
            .order_by(FiscalReport.created_at.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        items = list((await self.session.execute(stmt)).scalars().all())
        return items, total

    async def list_by_ids(self, report_ids: list[UUID], unit_id: UUID) -> list[FiscalReport]:
        if not report_ids:
            return []
        stmt = select(FiscalReport).where(
            FiscalReport.unit_id == unit_id,
            FiscalReport.id.in_(report_ids),
        )
        return list((await self.session.execute(stmt)).scalars().all())

    async def list_all_for_unit(self, unit_id: UUID) -> list[FiscalReport]:
        stmt = select(FiscalReport).where(FiscalReport.unit_id == unit_id)
        return list((await self.session.execute(stmt)).scalars().all())

    async def delete_many(self, reports: list[FiscalReport]) -> None:
        for report in reports:
            await self.session.delete(report)
        await self.session.flush()
