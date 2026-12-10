import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { AppShell } from "../../../components/layout/AppShell";
import { InvoiceStatusBadge } from "../../../components/ui/Badge";
import { Button } from "../../../components/ui/Button";
import { GlassCard } from "../../../components/ui/GlassCard";
import { Pagination } from "../../../components/ui/Pagination";
import { useDebounce } from "../../../hooks/useDebounce";
import { extractErrorMessage } from "../../../services/apiClient";
import { clientsService } from "../../../services/clientsService";
import { useAuth } from "../../../store/AuthContext";
import {
  PERIOD_PRESET_OPTIONS,
  buildCompetenceOptions,
  buildPeriodQueryParams,
  formatCurrencyBRL,
  formatDateBR,
  formatDocument,
} from "../../../utils/formatters";
import { PdfPreviewModal } from "../../invoices/components/PdfPreviewModal";
import { ExportClientReportModal } from "../components/ExportClientReportModal";

const SORT_OPTIONS = [
  { value: "created_at:desc", label: "Mais recentes" },
  { value: "total_amount:desc", label: "Maior valor da nota" },
  { value: "received_amount:desc", label: "Maior valor recebido" },
  { value: "legal_name:asc", label: "Cliente (A–Z)" },
];

export function ClientsPage() {
  const { hasPermission } = useAuth();
  const canExport = hasPermission("invoices:export");
  const competenceOptions = useMemo(() => buildCompetenceOptions(12), []);

  const [search, setSearch] = useState("");
  const debouncedSearch = useDebounce(search, 350);
  const [operationType, setOperationType] = useState("");
  const [period, setPeriod] = useState("");
  const [sortOption, setSortOption] = useState("created_at:desc");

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
  const [previewInvoice, setPreviewInvoice] = useState(null);
  const [exportOpen, setExportOpen] = useState(false);
  const requestIdRef = useRef(0);
  const prevFiltersRef = useRef({
    debouncedSearch,
    operationType,
    period,
    sortOption,
  });

  const [sortBy, sortDir] = sortOption.split(":");

  const loadClients = useCallback(async () => {
    const reqId = ++requestIdRef.current;
    setLoading(true);
    setLoadError("");
    try {
      const res = await clientsService.listClients({
        page,
        page_size: pageSize,
        search: debouncedSearch || undefined,
        operation_type: operationType || undefined,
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
  }, [page, debouncedSearch, operationType, period, sortBy, sortDir]);

  useEffect(() => {
    const prev = prevFiltersRef.current;
    const filtersChanged =
      prev.debouncedSearch !== debouncedSearch ||
      prev.operationType !== operationType ||
      prev.period !== period ||
      prev.sortOption !== sortOption;

    prevFiltersRef.current = {
      debouncedSearch,
      operationType,
      period,
      sortOption,
    };

    if (filtersChanged && page !== 1) {
      setPage(1);
      return;
    }
    loadClients();
  }, [loadClients, page, debouncedSearch, operationType, period, sortOption]);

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
  const singleFilteredPartyId = useMemo(() => {
    const ids = new Set(data.items.map((item) => item.party_id));
    return ids.size === 1 ? [...ids][0] : "";
  }, [data.items]);

  return (
    <AppShell showSearch={false}>
      <section className="flex flex-col sm:flex-row sm:items-center justify-between gap-gutter-md">
        <div>
          <h1 className="font-headline text-headline-lg text-light-on-surface">Clientes</h1>
          <p className="font-body text-body-md text-light-on-surface-variant">
            Consulte todas as notas por cliente, com soma total faturada e valor recebido.
          </p>
        </div>
        {canExport ? (
          <Button
            variant="primary"
            icon="download"
            onClick={() => setExportOpen(true)}
          >
            Exportar relatório
          </Button>
        ) : null}
      </section>

      <section
        aria-label="Indicadores de clientes"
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
        <div className="mx-auto max-w-6xl grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-gutter-md items-end">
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
                aria-label="Buscar clientes"
                placeholder="Nome / Razão social ou CNPJ"
                className="w-full h-[42px] rounded bg-[#EDF2F8]/95 dark:bg-[#132B4D] border border-[#AEBED4] dark:border-[#2C4B78] pl-9 pr-3 py-2 text-body-md text-light-on-surface placeholder:text-light-on-surface-variant/70 hover:border-[#98B9E8] focus:border-light-primary focus:ring-2 focus:ring-[#98B9E8]/40 focus:outline-none"
              />
            </div>
          </label>

          <label className="flex flex-col gap-gutter-xs">
            <span className="font-label text-label-md text-light-primary">
              Tipo de operação
            </span>
            <select
              value={operationType}
              onChange={(e) => setOperationType(e.target.value)}
              className="w-full h-[42px] rounded bg-[#EDF2F8]/95 dark:bg-[#132B4D] border border-[#AEBED4] dark:border-[#2C4B78] px-3 py-2 text-body-md text-light-on-surface hover:border-[#98B9E8] focus:border-light-primary focus:ring-2 focus:ring-[#98B9E8]/40 focus:outline-none"
            >
              <option value="">Todos</option>
              <option value="INBOUND">Entrada</option>
              <option value="OUTBOUND">Saída</option>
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

          <label className="flex flex-col gap-gutter-xs">
            <span className="font-label text-label-md text-light-primary">Ordenar por</span>
            <select
              value={sortOption}
              onChange={(e) => setSortOption(e.target.value)}
              className="w-full h-[42px] rounded bg-[#EDF2F8]/95 dark:bg-[#132B4D] border border-[#AEBED4] dark:border-[#2C4B78] px-3 py-2 text-body-md text-light-on-surface hover:border-[#98B9E8] focus:border-light-primary focus:ring-2 focus:ring-[#98B9E8]/40 focus:outline-none"
            >
              {SORT_OPTIONS.map((opt) => (
                <option key={opt.value} value={opt.value}>
                  {opt.label}
                </option>
              ))}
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
            onClick={loadClients}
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
                <th
                  scope="col"
                  className="px-4 py-3 text-light-on-surface-variant font-label text-label-md whitespace-nowrap"
                >
                  Cliente / Razão social
                </th>
                <th
                  scope="col"
                  className="px-4 py-3 text-light-on-surface-variant font-label text-label-md whitespace-nowrap"
                >
                  CNPJ / CPF
                </th>
                <th
                  scope="col"
                  className="px-4 py-3 text-light-on-surface-variant font-label text-label-md whitespace-nowrap"
                >
                  Data de inclusão
                </th>
                <th
                  scope="col"
                  className="px-4 py-3 text-light-on-surface-variant font-label text-label-md text-center whitespace-nowrap"
                >
                  Status
                </th>
                <th
                  scope="col"
                  className="px-4 py-3 text-light-on-surface-variant font-label text-label-md text-right whitespace-nowrap"
                >
                  Valor da nota
                </th>
                <th
                  scope="col"
                  className="px-4 py-3 text-light-on-surface-variant font-label text-label-md text-right whitespace-nowrap"
                >
                  Valor recebido
                </th>
                <th
                  scope="col"
                  className="px-4 py-3 text-light-on-surface-variant font-label text-label-md text-center whitespace-nowrap"
                >
                  Nota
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
                    Carregando notas de clientes...
                  </td>
                </tr>
              ) : data.items.length === 0 ? (
                <tr>
                  <td
                    colSpan={7}
                    className="px-4 py-8 text-center font-body text-body-md text-light-on-surface-variant"
                  >
                    Nenhuma nota encontrada com os filtros selecionados.
                  </td>
                </tr>
              ) : (
                data.items.map((item) => {
                  const hasPending = Number(item.pending_receivable_amount || 0) > 0;
                  const modelLabel = item.fiscal_model === "NFSE" ? "NFS-e" : "NF-e";
                  return (
                    <tr
                      key={item.invoice_id}
                      className="hover:bg-light-surface-container-low/50 transition-colors"
                    >
                      <td className="px-4 py-3 font-body text-body-md font-medium text-light-on-surface min-w-[220px]">
                        {item.legal_name}
                      </td>
                      <td className="px-4 py-3 font-mono text-mono-sm text-light-on-surface-variant tabular-nums whitespace-nowrap">
                        {formatDocument(item.document_number)}
                      </td>
                      <td className="px-4 py-3 font-body text-body-md tabular-nums whitespace-nowrap">
                        {formatDateBR(item.created_at)}
                      </td>
                      <td className="px-4 py-3 text-center whitespace-nowrap">
                        <InvoiceStatusBadge status={item.status} />
                      </td>
                      <td className="px-4 py-3 text-right font-mono text-mono-sm font-semibold text-light-on-surface tabular-nums whitespace-nowrap">
                        {formatCurrencyBRL(item.total_amount)}
                      </td>
                      <td className="px-4 py-3 text-right whitespace-nowrap">
                        <div className="inline-flex flex-col items-end gap-0.5">
                          <span className="font-mono text-mono-sm font-semibold text-success tabular-nums">
                            {formatCurrencyBRL(item.received_amount)}
                          </span>
                          {hasPending ? (
                            <span className="font-mono text-[11px] text-light-on-surface-variant tabular-nums">
                              A receber: {formatCurrencyBRL(item.pending_receivable_amount)}
                            </span>
                          ) : null}
                        </div>
                      </td>
                      <td className="px-4 py-3 text-center whitespace-nowrap">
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
            itemLabel="notas"
            onPageChange={setPage}
          />
        </div>
      </section>

      <PdfPreviewModal
        invoice={previewInvoice}
        onClose={() => setPreviewInvoice(null)}
      />

      <ExportClientReportModal
        open={exportOpen}
        defaultPartyId={singleFilteredPartyId}
        defaultPeriod={period}
        defaultOperationType={operationType}
        onClose={() => setExportOpen(false)}
      />
    </AppShell>
  );
}
