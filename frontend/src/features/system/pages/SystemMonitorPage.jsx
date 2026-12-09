import { useCallback, useEffect, useMemo, useState } from "react";
import { AppShell } from "../../../components/layout/AppShell";
import { Button } from "../../../components/ui/Button";
import { GlassCard } from "../../../components/ui/GlassCard";
import { Modal } from "../../../components/ui/Modal";
import { extractErrorMessage } from "../../../services/apiClient";
import { systemService } from "../../../services/systemService";
import { formatCurrencyBRL, formatDateTimeBR, formatFileSize } from "../../../utils/formatters";

function formatUptime(seconds) {
  if (!seconds && seconds !== 0) return "—";
  const d = Math.floor(seconds / 86400);
  const h = Math.floor((seconds % 86400) / 3600);
  const m = Math.floor((seconds % 3600) / 60);
  if (d > 0) return `${d}d ${h}h ${m}m`;
  if (h > 0) return `${h}h ${m}m`;
  return `${m}m`;
}

function ProgressBar({ percent, tone = "primary" }) {
  const safe = Math.min(100, Math.max(0, Number(percent || 0)));
  const colorClass =
    safe >= 85
      ? "bg-light-error"
      : safe >= 70
        ? "bg-warning"
        : tone === "success"
          ? "bg-success"
          : "bg-light-primary";

  return (
    <div className="w-full h-2 rounded-full bg-light-surface-container-high overflow-hidden">
      <div
        className={`h-full rounded-full transition-all duration-300 ${colorClass}`}
        style={{ width: `${safe}%` }}
      />
    </div>
  );
}

function ContainerStateBadge({ state }) {
  const isRunning = state === "running";
  return (
    <span
      className={`inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full font-label text-label-sm ${
        isRunning
          ? "bg-success-container text-on-success-container"
          : "bg-light-error-container text-light-on-error-container"
      }`}
    >
      <span
        className={`w-1.5 h-1.5 rounded-full ${isRunning ? "bg-success" : "bg-light-error"}`}
        aria-hidden="true"
      />
      {state}
    </span>
  );
}

export function SystemMonitorPage() {
  const [overview, setOverview] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [autoRefresh, setAutoRefresh] = useState(true);

  const [logsModalOpen, setLogsModalOpen] = useState(false);
  const [selectedContainer, setSelectedContainer] = useState(null);
  const [logsLines, setLogsLines] = useState([]);
  const [logsLoading, setLogsLoading] = useState(false);
  const [logsError, setLogsError] = useState("");
  const [logTail, setLogTail] = useState(200);
  const [logFilter, setLogFilter] = useState("");

  const fetchOverview = useCallback(async () => {
    try {
      setError("");
      const data = await systemService.getOverview();
      setOverview(data);
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    fetchOverview();
  }, [fetchOverview]);

  useEffect(() => {
    if (!autoRefresh) return undefined;
    const timer = setInterval(fetchOverview, 15000);
    return () => clearInterval(timer);
  }, [autoRefresh, fetchOverview]);

  const loadLogs = useCallback(async (container, tailValue) => {
    if (!container) return;
    setLogsLoading(true);
    setLogsError("");
    try {
      const data = await systemService.getContainerLogs(container.id, tailValue);
      setLogsLines(data.lines || []);
    } catch (err) {
      setLogsError(extractErrorMessage(err));
      setLogsLines([]);
    } finally {
      setLogsLoading(false);
    }
  }, []);

  const handleOpenLogs = (container) => {
    setSelectedContainer(container);
    setLogFilter("");
    setLogsModalOpen(true);
    loadLogs(container, logTail);
  };

  const filteredLogs = useMemo(() => {
    if (!logFilter.trim()) return logsLines;
    const q = logFilter.toLowerCase();
    return logsLines.filter((line) => line.toLowerCase().includes(q));
  }, [logsLines, logFilter]);

  const server = overview?.server;
  const invoices = overview?.invoices;
  const storage = overview?.storage;
  const docker = overview?.docker;

  return (
    <AppShell showSearch={false}>
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-gutter-md">
        <div>
          <h1 className="font-headline text-headline-lg text-light-on-surface">
            Monitoramento do Servidor
          </h1>
          <p className="font-body text-body-md text-light-on-surface-variant">
            Infraestrutura, contêineres Docker, logs, volume de notas e consumo de banco/storage.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2.5">
          <label className="inline-flex items-center gap-2 px-3 py-1.5 rounded bg-light-surface-container-lowest/80 border border-light-surface-bright font-label text-label-md text-light-on-surface cursor-pointer">
            <input
              type="checkbox"
              checked={autoRefresh}
              onChange={(e) => setAutoRefresh(e.target.checked)}
              className="rounded border-light-outline text-light-primary focus:ring-light-primary"
            />
            Atualização automática (15s)
          </label>
          <Button
            variant="secondary"
            icon="refresh"
            onClick={fetchOverview}
            disabled={loading}
          >
            Atualizar
          </Button>
        </div>
      </div>

      {error ? (
        <div className="rounded-md bg-light-error-container text-light-on-error-container px-4 py-3 flex items-center gap-2">
          <span className="material-symbols-outlined text-[18px]" aria-hidden="true">
            error
          </span>
          <span className="font-body text-body-sm">{error}</span>
        </div>
      ) : null}

      {loading && !overview ? (
        <GlassCard className="p-8 text-center font-body text-body-md text-light-on-surface-variant">
          Coletando métricas do servidor e contêineres...
        </GlassCard>
      ) : null}

      {overview ? (
        <>
          {/* 1. Hardware: CPU, RAM, Disco, Host */}
          <section className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-4 gap-gutter-md">
            <GlassCard className="p-gutter-md flex flex-col gap-3">
              <div className="flex items-center justify-between">
                <span className="font-label text-label-md text-light-on-surface-variant">
                  Processamento (CPU)
                </span>
                <span className="material-symbols-outlined text-light-primary text-[20px]" aria-hidden="true">
                  memory
                </span>
              </div>
              <div className="flex items-baseline justify-between">
                <span className="font-headline text-headline-lg text-light-on-surface tabular-nums">
                  {server.cpu.usage_percent}%
                </span>
                <span className="font-body text-body-sm text-light-on-surface-variant">
                  {server.cpu.cores_logical} vCPUs
                </span>
              </div>
              <ProgressBar percent={server.cpu.usage_percent} />
              <p className="font-mono text-mono-sm text-light-on-surface-variant">
                Load: {server.cpu.load_avg_1m ?? "—"} / {server.cpu.load_avg_5m ?? "—"} /{" "}
                {server.cpu.load_avg_15m ?? "—"}
              </p>
            </GlassCard>

            <GlassCard className="p-gutter-md flex flex-col gap-3">
              <div className="flex items-center justify-between">
                <span className="font-label text-label-md text-light-on-surface-variant">
                  Memória RAM
                </span>
                <span className="material-symbols-outlined text-light-primary text-[20px]" aria-hidden="true">
                  developer_board
                </span>
              </div>
              <div className="flex items-baseline justify-between">
                <span className="font-headline text-headline-lg text-light-on-surface tabular-nums">
                  {server.memory.used_percent}%
                </span>
                <span className="font-body text-body-sm text-light-on-surface-variant">
                  {formatFileSize(server.memory.used_bytes)} / {formatFileSize(server.memory.total_bytes)}
                </span>
              </div>
              <ProgressBar percent={server.memory.used_percent} />
              <p className="font-body text-body-sm text-light-on-surface-variant">
                Disponível: {formatFileSize(server.memory.available_bytes)}
              </p>
            </GlassCard>

            {server.disks.slice(0, 1).map((disk) => (
              <GlassCard key={disk.path} className="p-gutter-md flex flex-col gap-3">
                <div className="flex items-center justify-between">
                  <span className="font-label text-label-md text-light-on-surface-variant">
                    Disco / HD ({disk.path})
                  </span>
                  <span className="material-symbols-outlined text-light-primary text-[20px]" aria-hidden="true">
                    hard_drive
                  </span>
                </div>
                <div className="flex items-baseline justify-between">
                  <span className="font-headline text-headline-lg text-light-on-surface tabular-nums">
                    {disk.used_percent}%
                  </span>
                  <span className="font-body text-body-sm text-light-on-surface-variant">
                    {formatFileSize(disk.used_bytes)} / {formatFileSize(disk.total_bytes)}
                  </span>
                </div>
                <ProgressBar percent={disk.used_percent} />
                <p className="font-body text-body-sm text-light-on-surface-variant">
                  Livre: {formatFileSize(disk.free_bytes)}
                </p>
              </GlassCard>
            ))}

            <GlassCard className="p-gutter-md flex flex-col gap-3">
              <div className="flex items-center justify-between">
                <span className="font-label text-label-md text-light-on-surface-variant">
                  Host & Uptime
                </span>
                <span className="material-symbols-outlined text-light-primary text-[20px]" aria-hidden="true">
                  dns
                </span>
              </div>
              <div className="font-headline text-headline-md text-light-on-surface truncate" title={server.hostname}>
                {formatUptime(server.uptime_seconds)}
              </div>
              <p className="font-mono text-mono-sm text-light-on-surface-variant truncate" title={server.platform}>
                {server.platform}
              </p>
              <p className="font-body text-body-sm text-light-on-surface-variant">
                Atualizado: {formatDateTimeBR(overview.generated_at)}
              </p>
            </GlassCard>
          </section>

          {/* 2. Notas Fiscais, Banco de Dados & Storage */}
          <section className="grid grid-cols-1 lg:grid-cols-2 gap-gutter-md">
            <GlassCard className="p-gutter-md flex flex-col gap-4">
              <div className="flex items-center justify-between">
                <h2 className="font-headline text-headline-md text-light-on-surface">
                  Totalizadores de Notas
                </h2>
                <span className="font-label text-label-md text-light-primary">
                  {formatCurrencyBRL(invoices.total_amount)}
                </span>
              </div>

              <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
                <div className="rounded bg-light-surface-container-low/60 p-3">
                  <p className="font-label text-label-sm text-light-on-surface-variant">Ativas</p>
                  <p className="font-headline text-headline-md text-light-on-surface tabular-nums">
                    {invoices.active_invoices}
                  </p>
                </div>
                <div className="rounded bg-light-surface-container-low/60 p-3">
                  <p className="font-label text-label-sm text-light-on-surface-variant">Média / dia (30d)</p>
                  <p className="font-headline text-headline-md text-light-on-surface tabular-nums">
                    {invoices.avg_per_day_last_30d}
                  </p>
                </div>
                <div className="rounded bg-light-surface-container-low/60 p-3">
                  <p className="font-label text-label-sm text-light-on-surface-variant">Média geral / dia</p>
                  <p className="font-headline text-headline-md text-light-on-surface tabular-nums">
                    {invoices.avg_per_day_overall}
                  </p>
                </div>
                <div className="rounded bg-light-surface-container-low/60 p-3">
                  <p className="font-label text-label-sm text-light-on-surface-variant">Canceladas</p>
                  <p className="font-headline text-headline-md text-light-error tabular-nums">
                    {invoices.cancelled_invoices}
                  </p>
                </div>
              </div>

              <div className="flex flex-wrap gap-4 font-body text-body-sm text-light-on-surface-variant">
                <span>Pagas: <strong className="text-light-on-surface">{invoices.paid_invoices}</strong></span>
                <span>Pendentes: <strong className="text-light-on-surface">{invoices.pending_invoices}</strong></span>
                <span>Entradas: <strong className="text-light-on-surface">{invoices.inbound_invoices}</strong></span>
                <span>Saídas: <strong className="text-light-on-surface">{invoices.outbound_invoices}</strong></span>
              </div>
            </GlassCard>

            <GlassCard className="p-gutter-md flex flex-col gap-4">
              <div className="flex items-center justify-between">
                <h2 className="font-headline text-headline-md text-light-on-surface">
                  Banco de Dados & Storage
                </h2>
                <span className="font-mono text-mono-sm text-light-primary">
                  BD: {storage.database_total_bytes != null ? formatFileSize(storage.database_total_bytes) : "—"}
                </span>
              </div>

              <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
                <div className="rounded bg-light-surface-container-low/60 p-3">
                  <p className="font-label text-label-sm text-light-on-surface-variant">
                    PDFs ({storage.pdf_count})
                  </p>
                  <p className="font-headline text-headline-sm text-light-on-surface tabular-nums">
                    {formatFileSize(storage.pdf_bytes)}
                  </p>
                </div>
                <div className="rounded bg-light-surface-container-low/60 p-3">
                  <p className="font-label text-label-sm text-light-on-surface-variant">
                    XMLs ({storage.xml_count})
                  </p>
                  <p className="font-headline text-headline-sm text-light-on-surface tabular-nums">
                    {formatFileSize(storage.xml_bytes)}
                  </p>
                </div>
                <div className="rounded bg-light-surface-container-low/60 p-3">
                  <p className="font-label text-label-sm text-light-on-surface-variant">
                    Relatórios ({storage.reports_count})
                  </p>
                  <p className="font-headline text-headline-sm text-light-on-surface tabular-nums">
                    {formatFileSize(storage.reports_bytes)}
                  </p>
                </div>
                <div className="rounded bg-light-surface-container-low/60 p-3">
                  <p className="font-label text-label-sm text-light-on-surface-variant">
                    Disco Storage
                  </p>
                  <p className="font-headline text-headline-sm text-light-on-surface tabular-nums">
                    {formatFileSize(storage.storage_disk_bytes)}
                  </p>
                </div>
              </div>

              {storage.database_tables?.length > 0 ? (
                <div className="flex flex-wrap gap-x-4 gap-y-1 font-mono text-mono-sm text-light-on-surface-variant">
                  {storage.database_tables.map((t) => (
                    <span key={t.table_name}>
                      {t.table_name}: <strong className="text-light-on-surface">{formatFileSize(t.total_bytes)}</strong>
                    </span>
                  ))}
                </div>
              ) : null}
            </GlassCard>
          </section>

          {/* 3. Contêineres Docker */}
          <GlassCard className="overflow-hidden">
            <div className="px-4 py-3.5 border-b border-light-outline-variant/30 flex items-center justify-between">
              <div className="flex items-center gap-2">
                <span className="material-symbols-outlined text-light-primary text-[20px]" aria-hidden="true">
                  deployed_code
                </span>
                <h2 className="font-headline text-headline-md text-light-on-surface">
                  Contêineres Docker
                </h2>
              </div>
              <span className="font-label text-label-md text-light-on-surface-variant">
                {docker.available ? `${docker.containers.length} contêiner(es)` : "Indisponível"}
              </span>
            </div>

            {!docker.available ? (
              <div className="p-6 font-body text-body-md text-light-on-surface-variant">
                {docker.error || "Monitoramento Docker indisponível."}
              </div>
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full text-left border-collapse">
                  <thead className="bg-light-surface-container-low/60 border-b border-light-outline-variant/40">
                    <tr>
                      <th className="px-4 py-3 font-label text-label-md text-light-on-surface-variant">Nome</th>
                      <th className="px-4 py-3 font-label text-label-md text-light-on-surface-variant">Imagem</th>
                      <th className="px-4 py-3 font-label text-label-md text-light-on-surface-variant">Estado</th>
                      <th className="px-4 py-3 font-label text-label-md text-light-on-surface-variant text-right">CPU</th>
                      <th className="px-4 py-3 font-label text-label-md text-light-on-surface-variant text-right">RAM</th>
                      <th className="px-4 py-3 font-label text-label-md text-light-on-surface-variant">Status</th>
                      <th className="px-4 py-3 font-label text-label-md text-light-on-surface-variant text-center">Logs</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-light-outline-variant/30">
                    {docker.containers.map((c) => (
                      <tr key={c.id} className="hover:bg-light-surface-container-low/40 transition-colors">
                        <td className="px-4 py-3 font-mono text-mono-sm font-semibold text-light-on-surface">
                          {c.name}
                        </td>
                        <td className="px-4 py-3 font-mono text-mono-sm text-light-on-surface-variant max-w-[220px] truncate" title={c.image}>
                          {c.image}
                        </td>
                        <td className="px-4 py-3">
                          <ContainerStateBadge state={c.state} />
                        </td>
                        <td className="px-4 py-3 text-right font-mono text-mono-sm tabular-nums">
                          {c.cpu_percent != null ? `${c.cpu_percent}%` : "—"}
                        </td>
                        <td className="px-4 py-3 text-right font-mono text-mono-sm tabular-nums whitespace-nowrap">
                          {c.memory_usage_bytes != null
                            ? `${formatFileSize(c.memory_usage_bytes)} (${c.memory_percent}%)`
                            : "—"}
                        </td>
                        <td className="px-4 py-3 font-body text-body-sm text-light-on-surface-variant">
                          {c.status}
                        </td>
                        <td className="px-4 py-3 text-center">
                          <Button
                            variant="ghost"
                            size="sm"
                            icon="terminal"
                            onClick={() => handleOpenLogs(c)}
                          >
                            Ver logs
                          </Button>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </GlassCard>
        </>
      ) : null}

      <Modal
        open={logsModalOpen}
        onClose={() => setLogsModalOpen(false)}
        title={`Logs — ${selectedContainer?.name || ""}`}
        size="xl"
      >
        <div className="flex flex-col gap-3">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <input
              type="text"
              value={logFilter}
              onChange={(e) => setLogFilter(e.target.value)}
              placeholder="Filtrar linhas (ex.: ERROR, INFO, seed...)"
              className="flex-1 min-w-[200px] rounded bg-light-surface-container-lowest border border-light-outline-variant/70 px-3 py-1.5 text-body-sm text-light-on-surface focus:border-light-primary focus:outline-none"
            />
            <div className="flex items-center gap-2">
              <select
                value={logTail}
                onChange={(e) => {
                  const next = Number(e.target.value);
                  setLogTail(next);
                  loadLogs(selectedContainer, next);
                }}
                className="rounded bg-light-surface-container-lowest border border-light-outline-variant/70 px-2.5 py-1.5 text-body-sm text-light-on-surface"
              >
                <option value={100}>100 linhas</option>
                <option value={200}>200 linhas</option>
                <option value={500}>500 linhas</option>
              </select>
              <Button
                variant="secondary"
                size="sm"
                icon="refresh"
                onClick={() => loadLogs(selectedContainer, logTail)}
                disabled={logsLoading}
              >
                Atualizar
              </Button>
            </div>
          </div>

          {logsError ? (
            <div className="rounded bg-light-error-container text-light-on-error-container px-3 py-2 text-body-sm">
              {logsError}
            </div>
          ) : null}

          <pre className="rounded-md bg-[#0f172a] text-[#e2e8f0] p-3.5 font-mono text-[12px] leading-relaxed overflow-auto max-h-[60vh] whitespace-pre-wrap break-words">
            {logsLoading
              ? "Carregando logs..."
              : filteredLogs.length > 0
                ? filteredLogs.join("\n")
                : "Nenhuma linha de log encontrada."}
          </pre>
        </div>
      </Modal>
    </AppShell>
  );
}
