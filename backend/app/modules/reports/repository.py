from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import select, text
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

    async def cleanup_old_reports(self, cutoff: datetime) -> list[str]:
        """Delete completed/failed report rows older than cutoff and return their storage paths."""
        stmt = select(FiscalReport).where(
            FiscalReport.status.in_(("COMPLETED", "FAILED")),
            FiscalReport.created_at < cutoff,
        )
        expired = list((await self.session.execute(stmt)).scalars().all())
        storage_paths = [r.storage_path for r in expired if r.storage_path]
        for report in expired:
            await self.session.delete(report)
        if expired:
            await self.session.flush()
        return storage_paths

    async def get_by_id(self, report_id: UUID) -> FiscalReport | None:
        stmt = (
            select(FiscalReport)
            .where(FiscalReport.id == report_id)
            .options(selectinload(FiscalReport.generator))
        )
        return (await self.session.execute(stmt)).scalar_one_or_none()
