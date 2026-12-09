from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel


class DiskMetricsOut(BaseModel):
    """Disk usage metrics for a mount point or storage directory."""

    label: str
    path: str
    total_bytes: int
    used_bytes: int
    free_bytes: int
    used_percent: float


class MemoryMetricsOut(BaseModel):
    """RAM usage metrics."""

    total_bytes: int
    used_bytes: int
    available_bytes: int
    used_percent: float


class CpuMetricsOut(BaseModel):
    """CPU usage and load average metrics."""

    usage_percent: float
    cores_logical: int
    cores_physical: int | None = None
    load_avg_1m: float | None = None
    load_avg_5m: float | None = None
    load_avg_15m: float | None = None


class ServerMetricsOut(BaseModel):
    """Host/container hardware resource metrics."""

    hostname: str
    platform: str
    uptime_seconds: int
    cpu: CpuMetricsOut
    memory: MemoryMetricsOut
    disks: list[DiskMetricsOut]


class InvoiceStatsOut(BaseModel):
    """Global invoice volume and daily averages."""

    total_invoices: int
    active_invoices: int
    cancelled_invoices: int
    paid_invoices: int
    pending_invoices: int
    inbound_invoices: int
    outbound_invoices: int
    total_amount: Decimal
    avg_per_day_overall: float
    avg_per_day_last_30d: float
    first_invoice_at: datetime | None = None


class DatabaseTableSizeOut(BaseModel):
    """Size of a PostgreSQL table including indexes."""

    table_name: str
    total_bytes: int


class StorageConsumptionOut(BaseModel):
    """Database and file storage consumption metrics."""

    pdf_count: int
    pdf_bytes: int
    xml_count: int
    xml_bytes: int
    reports_count: int
    reports_bytes: int
    storage_disk_bytes: int
    database_total_bytes: int | None = None
    database_tables: list[DatabaseTableSizeOut]


class DockerContainerOut(BaseModel):
    """Docker container status and resource usage."""

    id: str
    short_id: str
    name: str
    image: str
    state: str
    status: str
    created_at: datetime | None = None
    cpu_percent: float | None = None
    memory_usage_bytes: int | None = None
    memory_limit_bytes: int | None = None
    memory_percent: float | None = None


class DockerOverviewOut(BaseModel):
    """Docker daemon summary via read-only socket proxy."""

    available: bool
    error: str | None = None
    containers: list[DockerContainerOut]


class ContainerLogsOut(BaseModel):
    """Tail of logs for a single Docker container."""

    container_id: str
    container_name: str
    lines: list[str]


class SystemOverviewOut(BaseModel):
    """Complete super-admin monitoring payload."""

    generated_at: datetime
    server: ServerMetricsOut
    invoices: InvoiceStatsOut
    storage: StorageConsumptionOut
    docker: DockerOverviewOut
