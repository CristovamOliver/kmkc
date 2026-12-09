from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import func, select, text
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.modules.reports.models import FiscalReport

REPORT_QUEUE_CHANNEL = "report_jobs"


class ReportRepository:
    """Data access layer and durable PostgreSQL queue operations for fiscal reports."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    def _is_postgres(self) -> bool:
        bind = self.session.bind
        return bool(bind is not None and bind.dialect.name == "postgresql")

    async def create(self, report: FiscalReport) -> FiscalReport:
        self.session.add(report)
        await self.session.flush()
        return report

    async def notify_worker(self, report_id: UUID) -> None:
        """Emit PostgreSQL NOTIFY (delivered only on COMMIT) to wake idle workers immediately."""
        if not self._is_postgres():
            return
        await self.session.execute(
            text("SELECT pg_notify(:channel, :payload)"),
            {"channel": REPORT_QUEUE_CHANNEL, "payload": str(report_id)},
        )

    async def claim_next_pending(self) -> FiscalReport | None:
        """Atomically claim the oldest PENDING report job using FOR UPDATE SKIP LOCKED."""
        stmt = (
            select(FiscalReport)
            .where(FiscalReport.status == "PENDING")
            .order_by(FiscalReport.created_at.asc())
            .limit(1)
        )
        if self._is_postgres():
            stmt = stmt.with_for_update(skip_locked=True)

        report = (await self.session.execute(stmt)).scalar_one_or_none()
        if not report:
            return None

        report.status = "PROCESSING"
        report.started_at = datetime.now(UTC)
        report.attempts = (report.attempts or 0) + 1
        report.error_message = None
        await self.session.flush()
        return report

    async def recover_stale_processing(
        self, cutoff: datetime, max_attempts: int = 3
    ) -> tuple[int, int]:
        """Recover jobs stuck in PROCESSING (e.g. after worker crash)."""
        stmt = select(FiscalReport).where(
            FiscalReport.status == "PROCESSING",
            FiscalReport.started_at.is_not(None),
            FiscalReport.started_at < cutoff,
        )
        if self._is_postgres():
            stmt = stmt.with_for_update(skip_locked=True)

        stale_jobs = list((await self.session.execute(stmt)).scalars().all())
        requeued = 0
        failed = 0
        now = datetime.now(UTC)

        for job in stale_jobs:
            if (job.attempts or 0) < max_attempts:
                job.status = "PENDING"
                job.started_at = None
                job.error_message = "Reenfileirado automaticamente após interrupção do worker."
                requeued += 1
            else:
                job.status = "FAILED"
                job.completed_at = now
                job.error_message = "Tempo limite excedido durante o processamento do relatório."
                failed += 1

        if stale_jobs:
            await self.session.flush()
        return requeued, failed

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
