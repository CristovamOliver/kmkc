import { useCallback, useEffect, useRef, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { AppShell } from "../../../components/layout/AppShell";
import { InvoiceStatusBadge, OperationTypeBadge } from "../../../components/ui/Badge";
import { Button } from "../../../components/ui/Button";
import { GlassCard } from "../../../components/ui/GlassCard";
import { Pagination } from "../../../components/ui/Pagination";
import { useDebounce } from "../../../hooks/useDebounce";
import { extractErrorMessage } from "../../../services/apiClient";
import { invoicesService } from "../../../services/invoicesService";
import { useAuth } from "../../../store/AuthContext";
import {
  buildCompetenceOptions,
  formatCurrencyBRL,
  formatDateBR,
  formatDocument,
} from "../../../utils/formatters";
import { InvoiceDetailModal } from "../components/InvoiceDetailModal";
import { UploadInvoiceModal } from "../components/UploadInvoiceModal";

export function InvoicesPage() {
  const { hasPermission } = useAuth();
  const [searchParams] = useSearchParams();

  const [search, setSearch] = useState(searchParams.get("search") || "");
  const debouncedSearch = useDebounce(search, 350);

  const [operationType, setOperationType] = useState("");
  const [statusFilter, setStatusFilter] = useState("");
  const [competenceMonth, setCompetenceMonth] = useState("");
  const [invoiceNumber, setInvoiceNumber] = useState("");
  const debouncedNumber = useDebounce(invoiceNumber, 350);

  const [page, setPage] = useState(1);
  const pageSize = 10;

  const [data, setData] = useState({ items: [], total: 0, page: 1, total_pages: 0 });
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState("");
  const [uploadOpen, setUploadOpen] = useState(false);
  const [selectedInvoiceId, setSelectedInvoiceId] = useState(null);
  const requestIdRef = useRef(0);
  const prevFiltersRef = useRef({
    operationType,
    statusFilter,
    competenceMonth,
    debouncedNumber,
    debouncedSearch,
  });

  const competenceOptions = buildCompetenceOptions(12);

  const loadInvoices = useCallback(async () => {
    const reqId = ++requestIdRef.current;
    setLoading(true);
    setLoadError("");
    try {
      const res = await invoicesService.listInvoices({
        page,
        page_size: pageSize,
        operation_type: operationType || undefined,
        status: statusFilter || undefined,
        competence_month: competenceMonth || undefined,
        invoice_number: debouncedNumber || undefined,
        search: debouncedSearch || undefined,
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
  }, [page, operationType, statusFilter, competenceMonth, debouncedNumber, debouncedSearch]);

  useEffect(() => {
    const prev = prevFiltersRef.current;
    const filtersChanged =
      prev.operationType !== operationType ||
      prev.statusFilter !== statusFilter ||
      prev.competenceMonth !== competenceMonth ||
      prev.debouncedNumber !== debouncedNumber ||
      prev.debouncedSearch !== debouncedSearch;

    prevFiltersRef.current = {
      operationType,
      statusFilter,
      competenceMonth,
      debouncedNumber,
      debouncedSearch,
    };

    if (filtersChanged && page !== 1) {
      setPage(1);
      return;
    }
    loadInvoices();
  }, [loadInvoices, page, operationType, statusFilter, competenceMonth, debouncedNumber, debouncedSearch]);

  return (
    <AppShell searchQuery={search} onSearchChange={setSearch}>
      <section className="flex flex-col sm:flex-row sm:items-center justify-between gap-gutter-md">
        <div>
          <h1 className="font-headline text-headline-lg text-light-on-surface">
            Controle de Notas Fiscais
          </h1>
          <p className="font-body text-body-md text-light-on-surface-variant">
            Consulte, valide e registre NF-e e NFS-e em PDF DANFE ou XML.
          </p>
        </div>
        {hasPermission("invoices:upload") ? (
          <Button variant="primary" icon="upload_file" onClick={() => setUploadOpen(true)}>
            Enviar nota fiscal
          </Button>
        ) : null}
      </section>

      <GlassCard className="p-gutter-md grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-gutter-md border-t-2 border-t-[#98B9E8] dark:border-t-[#E05252] bg-[#DCE4F0]/90 dark:bg-[#0E223E]/90">
        <label className="flex flex-col gap-gutter-xs">
          <span className="font-label text-label-md text-light-primary">
            Tipo de operação
          </span>
          <select
            value={operationType}
            onChange={(e) => setOperationType(e.target.value)}
            className="rounded bg-[#EDF2F8]/95 dark:bg-[#132B4D] border border-[#AEBED4] dark:border-[#2C4B78] px-3 py-2 text-body-md text-light-on-surface hover:border-[#98B9E8] focus:border-light-primary focus:ring-2 focus:ring-[#98B9E8]/40 focus:outline-none"
          >
            <option value="">Todos os tipos</option>
            <option value="INBOUND">Entrada</option>
            <option value="OUTBOUND">Saída</option>
          </select>
        </label>

        <label className="flex flex-col gap-gutter-xs">
          <span className="font-label text-label-md text-light-primary">Status</span>
          <select
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
            className="rounded bg-[#EDF2F8]/95 dark:bg-[#132B4D] border border-[#AEBED4] dark:border-[#2C4B78] px-3 py-2 text-body-md text-light-on-surface hover:border-[#98B9E8] focus:border-light-primary focus:ring-2 focus:ring-[#98B9E8]/40 focus:outline-none"
          >
            <option value="">Todos os status</option>
            <option value="PAID">Pago</option>
            <option value="PENDING">Pendente</option>
            <option value="CANCELLED">Cancelada</option>
          </select>
        </label>

        <label className="flex flex-col gap-gutter-xs">
          <span className="font-label text-label-md text-light-primary">
            Competência
          </span>
          <select
            value={competenceMonth}
            onChange={(e) => setCompetenceMonth(e.target.value)}
            className="rounded bg-[#EDF2F8]/95 dark:bg-[#132B4D] border border-[#AEBED4] dark:border-[#2C4B78] px-3 py-2 text-body-md text-light-on-surface hover:border-[#98B9E8] focus:border-light-primary focus:ring-2 focus:ring-[#98B9E8]/40 focus:outline-none"
          >
            <option value="">Todas as competências</option>
            {competenceOptions.map((opt) => (
              <option key={opt.value} value={opt.value}>
                {opt.label}
              </option>
            ))}
          </select>
        </label>

        <label className="flex flex-col gap-gutter-xs">
          <span className="font-label text-label-md text-light-primary">
            Filtrar por número
          </span>
          <input
            type="text"
            value={invoiceNumber}
            onChange={(e) => setInvoiceNumber(e.target.value)}
            placeholder="Ex.: 004128"
            className="rounded bg-[#EDF2F8]/95 dark:bg-[#132B4D] border border-[#AEBED4] dark:border-[#2C4B78] px-3 py-2 text-body-md font-mono tabular-nums text-light-on-surface hover:border-[#98B9E8] focus:border-light-primary focus:ring-2 focus:ring-[#98B9E8]/40 focus:outline-none"
          />
        </label>
      </GlassCard>

      {loadError ? (
        <div
          role="alert"
          className="rounded bg-light-error-container text-light-on-error-container px-4 py-3 font-body text-body-sm flex items-center justify-between gap-3"
        >
          <span>{loadError}</span>
          <button
            type="button"
            onClick={loadInvoices}
            className="underline font-label text-label-md shrink-0"
          >
            Tentar novamente
          </button>
        </div>
      ) : null}

      <section className="w-full overflow-x-auto rounded-md bg-light-surface-container-lowest/75 backdrop-blur-xl border border-light-surface-bright shadow-sm">
        <table className="w-full text-left border-collapse">
          <thead className="bg-light-surface-container-low/60 border-b border-light-outline-variant/40">
            <tr>
              <th scope="col" className="px-4 py-3 text-light-on-surface-variant font-label text-label-md">Emissão</th>
              <th scope="col" className="px-4 py-3 text-light-on-surface-variant font-label text-label-md">Número / Série</th>
              <th scope="col" className="px-4 py-3 text-light-on-surface-variant font-label text-label-md">Emitente / Destinatário</th>
              <th scope="col" className="px-4 py-3 text-light-on-surface-variant font-label text-label-md">Tipo</th>
              <th scope="col" className="px-4 py-3 text-light-on-surface-variant font-label text-label-md">Status</th>
              <th scope="col" className="px-4 py-3 text-light-on-surface-variant font-label text-label-md text-right">Valor Total</th>
              <th scope="col" className="px-4 py-3 text-light-on-surface-variant font-label text-label-md text-right">Ações</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-light-outline-variant/30">
            {loading ? (
              <tr>
                <td colSpan={7} className="px-4 py-8 text-center font-body text-body-md text-light-on-surface-variant">
                  Carregando notas fiscais...
                </td>
              </tr>
            ) : data.items.length === 0 ? (
              <tr>
                <td colSpan={7} className="px-4 py-8 text-center font-body text-body-md text-light-on-surface-variant">
                  Nenhuma nota fiscal encontrada com os filtros selecionados.
                </td>
              </tr>
            ) : (
              data.items.map((inv) => {
                const party =
                  inv.operation_type === "INBOUND"
                    ? inv.issuer
                    : inv.recipient || inv.issuer;
                return (
                  <tr key={inv.id} className="hover:bg-light-surface-container-low/50 transition-colors">
                    <td className="px-4 py-3 font-body text-body-md tabular-nums">
                      {formatDateBR(inv.issue_date)}
                    </td>
                    <td className="px-4 py-3 font-mono text-mono-sm tabular-nums">
                      {inv.fiscal_model === "NFE" ? "NF-e" : "NFS-e"} {inv.invoice_number} / {inv.series}
                    </td>
                    <td className="px-4 py-3">
                      <div className="flex flex-col">
                        <span className="font-body text-body-md font-medium">{party.legal_name}</span>
                        <span className="font-mono text-mono-sm text-light-on-surface-variant tabular-nums">
                          {formatDocument(party.document_number)}
                        </span>
                      </div>
                    </td>
                    <td className="px-4 py-3">
                      <OperationTypeBadge type={inv.operation_type} />
                    </td>
                    <td className="px-4 py-3">
                      <InvoiceStatusBadge status={inv.status} />
                    </td>
                    <td className="px-4 py-3 text-right font-mono text-mono-sm font-semibold tabular-nums">
                      {formatCurrencyBRL(inv.total_amount)}
                    </td>
                    <td className="px-4 py-3 text-right">
                      <button
                        type="button"
                        onClick={() => setSelectedInvoiceId(inv.id)}
                        className="inline-flex items-center gap-1 px-3 py-1.5 rounded bg-light-surface-container-lowest border border-light-outline-variant/60 text-light-on-surface hover:bg-light-surface-container-low font-label text-label-md"
                      >
                        <span className="material-symbols-outlined text-[16px]" aria-hidden="true">
                          visibility
                        </span>
                        Detalhes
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
          itemLabel="notas fiscais"
          onPageChange={setPage}
        />
      </section>

      <UploadInvoiceModal
        open={uploadOpen}
        onClose={() => setUploadOpen(false)}
        onSuccess={loadInvoices}
      />

      <InvoiceDetailModal
        invoiceId={selectedInvoiceId}
        onClose={() => setSelectedInvoiceId(null)}
        onUpdated={loadInvoices}
      />
    </AppShell>
  );
}
