import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { AppShell } from "../../../components/layout/AppShell";
import { InvoiceStatusBadge } from "../../../components/ui/Badge";
import { Button } from "../../../components/ui/Button";
import { GlassCard } from "../../../components/ui/GlassCard";
import { Pagination } from "../../../components/ui/Pagination";
import { SortableTh } from "../../../components/ui/SortableTh";
import { useDebounce } from "../../../hooks/useDebounce";
import { extractErrorMessage } from "../../../services/apiClient";
import { clientsService } from "../../../services/clientsService";
import { invoicesService } from "../../../services/invoicesService";
import { useAuth } from "../../../store/AuthContext";
import {
  DEFAULT_RECEIVABLE_PERCENTAGE,
  PERIOD_PRESET_OPTIONS,
  buildCompetenceOptions,
  buildPeriodQueryParams,
  calculateReceivableAmount,
  formatCurrencyBRL,
  formatDateBR,
  formatPercentageBR,
  formatPercentageInput,
  parsePercentageInput,
} from "../../../utils/formatters";
import { InvoiceDetailModal } from "../../invoices/components/InvoiceDetailModal";
import { PdfPreviewModal } from "../../invoices/components/PdfPreviewModal";
import { UploadInvoiceModal } from "../../invoices/components/UploadInvoiceModal";
import { ExportClientReportModal } from "../components/ExportClientReportModal";

const TRAILING_ID_MARKER_RE =
  /\s*(?:[-–—/.,:#]\s*)?(?:c\.?\s*i\.?|r\.?\s*g\.?|c\.?\s*p\.?\s*f\.?|c\.?\s*n\.?\s*p\.?\s*j\.?|doc\.?|ruc|nit|passaporte)\s*[:.#\-/]?\s*\d.*$/i;
const TRAILING_NUMBER_SUFFIX_RE = /\s*[-–—/.,:#]*\s*\d.*$/;

function normalizeClientDisplayName(rawName) {
  const cleaned = String(rawName || "").replace(/\s+/g, " ").trim();
  if (!cleaned) return "";
  let candidate = cleaned.replace(TRAILING_ID_MARKER_RE, "").replace(/[\s\-–—/,:#]+$/, "").trim();
  const match = candidate.match(TRAILING_NUMBER_SUFFIX_RE);
  if (match && match.index !== undefined) {
    const prefix = candidate.slice(0, match.index).replace(/[\s\-–—/,:#]+$/, "").trim();
    if ((prefix.match(/[A-Za-zÀ-ÿ]/g) || []).length >= 2) {
      candidate = prefix;
    }
  }
  return candidate || cleaned;
}

function ClientCommissionCell({ item, canEdit, onUpdatePercentage }) {
  const savedPct =
    parsePercentageInput(item.receivable_percentage) ?? DEFAULT_RECEIVABLE_PERCENTAGE;
  const [draft, setDraft] = useState(() => formatPercentageInput(savedPct));
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    setDraft(formatPercentageInput(savedPct));
  }, [savedPct, item.invoice_id]);

  const parsedDraft = parsePercentageInput(draft);
  const effectivePct = parsedDraft !== null ? parsedDraft : savedPct;
  const commissionAmount = calculateReceivableAmount(item.total_amount, effectivePct);
  const isPaid = item.status === "PAID";
  const editable = canEdit && item.status !== "CANCELLED" && Boolean(onUpdatePercentage);

  const commitChange = async () => {
    const parsed = parsePercentageInput(draft);
    if (parsed === null || parsed === savedPct) {
      setDraft(formatPercentageInput(savedPct));
      return;
    }
    setSaving(true);
    try {
      await onUpdatePercentage(item, parsed);
    } catch {
      setDraft(formatPercentageInput(savedPct));
    } finally {
      setSaving(false);
    }
  };

  return (
    <td
      className="px-4 py-2.5 text-right whitespace-nowrap"
      title={`${formatPercentageBR(effectivePct)} sobre o valor total da nota (${isPaid ? "recebido" : "a receber"})`}
    >
      <div className="inline-flex flex-col items-end gap-0.5">
        <span
          className={`font-mono text-mono-sm font-semibold tabular-nums ${
            isPaid ? "text-success" : "text-light-primary"
          }`}
        >
          {formatCurrencyBRL(commissionAmount)}
        </span>
        <div className="inline-flex items-center gap-1.5">
          <span className="font-body text-[11px] text-light-on-surface-variant">
            {isPaid ? "Recebido" : "A receber"}
          </span>
          {editable ? (
            <label className="inline-flex items-center gap-0.5 font-mono text-label-sm text-light-on-surface-variant">
              <input
                type="text"
                inputMode="decimal"
                disabled={saving}
                value={draft}
                onChange={(e) => setDraft(e.target.value)}
                onBlur={commitChange}
                onKeyDown={(e) => {
                  if (e.key === "Enter") {
                    e.preventDefault();
                    e.currentTarget.blur();
                  } else if (e.key === "Escape") {
                    e.preventDefault();
                    setDraft(formatPercentageInput(savedPct));
                    e.currentTarget.blur();
                  }
                }}
                aria-label={`Porcentagem de comissão da nota ${item.invoice_number}`}
                className="w-12 text-right font-mono text-label-sm tabular-nums rounded bg-light-surface-container-lowest/90 border border-light-outline-variant/60 px-1.5 py-0.5 text-light-on-surface hover:border-light-primary/60 focus:border-light-primary focus:ring-1 focus:ring-light-primary focus:outline-none disabled:opacity-50"
              />
              <span>%</span>
            </label>
          ) : (
            <span className="font-mono text-label-sm text-light-on-surface-variant tabular-nums">
              {formatPercentageBR(savedPct)}
            </span>
          )}
        </div>
      </div>
    </td>
  );
}

export function ClientsPage() {
  const { hasPermission } = useAuth();
  const [searchParams] = useSearchParams();
  const canExport = hasPermission("invoices:export");
  const canUpload = hasPermission("invoices:upload");
  const competenceOptions = useMemo(() => buildCompetenceOptions(12), []);

  const [search, setSearch] = useState(searchParams.get("search") || "");
  const debouncedSearch = useDebounce(search, 350);
  const [statusFilter, setStatusFilter] = useState("");
  const [period, setPeriod] = useState("");
  const [sortBy, setSortBy] = useState("created_at");
  const [sortDir, setSortDir] = useState("desc");

  const [page, setPage] = useState(1);
  const pageSize = 20;

  const [data, setData] = useState({
    kpis: {
      total_clients: 0,
      total_invoices: 0,
      total_invoices_amount: "0.00",
      total_received_amount: "0.00",
      pending_receivable_amount: "0.00",
    },
    items: [],
    total: 0,
    page: 1,
    total_pages: 0,
  });
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState("");

  const [uploadOpen, setUploadOpen] = useState(false);
  const [exportOpen, setExportOpen] = useState(false);
  const [selectedInvoiceId, setSelectedInvoiceId] = useState(null);
  const [previewInvoice, setPreviewInvoice] = useState(null);

  const requestIdRef = useRef(0);
  const prevFiltersRef = useRef({
    debouncedSearch,
    statusFilter,
    period,
    sortBy,
    sortDir,
  });

  const handleSort = useCallback((nextKey, nextDir) => {
    setSortBy(nextKey);
    setSortDir(nextDir);
  }, []);

  const loadData = useCallback(async () => {
    const reqId = ++requestIdRef.current;
    setLoading(true);
    setLoadError("");
    try {
      const res = await clientsService.listClients({
        page,
        page_size: pageSize,
        search: debouncedSearch || undefined,
        status: statusFilter || undefined,
        ...buildPeriodQueryParams(period),
        sort_by: sortBy,
        sort_dir: sortDir,
      });
      if (reqId === requestIdRef.current) {
        setData(res);
      }
    } catch (err) {
      if (reqId === requestIdRef.current) {
        setLoadError(extractErrorMessage(err));
      }
    } finally {
      if (reqId === requestIdRef.current) {
        setLoading(false);
      }
    }
  }, [page, debouncedSearch, statusFilter, period, sortBy, sortDir]);

  useEffect(() => {
    const prev = prevFiltersRef.current;
    const filtersChanged =
      prev.debouncedSearch !== debouncedSearch ||
      prev.statusFilter !== statusFilter ||
      prev.period !== period ||
      prev.sortBy !== sortBy ||
      prev.sortDir !== sortDir;

    prevFiltersRef.current = {
      debouncedSearch,
      statusFilter,
      period,
      sortBy,
      sortDir,
    };

    if (filtersChanged && page !== 1) {
      setPage(1);
      return;
    }
    loadData();
  }, [loadData, page, debouncedSearch, statusFilter, period, sortBy, sortDir]);

  const handleUpdateReceivablePercentage = useCallback(
    async (item, percentage) => {
      setLoadError("");
      try {
        await invoicesService.updateInvoice(
          item.invoice_id,
          { receivable_percentage: percentage },
          { skipOverlay: true }
        );
        await loadData();
      } catch (err) {
        setLoadError(extractErrorMessage(err));
        throw err;
      }
    },
    [loadData]
  );

  const handleOpenPdf = (item) => {
    setPreviewInvoice({
      id: item.invoice_id,
      fiscal_model: item.fiscal_model,
      invoice_number: item.invoice_number,
      operation_type: item.operation_type,
      issuer: { legal_name: item.legal_name },
      recipient: { legal_name: item.legal_name },
    });
  };

  const kpis = data.kpis;
  const pendingReceivableNum = Number(kpis.pending_receivable_amount || 0);
  const singleFilteredClient = useMemo(() => {
    const normalizedMap = new Map();
    data.items.forEach((item) => {
      const displayName = normalizeClientDisplayName(item.legal_name);
      const key = displayName
        .normalize("NFKD")
        .replace(/[\u0300-\u036f]/g, "")
        .toUpperCase();
      if (key && !normalizedMap.has(key)) {
        normalizedMap.set(key, { partyId: item.party_id, displayName });
      }
    });
    if (normalizedMap.size !== 1) return { partyId: "", displayName: "" };
    return [...normalizedMap.values()][0];
  }, [data.items]);

  return (
    <AppShell showSearch={false}>
      <section className="flex flex-col sm:flex-row sm:items-center justify-between gap-gutter-md">
        <div>
          <h1 className="font-headline text-headline-lg text-light-on-surface">Clientes</h1>
          <p className="font-body text-body-md text-light-on-surface-variant">
            Gerencie clientes e notas fiscais em um só lugar: envie PDF/XML, ajuste comissões, edite status e exporte relatórios por cliente.
          </p>
        </div>

        <div className="flex items-center gap-gutter-sm flex-wrap">
          {canUpload ? (
            <Button variant="primary" icon="upload_file" onClick={() => setUploadOpen(true)}>
              Enviar notas fiscais
            </Button>
          ) : null}
          {canExport ? (
            <Button variant="secondary" icon="download" onClick={() => setExportOpen(true)}>
              Exportar relatório
            </Button>
          ) : null}
        </div>
      </section>

      <section
        aria-label="Indicadores de clientes e notas fiscais"
        className="grid grid-cols-1 sm:grid-cols-3 gap-gutter-md items-stretch"
      >
        <GlassCard className="h-full min-w-0 p-gutter-lg flex flex-col justify-between gap-gutter-sm">
          <header className="flex items-center justify-between gap-gutter-sm">
            <span className="font-title text-title-md text-light-on-surface-variant">
              Clientes
            </span>
            <span className="inline-flex items-center justify-center w-9 h-9 rounded bg-light-primary-container/10 text-light-primary shrink-0">
              <span className="material-symbols-outlined text-[20px]" aria-hidden="true">
                business
              </span>
            </span>
          </header>
          <div className="flex-1 flex flex-col items-center justify-center text-center gap-gutter-xs min-w-0 py-1">
            <p className="w-full font-headline text-[clamp(1.5rem,2.4vw,2.25rem)] leading-tight font-bold tracking-tight text-light-on-surface tabular-nums">
              {loading ? "—" : kpis.total_clients}
            </p>
            <p className="font-body text-body-sm text-light-on-surface-variant tabular-nums">
              {kpis.total_invoices} {kpis.total_invoices === 1 ? "nota encontrada" : "notas encontradas"}
            </p>
          </div>
        </GlassCard>

        <GlassCard className="h-full min-w-0 p-gutter-lg flex flex-col justify-between gap-gutter-sm">
          <header className="flex items-center justify-between gap-gutter-sm">
            <span className="font-title text-title-md text-light-on-surface-variant">
              Valor Total das Notas
            </span>
            <span className="inline-flex items-center justify-center w-9 h-9 rounded bg-light-secondary-container text-light-on-secondary-container shrink-0">
              <span className="material-symbols-outlined text-[20px]" aria-hidden="true">
                receipt_long
              </span>
            </span>
          </header>
          <div className="flex-1 flex flex-col items-center justify-center text-center gap-gutter-xs min-w-0 py-1">
            <p className="w-full font-mono text-[clamp(1.125rem,2vw,2.125rem)] leading-tight font-bold tracking-tight text-light-on-surface tabular-nums break-words">
              {loading ? "—" : formatCurrencyBRL(kpis.total_invoices_amount)}
            </p>
            <p className="font-body text-body-sm text-light-on-surface-variant">
              Soma de todas as notas filtradas
            </p>
          </div>
        </GlassCard>

        <GlassCard className="h-full min-w-0 p-gutter-lg flex flex-col justify-between gap-gutter-sm">
          <header className="flex items-center justify-between gap-gutter-sm">
            <span className="font-title text-title-md text-light-on-surface-variant">
              Valor Total Recebido
            </span>
            <span className="inline-flex items-center justify-center w-9 h-9 rounded bg-success-container text-on-success-container shrink-0">
              <span className="material-symbols-outlined text-[20px]" aria-hidden="true">
                payments
              </span>
            </span>
          </header>
          <div className="flex-1 flex flex-col items-center justify-center text-center gap-gutter-xs min-w-0 py-1">
            <p className="w-full font-mono text-[clamp(1.125rem,2vw,2.125rem)] leading-tight font-bold tracking-tight text-light-primary tabular-nums break-words">
              {loading ? "—" : formatCurrencyBRL(kpis.total_received_amount)}
            </p>
            <p className="font-body text-body-sm text-light-on-surface-variant tabular-nums">
              {pendingReceivableNum > 0
                ? `A receber (pendente): ${formatCurrencyBRL(kpis.pending_receivable_amount)}`
                : "Total recebido das notas pagas"}
            </p>
          </div>
        </GlassCard>
      </section>

      <GlassCard className="p-gutter-md border-t-2 border-t-[#98B9E8] dark:border-t-[#E05252] bg-[#DCE4F0]/90 dark:bg-[#0E223E]/90">
        <div className="mx-auto max-w-5xl grid grid-cols-1 sm:grid-cols-3 gap-gutter-md items-end">
          <label className="flex flex-col gap-gutter-xs">
            <span className="font-label text-label-md text-light-primary">Buscar</span>
            <div className="relative flex items-center">
              <span
                aria-hidden="true"
                className="material-symbols-outlined text-[18px] text-light-on-surface-variant absolute left-3 pointer-events-none"
              >
                search
              </span>
              <input
                type="search"
                value={search}
                onChange={(e) => setSearch(e.target.value)}
                aria-label="Buscar clientes ou notas fiscais"
                placeholder="Nome / Razão social, CNPJ ou nº"
                className="w-full h-[42px] rounded bg-[#EDF2F8]/95 dark:bg-[#132B4D] border border-[#AEBED4] dark:border-[#2C4B78] pl-9 pr-3 py-2 text-body-md text-light-on-surface placeholder:text-light-on-surface-variant/70 hover:border-[#98B9E8] focus:border-light-primary focus:ring-2 focus:ring-[#98B9E8]/40 focus:outline-none"
              />
            </div>
          </label>

          <label className="flex flex-col gap-gutter-xs">
            <span className="font-label text-label-md text-light-primary">Status</span>
            <select
              value={statusFilter}
              onChange={(e) => setStatusFilter(e.target.value)}
              className="w-full h-[42px] rounded bg-[#EDF2F8]/95 dark:bg-[#132B4D] border border-[#AEBED4] dark:border-[#2C4B78] px-3 py-2 text-body-md text-light-on-surface hover:border-[#98B9E8] focus:border-light-primary focus:ring-2 focus:ring-[#98B9E8]/40 focus:outline-none"
            >
              <option value="">Todos os status</option>
              <option value="PAID">Pagas</option>
              <option value="PENDING">Pendentes</option>
            </select>
          </label>

          <label className="flex flex-col gap-gutter-xs">
            <span className="font-label text-label-md text-light-primary">Período</span>
            <select
              value={period}
              onChange={(e) => setPeriod(e.target.value)}
              className="w-full h-[42px] rounded bg-[#EDF2F8]/95 dark:bg-[#132B4D] border border-[#AEBED4] dark:border-[#2C4B78] px-3 py-2 text-body-md text-light-on-surface hover:border-[#98B9E8] focus:border-light-primary focus:ring-2 focus:ring-[#98B9E8]/40 focus:outline-none"
            >
              <optgroup label="Período rápido">
                {PERIOD_PRESET_OPTIONS.map((opt) => (
                  <option key={opt.value} value={opt.value}>
                    {opt.label}
                  </option>
                ))}
              </optgroup>
              <optgroup label="Por mês">
                {competenceOptions.map((opt) => (
                  <option key={opt.value} value={opt.value}>
                    {opt.label}
                  </option>
                ))}
              </optgroup>
              <option value="">Todo o período</option>
            </select>
          </label>
        </div>
      </GlassCard>

      {loadError ? (
        <div
          role="alert"
          className="rounded bg-light-error-container text-light-on-error-container px-4 py-3 font-body text-body-sm flex items-center justify-between gap-3"
        >
          <span>{loadError}</span>
          <button
            type="button"
            onClick={loadData}
            className="underline font-label text-label-md shrink-0"
          >
            Tentar novamente
          </button>
        </div>
      ) : null}

      <section>
        <div className="w-full overflow-x-auto rounded-md bg-light-surface-container-lowest/75 backdrop-blur-xl border border-light-surface-bright shadow-sm">
          <table className="w-full text-left border-collapse">
            <thead className="bg-light-surface-container-low/60 border-b border-light-outline-variant/40">
              <tr>
                <SortableTh
                  label="Cliente / Razão social"
                  sortKey="legal_name"
                  activeSortBy={sortBy}
                  activeSortDir={sortDir}
                  onSort={handleSort}
                  defaultDir="asc"
                />
                <SortableTh
                  label="Data de emissão"
                  sortKey="issue_date"
                  activeSortBy={sortBy}
                  activeSortDir={sortDir}
                  onSort={handleSort}
                  defaultDir="desc"
                  invertIcon
                  descLabel="mais recente"
                  ascLabel="menos recente"
                />
                <SortableTh
                  label="Data de inclusão"
                  sortKey="created_at"
                  activeSortBy={sortBy}
                  activeSortDir={sortDir}
                  onSort={handleSort}
                  defaultDir="desc"
                  invertIcon
                  descLabel="mais recente"
                  ascLabel="menos recente"
                />
                <SortableTh
                  label="Valor total"
                  sortKey="total_amount"
                  activeSortBy={sortBy}
                  activeSortDir={sortDir}
                  onSort={handleSort}
                  align="right"
                  defaultDir="desc"
                  invertIcon
                />
                <SortableTh
                  label="Comissão / Recebível"
                  sortKey="receivable_amount"
                  activeSortBy={sortBy}
                  activeSortDir={sortDir}
                  onSort={handleSort}
                  align="right"
                  defaultDir="desc"
                  invertIcon
                />
                <SortableTh
                  label="Status"
                  sortKey="status"
                  activeSortBy={sortBy}
                  activeSortDir={sortDir}
                  onSort={handleSort}
                  align="center"
                  defaultDir="asc"
                />
                <th
                  scope="col"
                  className="px-4 py-3 text-light-on-surface-variant font-label text-label-md text-center whitespace-nowrap"
                >
                  Ações
                </th>
              </tr>
            </thead>
            <tbody className="divide-y divide-light-outline-variant/30">
              {loading ? (
                <tr>
                  <td
                    colSpan={7}
                    className="px-4 py-8 text-center font-body text-body-md text-light-on-surface-variant"
                  >
                    Carregando notas fiscais e clientes...
                  </td>
                </tr>
              ) : data.items.length === 0 ? (
                <tr>
                  <td
                    colSpan={7}
                    className="px-4 py-8 text-center font-body text-body-md text-light-on-surface-variant"
                  >
                    Nenhuma nota fiscal encontrada com os filtros selecionados.
                  </td>
                </tr>
              ) : (
                data.items.map((item) => {
                  const modelLabel = item.fiscal_model === "NFSE" ? "NFS-e" : "NF-e";
                  return (
                    <tr
                      key={item.invoice_id}
                      className="hover:bg-light-surface-container-low/50 transition-colors"
                    >
                      <td className="px-4 py-3 font-body text-body-md font-medium text-light-on-surface min-w-[220px]">
                        {item.legal_name}
                      </td>
                      <td className="px-4 py-3 font-body text-body-md tabular-nums whitespace-nowrap">
                        {formatDateBR(item.issue_date)}
                      </td>
                      <td className="px-4 py-3 font-body text-body-md tabular-nums whitespace-nowrap">
                        {formatDateBR(item.created_at)}
                      </td>
                      <td className="px-4 py-3 text-right font-mono text-mono-sm font-semibold text-light-on-surface tabular-nums whitespace-nowrap">
                        {formatCurrencyBRL(item.total_amount)}
                      </td>
                      <ClientCommissionCell
                        item={item}
                        canEdit={canUpload}
                        onUpdatePercentage={handleUpdateReceivablePercentage}
                      />
                      <td className="px-4 py-3 text-center whitespace-nowrap">
                        <InvoiceStatusBadge status={item.status} />
                      </td>
                      <td className="px-4 py-3 text-center whitespace-nowrap">
                        <div className="inline-flex items-center justify-center gap-1.5">
                          <button
                            type="button"
                            disabled={!item.has_pdf}
                            onClick={() => handleOpenPdf(item)}
                            title={
                              item.has_pdf
                                ? `Visualizar PDF de ${modelLabel} ${item.invoice_number}`
                                : "Esta nota não possui arquivo PDF anexado"
                            }
                            aria-label={
                              item.has_pdf
                                ? `Visualizar PDF de ${modelLabel} ${item.invoice_number}`
                                : `PDF indisponível para ${modelLabel} ${item.invoice_number}`
                            }
                            className="inline-flex items-center justify-center w-8 h-8 rounded bg-light-surface-container-lowest border border-light-outline-variant/60 text-light-on-surface hover:bg-light-surface-container-low hover:border-light-primary/40 hover:text-light-primary transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-light-primary disabled:opacity-45 disabled:cursor-not-allowed disabled:hover:bg-light-surface-container-lowest disabled:hover:border-light-outline-variant/60 disabled:hover:text-light-on-surface"
                          >
                            <span
                              className="material-symbols-outlined text-[18px]"
                              aria-hidden="true"
                            >
                              visibility
                            </span>
                          </button>
                          <button
                            type="button"
                            onClick={() => setSelectedInvoiceId(item.invoice_id)}
                            title={`Editar ${modelLabel} ${item.invoice_number}`}
                            aria-label={`Editar ${modelLabel} ${item.invoice_number}`}
                            className="inline-flex items-center justify-center w-8 h-8 rounded bg-light-surface-container-lowest border border-light-outline-variant/60 text-light-on-surface hover:bg-light-surface-container-low hover:border-light-primary/40 hover:text-light-primary transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-light-primary"
                          >
                            <span
                              className="material-symbols-outlined text-[18px]"
                              aria-hidden="true"
                            >
                              edit
                            </span>
                          </button>
                        </div>
                      </td>
                    </tr>
                  );
                })
              )}
            </tbody>
          </table>

          <Pagination
            page={data.page}
            totalPages={data.total_pages}
            total={data.total}
            pageSize={pageSize}
            itemLabel="notas fiscais"
            onPageChange={setPage}
          />
        </div>
      </section>

      <UploadInvoiceModal
        open={uploadOpen}
        onClose={() => setUploadOpen(false)}
        onSuccess={loadData}
      />

      <InvoiceDetailModal
        invoiceId={selectedInvoiceId}
        onClose={() => setSelectedInvoiceId(null)}
        onUpdated={loadData}
      />

      <PdfPreviewModal
        invoice={previewInvoice}
        onClose={() => setPreviewInvoice(null)}
      />

      <ExportClientReportModal
        open={exportOpen}
        defaultPartyId={singleFilteredClient.partyId}
        defaultClientName={singleFilteredClient.displayName}
        defaultPeriod={period}
        defaultStatus={statusFilter || "ALL"}
        onClose={() => setExportOpen(false)}
      />
    </AppShell>
  );
}
