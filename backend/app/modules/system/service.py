import asyncio
import logging
import os
import platform
import re
import socket
import time
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from pathlib import Path

import httpx
import psutil
from sqlalchemy import case, func, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.exceptions import NotFoundException, ValidationAppException
from app.modules.invoices.models import Invoice, InvoiceFile
from app.modules.reports.models import FiscalReport
from app.modules.system.schemas import (
    ContainerLogsOut,
    CpuMetricsOut,
    DatabaseTableSizeOut,
    DiskMetricsOut,
    DockerContainerOut,
    DockerOverviewOut,
    InvoiceStatsOut,
    MemoryMetricsOut,
    ServerMetricsOut,
    StorageConsumptionOut,
    SystemOverviewOut,
)

logger = logging.getLogger("kmkc.system")

_CONTAINER_ID_RE = re.compile(r"^[a-zA-Z0-9_.-]{1,128}$")
_MONITORED_TABLES = ("invoices", "invoice_files", "fiscal_reports", "users", "notifications")


def _compute_directory_size(base_dir: Path) -> int:
    if not base_dir.exists():
        return 0
    total = 0
    for root, _, files in os.walk(base_dir):
        for name in files:
            try:
                total += (Path(root) / name).stat().st_size
            except OSError:
                continue
    return total


def _collect_server_metrics() -> ServerMetricsOut:
    settings = get_settings()
    cpu_pct = float(psutil.cpu_percent(interval=0.15))
    try:
        load_1, load_5, load_15 = os.getloadavg()
    except OSError:
        load_1 = load_5 = load_15 = None

    mem = psutil.virtual_memory()
    disks: list[DiskMetricsOut] = []
    seen_stats: set[tuple[int, int]] = set()
    candidates = [("Sistema (/)", "/"), ("Storage (/app/storage)", str(settings.storage_base_dir))]

    for label, path_str in candidates:
        target = Path(path_str)
        if not target.exists():
            continue
        try:
            usage = psutil.disk_usage(str(target))
        except OSError:
            continue
        key = (usage.total, usage.used)
        if key in seen_stats and path_str != "/":
            # Same underlying filesystem; still include if distinct path? Skip duplicate numbers
            continue
        seen_stats.add(key)
        disks.append(
            DiskMetricsOut(
                label=label,
                path=path_str,
                total_bytes=int(usage.total),
                used_bytes=int(usage.used),
                free_bytes=int(usage.free),
                used_percent=round(float(usage.percent), 1),
            )
        )

    uptime_seconds = max(0, int(time.time() - psutil.boot_time()))
    return ServerMetricsOut(
        hostname=socket.gethostname(),
        platform=f"{platform.system()} {platform.release()} ({platform.machine()})",
        uptime_seconds=uptime_seconds,
        cpu=CpuMetricsOut(
            usage_percent=round(cpu_pct, 1),
            cores_logical=psutil.cpu_count(logical=True) or 1,
            cores_physical=psutil.cpu_count(logical=False),
            load_avg_1m=round(load_1, 2) if load_1 is not None else None,
            load_avg_5m=round(load_5, 2) if load_5 is not None else None,
            load_avg_15m=round(load_15, 2) if load_15 is not None else None,
        ),
        memory=MemoryMetricsOut(
            total_bytes=int(mem.total),
            used_bytes=int(mem.used),
            available_bytes=int(mem.available),
            used_percent=round(float(mem.percent), 1),
        ),
        disks=disks,
    )


def _decode_docker_log_stream(raw: bytes) -> list[str]:
    """Decode Docker multiplexed stdout/stderr stream (8-byte header) or plain text logs."""
    if not raw:
        return []
    lines: list[str] = []
    pos = 0
    length = len(raw)

    # Check if payload uses Docker's 8-byte multiplexed frame header
    if length >= 8 and raw[0] in (0, 1, 2) and raw[1:4] == b"\x00\x00\x00":
        chunks: list[bytes] = []
        while pos + 8 <= length:
            stream_type = raw[pos]
            if stream_type not in (0, 1, 2) or raw[pos + 1 : pos + 4] != b"\x00\x00\x00":
                chunks.append(raw[pos:])
                break
            frame_size = int.from_bytes(raw[pos + 4 : pos + 8], "big")
            pos += 8
            chunks.append(raw[pos : pos + frame_size])
            pos += frame_size
        decoded = b"".join(chunks).decode("utf-8", errors="replace")
    else:
        decoded = raw.decode("utf-8", errors="replace")

    for line in decoded.splitlines():
        if line.strip():
            lines.append(line)
    return lines


def _calc_container_cpu_percent(stats: dict) -> float | None:
    try:
        cpu_stats = stats.get("cpu_stats") or {}
        precpu_stats = stats.get("precpu_stats") or {}
        cpu_delta = (cpu_stats.get("cpu_usage", {}).get("total_usage", 0)) - (
            precpu_stats.get("cpu_usage", {}).get("total_usage", 0)
        )
        system_delta = (cpu_stats.get("system_cpu_usage", 0)) - (
            precpu_stats.get("system_cpu_usage", 0)
        )
        online_cpus = cpu_stats.get("online_cpus") or len(
            cpu_stats.get("cpu_usage", {}).get("percpu_usage") or []
        ) or 1
        if system_delta > 0 and cpu_delta >= 0:
            return round((cpu_delta / system_delta) * online_cpus * 100.0, 2)
    except Exception:
        pass
    return None


class SystemMonitorService:
    """Super-admin infrastructure, Docker, and business metrics service."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.settings = get_settings()

    async def _get_invoice_stats(self) -> InvoiceStatsOut:
        now = datetime.now(UTC)
        cutoff_30d = now - timedelta(days=30)

        row = (
            await self.session.execute(
                select(
                    func.count(Invoice.id),
                    func.coalesce(
                        func.sum(case((Invoice.deleted_at.is_(None), 1), else_=0)), 0
                    ),
                    func.coalesce(
                        func.sum(
                            case(
                                ((Invoice.deleted_at.is_(None)) & (Invoice.status == "CANCELLED"), 1),
                                else_=0,
                            )
                        ),
                        0,
                    ),
                    func.coalesce(
                        func.sum(
                            case(
                                ((Invoice.deleted_at.is_(None)) & (Invoice.status == "PAID"), 1),
                                else_=0,
                            )
                        ),
                        0,
                    ),
                    func.coalesce(
                        func.sum(
                            case(
                                ((Invoice.deleted_at.is_(None)) & (Invoice.status == "PENDING"), 1),
                                else_=0,
                            )
                        ),
                        0,
                    ),
                    func.coalesce(
                        func.sum(
                            case(
                                ((Invoice.deleted_at.is_(None)) & (Invoice.operation_type == "INBOUND"), 1),
                                else_=0,
                            )
                        ),
                        0,
                    ),
                    func.coalesce(
                        func.sum(
                            case(
                                ((Invoice.deleted_at.is_(None)) & (Invoice.operation_type == "OUTBOUND"), 1),
                                else_=0,
                            )
                        ),
                        0,
                    ),
                    func.coalesce(
                        func.sum(
                            case(
                                (
                                    (Invoice.deleted_at.is_(None)) & (Invoice.status != "CANCELLED"),
                                    Invoice.total_amount,
                                ),
                                else_=0,
                            )
                        ),
                        Decimal("0.00"),
                    ),
                    func.min(Invoice.created_at),
                    func.coalesce(
                        func.sum(
                            case(
                                ((Invoice.deleted_at.is_(None)) & (Invoice.created_at >= cutoff_30d), 1),
                                else_=0,
                            )
                        ),
                        0,
                    ),
                )
            )
        ).one()

        (
            total_all,
            active_count,
            cancelled_count,
            paid_count,
            pending_count,
            inbound_count,
            outbound_count,
            total_amount,
            first_at,
            last_30d_count,
        ) = row

        if first_at is not None:
            first_utc = first_at if first_at.tzinfo else first_at.replace(tzinfo=UTC)
            days_active = max(1, (now - first_utc).days + 1)
            avg_overall = round(int(active_count) / days_active, 2)
        else:
            avg_overall = 0.0

        avg_30d = round(int(last_30d_count) / 30.0, 2)

        return InvoiceStatsOut(
            total_invoices=int(total_all or 0),
            active_invoices=int(active_count or 0),
            cancelled_invoices=int(cancelled_count or 0),
            paid_invoices=int(paid_count or 0),
            pending_invoices=int(pending_count or 0),
            inbound_invoices=int(inbound_count or 0),
            outbound_invoices=int(outbound_count or 0),
            total_amount=Decimal(str(total_amount or "0.00")),
            avg_per_day_overall=avg_overall,
            avg_per_day_last_30d=avg_30d,
            first_invoice_at=first_at,
        )

    async def _get_storage_consumption(self) -> StorageConsumptionOut:
        file_rows = (
            await self.session.execute(
                select(
                    InvoiceFile.file_type,
                    func.count(InvoiceFile.id),
                    func.coalesce(func.sum(InvoiceFile.file_size_bytes), 0),
                ).group_by(InvoiceFile.file_type)
            )
        ).all()

        pdf_count = pdf_bytes = xml_count = xml_bytes = 0
        for ftype, cnt, size in file_rows:
            if ftype == "PDF":
                pdf_count, pdf_bytes = int(cnt), int(size)
            elif ftype == "XML":
                xml_count, xml_bytes = int(cnt), int(size)

        rep_row = (
            await self.session.execute(
                select(
                    func.count(FiscalReport.id),
                    func.coalesce(func.sum(FiscalReport.file_size_bytes), 0),
                ).where(FiscalReport.status == "COMPLETED")
            )
        ).one()
        reports_count = int(rep_row[0] or 0)
        reports_bytes = int(rep_row[1] or 0)

        storage_disk_bytes = await asyncio.to_thread(
            _compute_directory_size, self.settings.storage_base_dir
        )

        db_total_bytes: int | None = None
        db_tables: list[DatabaseTableSizeOut] = []
        dialect = self.session.bind.dialect.name if self.session.bind else ""
        if dialect == "postgresql":
            try:
                db_total_bytes = int(
                    (
                        await self.session.execute(
                            text("SELECT pg_database_size(current_database())")
                        )
                    ).scalar_one()
                )
                for tbl in _MONITORED_TABLES:
                    size = (
                        await self.session.execute(
                            text("SELECT pg_total_relation_size(:tbl)"), {"tbl": tbl}
                        )
                    ).scalar_one()
                    db_tables.append(DatabaseTableSizeOut(table_name=tbl, total_bytes=int(size)))
            except Exception as exc:
                logger.warning("Could not query PostgreSQL sizes: %s", exc)

        return StorageConsumptionOut(
            pdf_count=pdf_count,
            pdf_bytes=pdf_bytes,
            xml_count=xml_count,
            xml_bytes=xml_bytes,
            reports_count=reports_count,
            reports_bytes=reports_bytes,
            storage_disk_bytes=storage_disk_bytes,
            database_total_bytes=db_total_bytes,
            database_tables=db_tables,
        )

    async def _get_docker_overview(self) -> DockerOverviewOut:
        proxy_url = (self.settings.docker_proxy_url or "").strip().rstrip("/")
        if not proxy_url:
            return DockerOverviewOut(
                available=False,
                error="Proxy Docker (DOCKER_PROXY_URL) não configurado neste ambiente.",
                containers=[],
            )

        try:
            async with httpx.AsyncClient(base_url=proxy_url, timeout=4.0) as client:
                resp = await client.get("/containers/json", params={"all": 1})
                resp.raise_for_status()
                raw_containers: list[dict] = resp.json()

                async def _fetch_stats(cid: str, state: str) -> dict | None:
                    if state != "running":
                        return None
                    try:
                        s_resp = await client.get(
                            f"/containers/{cid}/stats", params={"stream": "false"}
                        )
                        if s_resp.status_code == 200:
                            return s_resp.json()
                    except Exception:
                        return None
                    return None

                stats_list = await asyncio.gather(
                    *[_fetch_stats(c["Id"], c.get("State", "")) for c in raw_containers]
                )

                containers: list[DockerContainerOut] = []
                for c, st in zip(raw_containers, stats_list):
                    names = c.get("Names") or []
                    clean_name = names[0].lstrip("/") if names else c["Id"][:12]
                    created_ts = c.get("Created")
                    created_dt = (
                        datetime.fromtimestamp(created_ts, tz=UTC)
                        if isinstance(created_ts, (int, float))
                        else None
                    )
                    cpu_pct = _calc_container_cpu_percent(st) if st else None
                    mem_usage = mem_limit = mem_pct = None
                    if st and isinstance(st.get("memory_stats"), dict):
                        m = st["memory_stats"]
                        if "usage" in m and "limit" in m and m["limit"]:
                            cache = (m.get("stats") or {}).get("cache", 0) or (
                                m.get("stats") or {}
                            ).get("inactive_file", 0)
                            mem_usage = max(0, int(m["usage"]) - int(cache))
                            mem_limit = int(m["limit"])
                            mem_pct = round((mem_usage / mem_limit) * 100.0, 2)

                    containers.append(
                        DockerContainerOut(
                            id=c["Id"],
                            short_id=c["Id"][:12],
                            name=clean_name,
                            image=c.get("Image", ""),
                            state=c.get("State", "unknown"),
                            status=c.get("Status", ""),
                            created_at=created_dt,
                            cpu_percent=cpu_pct,
                            memory_usage_bytes=mem_usage,
                            memory_limit_bytes=mem_limit,
                            memory_percent=mem_pct,
                        )
                    )

                containers.sort(key=lambda item: item.name)
                return DockerOverviewOut(available=True, containers=containers)
        except Exception as exc:
            logger.warning("Docker proxy unavailable: %s", exc)
            return DockerOverviewOut(
                available=False,
                error=f"Não foi possível consultar os contêineres Docker: {exc}",
                containers=[],
            )

    async def get_overview(self) -> SystemOverviewOut:
        server_task = asyncio.to_thread(_collect_server_metrics)
        invoices_task = self._get_invoice_stats()
        storage_task = self._get_storage_consumption()
        docker_task = self._get_docker_overview()

        server, invoices, storage, docker = await asyncio.gather(
            server_task, invoices_task, storage_task, docker_task
        )
        return SystemOverviewOut(
            generated_at=datetime.now(UTC),
            server=server,
            invoices=invoices,
            storage=storage,
            docker=docker,
        )

    async def get_container_logs(self, container_id: str, tail: int = 200) -> ContainerLogsOut:
        if not _CONTAINER_ID_RE.fullmatch(container_id):
            raise ValidationAppException("Identificador de contêiner inválido.")

        proxy_url = (self.settings.docker_proxy_url or "").strip().rstrip("/")
        if not proxy_url:
            raise ValidationAppException("Proxy Docker não configurado neste ambiente.")

        async with httpx.AsyncClient(base_url=proxy_url, timeout=6.0) as client:
            inspect_resp = await client.get(f"/containers/{container_id}/json")
            if inspect_resp.status_code == 404:
                raise NotFoundException("Contêiner Docker não encontrado.")
            inspect_resp.raise_for_status()
            container_name = (inspect_resp.json().get("Name") or container_id).lstrip("/")

            logs_resp = await client.get(
                f"/containers/{container_id}/logs",
                params={"stdout": 1, "stderr": 1, "tail": tail, "timestamps": 1},
            )
            logs_resp.raise_for_status()
            lines = _decode_docker_log_stream(logs_resp.content)

        return ContainerLogsOut(
            container_id=container_id,
            container_name=container_name,
            lines=lines,
        )
