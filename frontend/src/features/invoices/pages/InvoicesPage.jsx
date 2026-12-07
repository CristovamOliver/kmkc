import { useCallback, useEffect, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { AppShell } from "../../../components/layout/AppShell";
import { InvoiceStatusBadge, OperationTypeBadge } from "../../../components/ui/Badge";
import { Button } from "../../../components/ui/Button";
import { GlassCard } from "../../../components/ui/GlassCard";
import { Pagination } from "../../../components/ui/Pagination";
import { useDebounce } from "../../../hooks/useDebounce";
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
  const [uploadOpen, setUploadOpen] = useState(false);
  const [selectedInvoiceId, setSelectedInvoiceId] = useState(null);

  const competenceOptions = buildCompetenceOptions(12);

  const loadInvoices = useCallback(async () => {
    setLoading(true);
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
      setData(res);
    } finally {
      setLoading(false);
    }
  }, [page, operationType, statusFilter, competenceMonth, debouncedNumber, debouncedSearch]);

  useEffect(() => {
    loadInvoices();
  }, [loadInvoices]);

  useEffect(() => {
    setPage(1);
  }, [operationType, statusFilter, competenceMonth, debouncedNumber, debouncedSearch]);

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

      <GlassCard className="p-gutter-md grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-gutter-md">
        <label className="flex flex-col gap-gutter-xs">
          <span className="font-label text-label-md text-light-on-surface-variant">
            Tipo de operação
          </span>
          <select
            value={operationType}
            onChange={(e) => setOperationType(e.target.value)}
            className="rounded bg-light-surface-container-lowest/90 border border-light-outline-variant/60 px-3 py-2 text-body-md"
          >
            <option value="">Todos os tipos</option>
            <option value="INBOUND">Entrada</option>
            <option value="OUTBOUND">Saída</option>
          </select>
        </label>

        <label className="flex flex-col gap-gutter-xs">
          <span className="font-label text-label-md text-light-on-surface-variant">Status</span>
          <select
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
            className="rounded bg-light-surface-container-lowest/90 border border-light-outline-variant/60 px-3 py-2 text-body-md"
          >
            <option value="">Todos os status</option>
            <option value="PAID">Pago</option>
            <option value="PENDING">Pendente</option>
            <option value="CANCELLED">Cancelada</option>
          </select>
        </label>

        <label className="flex flex-col gap-gutter-xs">
          <span className="font-label text-label-md text-light-on-surface-variant">
            Competência
          </span>
          <select
            value={competenceMonth}
            onChange={(e) => setCompetenceMonth(e.target.value)}
            className="rounded bg-light-surface-container-lowest/90 border border-light-outline-variant/60 px-3 py-2 text-body-md"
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
          <span className="font-label text-label-md text-light-on-surface-variant">
            Filtrar por número
          </span>
          <input
            type="text"
            value={invoiceNumber}
            onChange={(e) => setInvoiceNumber(e.target.value)}
            placeholder="Ex.: 004128"
            className="rounded bg-light-surface-container-lowest/90 border border-light-outline-variant/60 px-3 py-2 text-body-md"
          />
        </label>
      </GlassCard>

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
                    <td className="px-4 py-3 text-right font-body text-body-md font-semibold tabular-nums">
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
