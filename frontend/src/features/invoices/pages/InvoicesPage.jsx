import { useCallback, useEffect, useRef, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { AppShell } from "../../../components/layout/AppShell";
import { Button } from "../../../components/ui/Button";
import { GlassCard } from "../../../components/ui/GlassCard";
import { Pagination } from "../../../components/ui/Pagination";
import { useDebounce } from "../../../hooks/useDebounce";
import { extractErrorMessage } from "../../../services/apiClient";
import { invoicesService } from "../../../services/invoicesService";
import { useAuth } from "../../../store/AuthContext";
import { buildCompetenceOptions } from "../../../utils/formatters";
import { InvoiceDetailModal } from "../components/InvoiceDetailModal";
import { InvoicesTable } from "../components/InvoicesTable";
import { PdfPreviewModal } from "../components/PdfPreviewModal";
import { UploadInvoiceModal } from "../components/UploadInvoiceModal";

export function InvoicesPage() {
  const { hasPermission } = useAuth();
  const [searchParams] = useSearchParams();

  const [search, setSearch] = useState(searchParams.get("search") || "");
  const debouncedSearch = useDebounce(search, 350);

  const [operationType, setOperationType] = useState("");
  const [statusFilter, setStatusFilter] = useState("");
  const [competenceMonth, setCompetenceMonth] = useState("");

  const [page, setPage] = useState(1);
  const pageSize = 20;

  const [data, setData] = useState({ items: [], total: 0, page: 1, total_pages: 0 });
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState("");
  const [uploadOpen, setUploadOpen] = useState(false);
  const [selectedInvoiceId, setSelectedInvoiceId] = useState(null);
  const [previewInvoice, setPreviewInvoice] = useState(null);
  const requestIdRef = useRef(0);
  const prevFiltersRef = useRef({
    operationType,
    statusFilter,
    competenceMonth,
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
  }, [page, operationType, statusFilter, competenceMonth, debouncedSearch]);

  useEffect(() => {
    const prev = prevFiltersRef.current;
    const filtersChanged =
      prev.operationType !== operationType ||
      prev.statusFilter !== statusFilter ||
      prev.competenceMonth !== competenceMonth ||
      prev.debouncedSearch !== debouncedSearch;

    prevFiltersRef.current = {
      operationType,
      statusFilter,
      competenceMonth,
      debouncedSearch,
    };

    if (filtersChanged && page !== 1) {
      setPage(1);
      return;
    }
    loadInvoices();
  }, [loadInvoices, page, operationType, statusFilter, competenceMonth, debouncedSearch]);

  const handleUpdateReceivablePercentage = useCallback(async (invoice, percentage) => {
    setLoadError("");
    try {
      const updated = await invoicesService.updateInvoice(
        invoice.id,
        { receivable_percentage: percentage },
        { skipOverlay: true }
      );
      setData((prev) => ({
        ...prev,
        items: (prev.items || []).map((it) =>
          it.id === invoice.id
            ? { ...it, receivable_percentage: updated.receivable_percentage }
            : it
        ),
      }));
    } catch (err) {
      setLoadError(extractErrorMessage(err));
      throw err;
    }
  }, []);

  return (
    <AppShell showSearch={false}>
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
            Enviar notas fiscais
          </Button>
        ) : null}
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
                aria-label="Buscar notas fiscais"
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
              className="w-full h-[42px] rounded bg-[#EDF2F8]/95 dark:bg-[#132B4D] border border-[#AEBED4] dark:border-[#2C4B78] px-3 py-2 text-body-md text-light-on-surface hover:border-[#98B9E8] focus:border-light-primary focus:ring-2 focus:ring-[#98B9E8]/40 focus:outline-none"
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
              className="w-full h-[42px] rounded bg-[#EDF2F8]/95 dark:bg-[#132B4D] border border-[#AEBED4] dark:border-[#2C4B78] px-3 py-2 text-body-md text-light-on-surface hover:border-[#98B9E8] focus:border-light-primary focus:ring-2 focus:ring-[#98B9E8]/40 focus:outline-none"
            >
              <option value="">Todas as competências</option>
              {competenceOptions.map((opt) => (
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
            onClick={loadInvoices}
            className="underline font-label text-label-md shrink-0"
          >
            Tentar novamente
          </button>
        </div>
      ) : null}

      <section>
        <InvoicesTable
          invoices={data.items}
          loading={loading}
          emptyMessage="Nenhuma nota fiscal encontrada com os filtros selecionados."
          onEdit={(id) => setSelectedInvoiceId(id)}
          onViewPdf={(inv) => setPreviewInvoice(inv)}
          onUpdateReceivablePercentage={handleUpdateReceivablePercentage}
          footer={
            <Pagination
              page={data.page}
              totalPages={data.total_pages}
              total={data.total}
              pageSize={pageSize}
              itemLabel="notas fiscais"
              onPageChange={setPage}
            />
          }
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

      <PdfPreviewModal
        invoice={previewInvoice}
        onClose={() => setPreviewInvoice(null)}
      />
    </AppShell>
  );
}
