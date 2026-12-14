import asyncio
import logging
import os
import signal
from datetime import UTC, datetime, timedelta
from uuid import UUID

import asyncpg

from app.core.config import get_settings
from app.core.database import AsyncSessionFactory, engine
from app.core.logging import configure_logging
from app.modules.fiscal_parties.models import FiscalParty  # noqa: F401
from app.modules.invoices.models import Invoice, InvoiceFile, InvoiceStatusHistory  # noqa: F401
from app.modules.notifications.models import Notification  # noqa: F401
from app.modules.reports.models import FiscalReport  # noqa: F401
from app.modules.reports.repository import REPORT_QUEUE_CHANNEL, ReportRepository
from app.modules.users.models import (  # noqa: F401
    Permission,
    Role,
    RolePermission,
    User,
    UserPermission,
)
from app.shared.storage import LocalFileStorage
from app.worker.report_processor import MAX_REPORT_ATTEMPTS, execute_report_job

logger = logging.getLogger("kmkc.worker.main")

POLL_INTERVAL_SECONDS = float(os.environ.get("WORKER_POLL_INTERVAL_SECONDS", "2.0"))
WORKER_CONCURRENCY = max(1, int(os.environ.get("WORKER_CONCURRENCY", "2")))
STALE_JOB_MINUTES = max(1, int(os.environ.get("WORKER_STALE_JOB_MINUTES", "10")))
REPORT_RETENTION_DAYS = max(1, int(os.environ.get("WORKER_REPORT_RETENTION_DAYS", "30")))
STALE_SWEEP_INTERVAL_SECONDS = 60.0
CLEANUP_INTERVAL_SECONDS = 3600.0


class ReportWorkerRunner:
    """Dedicated asynchronous worker consuming PostgreSQL report jobs via LISTEN/NOTIFY + SKIP LOCKED."""

    def __init__(self) -> None:
        self.shutdown_event = asyncio.Event()
        self.wakeup_event = asyncio.Event()
        self.active_tasks: set[asyncio.Task[None]] = set()
        self.semaphore = asyncio.Semaphore(WORKER_CONCURRENCY)
        self.listen_conn: asyncpg.Connection | None = None
        self.storage = LocalFileStorage()

    def request_shutdown(self) -> None:
        logger.info("Shutdown signal received; draining active report jobs...")
        self.shutdown_event.set()
        self.wakeup_event.set()

    def _on_pg_notify(
        self,
        _conn: asyncpg.Connection,
        _pid: int,
        channel: str,
        payload: str,
    ) -> None:
        logger.debug("Received NOTIFY on %s: %s", channel, payload)
        self.wakeup_event.set()

    async def _ensure_listener(self) -> None:
        if self.listen_conn is not None and not self.listen_conn.is_closed():
            return
        settings = get_settings()
        dsn = settings.database_url.replace("postgresql+asyncpg://", "postgresql://")
        try:
            self.listen_conn = await asyncpg.connect(dsn)
            await self.listen_conn.add_listener(REPORT_QUEUE_CHANNEL, self._on_pg_notify)
            logger.info("Listening on PostgreSQL channel '%s'.", REPORT_QUEUE_CHANNEL)
        except Exception as exc:
            logger.warning(
                "Could not establish PostgreSQL LISTEN connection (%s); falling back to polling.",
                exc,
            )
            self.listen_conn = None

    async def _close_listener(self) -> None:
        if self.listen_conn is not None and not self.listen_conn.is_closed():
            try:
                await self.listen_conn.remove_listener(REPORT_QUEUE_CHANNEL, self._on_pg_notify)
                await self.listen_conn.close()
            except Exception:
                pass
        self.listen_conn = None

    async def _claim_one(self) -> UUID | None:
        async with AsyncSessionFactory() as session:
            repo = ReportRepository(session)
            claimed = await repo.claim_next_pending()
            if not claimed:
                return None
            report_id = claimed.id
            await session.commit()
            return report_id

    async def _run_job(self, report_id: UUID) -> None:
        try:
            async with AsyncSessionFactory() as session:
                await execute_report_job(session, report_id, storage=self.storage)
        finally:
            self.semaphore.release()
            self.wakeup_event.set()

    async def _sweep_stale_jobs(self) -> None:
        cutoff = datetime.now(UTC) - timedelta(minutes=STALE_JOB_MINUTES)
        try:
            async with AsyncSessionFactory() as session:
                requeued, failed = await ReportRepository(session).recover_stale_processing(
                    cutoff=cutoff, max_attempts=MAX_REPORT_ATTEMPTS
                )
                if requeued or failed:
                    await session.commit()
                    logger.warning(
                        "Stale job sweep recovered %d requeued and %d permanently failed jobs.",
                        requeued,
                        failed,
                    )
                    if requeued:
                        self.wakeup_event.set()
        except Exception as exc:
            logger.warning("Stale job sweep failed: %s", exc)

    async def _cleanup_expired_reports(self) -> None:
        cutoff = datetime.now(UTC) - timedelta(days=REPORT_RETENTION_DAYS)
        try:
            async with AsyncSessionFactory() as session:
                storage_paths = await ReportRepository(session).cleanup_old_reports(cutoff=cutoff)
                if storage_paths:
                    await session.commit()
                    for path in storage_paths:
                        self.storage.delete_if_exists(path)
                    logger.info(
                        "Cleaned up %d expired report files older than %d days.",
                        len(storage_paths),
                        REPORT_RETENTION_DAYS,
                    )
        except Exception as exc:
            logger.warning("Expired report cleanup failed: %s", exc)

    async def run_forever(self) -> None:
        logger.info(
            "Starting KMKC report worker (concurrency=%d, poll_interval=%.1fs).",
            WORKER_CONCURRENCY,
            POLL_INTERVAL_SECONDS,
        )
        loop = asyncio.get_running_loop()

        try:
            await self._sweep_stale_jobs()
            await self._cleanup_expired_reports()
            last_sweep = loop.time()
            last_cleanup = last_sweep

            while not self.shutdown_event.is_set():
                await self._ensure_listener()

                now_mono = loop.time()
                if now_mono - last_sweep >= STALE_SWEEP_INTERVAL_SECONDS:
                    await self._sweep_stale_jobs()
                    last_sweep = now_mono
                if now_mono - last_cleanup >= CLEANUP_INTERVAL_SECONDS:
                    await self._cleanup_expired_reports()
                    last_cleanup = now_mono

                self.wakeup_event.clear()

                while not self.shutdown_event.is_set() and not self.semaphore.locked():
                    await self.semaphore.acquire()
                    try:
                        report_id = await self._claim_one()
                    except Exception as exc:
                        self.semaphore.release()
                        logger.error("Error claiming pending report job: %s", exc)
                        break

                    if report_id is None:
                        self.semaphore.release()
                        break

                    task = asyncio.create_task(self._run_job(report_id), name=f"report-{report_id}")
                    self.active_tasks.add(task)
                    task.add_done_callback(self.active_tasks.discard)

                if self.shutdown_event.is_set():
                    break

                try:
                    await asyncio.wait_for(self.wakeup_event.wait(), timeout=POLL_INTERVAL_SECONDS)
                except TimeoutError:
                    pass
        finally:
            if self.active_tasks:
                logger.info("Waiting for %d in-flight report job(s) to finish...", len(self.active_tasks))
                await asyncio.gather(*self.active_tasks, return_exceptions=True)
            await self._close_listener()
            await engine.dispose()
            logger.info("KMKC report worker stopped cleanly.")


async def main() -> None:
    configure_logging()
    runner = ReportWorkerRunner()
    loop = asyncio.get_running_loop()

    for sig in (signal.SIGTERM, signal.SIGINT):
        try:
            loop.add_signal_handler(sig, runner.request_shutdown)
        except NotImplementedError:
            pass

    await runner.run_forever()


if __name__ == "__main__":
    asyncio.run(main())
