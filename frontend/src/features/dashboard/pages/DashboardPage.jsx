import { useCallback, useEffect, useRef, useState } from "react";
import { Link } from "react-router-dom";
import { AppShell } from "../../../components/layout/AppShell";
import { GlassCard } from "../../../components/ui/GlassCard";
import { useDebounce } from "../../../hooks/useDebounce";
import { invoicesService } from "../../../services/invoicesService";
import { extractErrorMessage } from "../../../services/apiClient";
import { useAuth } from "../../../store/AuthContext";
import { formatDateBR } from "../../../utils/formatters";
import { InvoiceDetailModal } from "../../invoices/components/InvoiceDetailModal";
import { InvoicesTable } from "../../invoices/components/InvoicesTable";
import { PdfPreviewModal } from "../../invoices/components/PdfPreviewModal";
import { UploadInvoiceModal } from "../../invoices/components/UploadInvoiceModal";
import { WeeklyVolumeChart } from "../components/WeeklyVolumeChart";

export function DashboardPage() {
  const { user, hasPermission } = useAuth();
  const [search, setSearch] = useState("");
  const debouncedSearch = useDebounce(search, 300);
  const [dashboard, setDashboard] = useState(null);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState("");
  const [searchResults, setSearchResults] = useState({ items: [], total: 0 });
  const [searchLoading, setSearchLoading] = useState(false);
  const [uploadOpen, setUploadOpen] = useState(false);
  const [droppedFiles, setDroppedFiles] = useState([]);
  const [selectedInvoiceId, setSelectedInvoiceId] = useState(null);
  const [previewInvoice, setPreviewInvoice] = useState(null);
  const fileInputRef = useRef(null);
  const resultsSectionRef = useRef(null);
  const searchReqIdRef = useRef(0);

  const loadDashboard = useCallback(async () => {
    setLoading(true);
    setLoadError("");
    try {
      const data = await invoicesService.getDashboard();
      setDashboard(data);
    } catch (err) {
      setLoadError(extractErrorMessage(err));
    } finally {
      setLoading(false);
    }
  }, []);

  const runSearch = useCallback(async (term) => {
    const trimmed = term.trim();
    const reqId = ++searchReqIdRef.current;
    if (!trimmed) {
      setSearchResults({ items: [], total: 0 });
      setSearchLoading(false);
      return;
    }
    setSearchLoading(true);
    try {
      const res = await invoicesService.listInvoices({
        page: 1,
        page_size: 20,
        search: trimmed,
      });
      if (reqId === searchReqIdRef.current) {
        setSearchResults({ items: res.items || [], total: res.total || 0 });
      }
    } catch (err) {
      if (reqId === searchReqIdRef.current) {
        setLoadError(extractErrorMessage(err));
      }
    } finally {
      if (reqId === searchReqIdRef.current) {
        setSearchLoading(false);
      }
    }
  }, []);

  useEffect(() => {
    loadDashboard();
  }, [loadDashboard]);

  useEffect(() => {
    runSearch(debouncedSearch);
  }, [debouncedSearch, runSearch]);

  const handleRefreshAll = useCallback(() => {
    loadDashboard();
    if (search.trim()) {
      runSearch(search);
    }
  }, [loadDashboard, runSearch, search]);

  const handleUpdateReceivablePercentage = useCallback(async (invoice, percentage) => {
    setLoadError("");
    try {
      const updated = await invoicesService.updateInvoice(
        invoice.id,
        { receivable_percentage: percentage },
        { skipOverlay: true }
      );
      setDashboard((prev) =>
        prev
          ? {
              ...prev,
              recent_invoices: (prev.recent_invoices || []).map((it) =>
                it.id === invoice.id
                  ? { ...it, receivable_percentage: updated.receivable_percentage }
                  : it
              ),
            }
          : prev
      );
      setSearchResults((prev) => ({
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

  const handleSearchSubmit = useCallback(
    (term) => {
      runSearch(term);
      if (term && resultsSectionRef.current) {
        const prefersReduced = window.matchMedia?.("(prefers-reduced-motion: reduce)").matches;
        resultsSectionRef.current.scrollIntoView({
          behavior: prefersReduced ? "auto" : "smooth",
          block: "start",
        });
      }
    },
    [runSearch]
  );

  const isSearching = Boolean(search.trim());

  const handleFilesPicked = (fileList) => {
    const picked = Array.from(fileList || []).filter(Boolean);
    if (picked.length === 0) return;
    setDroppedFiles(picked);
    setUploadOpen(true);
  };

  const kpis = dashboard?.kpis || {
    inbound_count: 0,
    outbound_count: 0,
    pending_count: 0,
    paid_count: 0,
    cancelled_count: 0,
    inbound_week_delta: 0,
  };

  const firstName = user?.full_name?.split(" ")[0] || "Usuário";

  return (
    <AppShell
      searchQuery={search}
      onSearchChange={setSearch}
      onSearchSubmit={handleSearchSubmit}
    >
      <section className="flex flex-col sm:flex-row sm:items-center justify-between gap-gutter-md">
        <div>
          <h1 className="font-headline text-headline-lg text-light-on-surface">
            Olá, {firstName}
          </h1>
          <p className="font-body text-body-md text-light-on-surface-variant">
            Resumo operacional de notas fiscais desta semana ({user?.unit?.trade_name || "Matriz"}).
          </p>
        </div>
        {dashboard ? (
          <div className="inline-flex items-center gap-gutter-sm px-3.5 py-2 rounded bg-light-surface-container-lowest/75 backdrop-blur-xl border border-light-surface-bright shadow-sm self-start sm:self-auto">
            <span className="material-symbols-outlined text-[18px] text-light-primary" aria-hidden="true">
              calendar_today
            </span>
            <span className="font-label text-label-md text-light-on-surface tabular-nums">
              {formatDateBR(dashboard.period_start)} a {formatDateBR(dashboard.period_end)}
            </span>
          </div>
        ) : null}
      </section>

      {loadError ? (
        <div
          role="alert"
          className="rounded bg-light-error-container text-light-on-error-container px-4 py-3 font-body text-body-sm flex items-center justify-between gap-3"
        >
          <span>{loadError}</span>
          <button
            type="button"
            onClick={loadDashboard}
            className="underline font-label text-label-md shrink-0"
          >
            Tentar novamente
          </button>
        </div>
      ) : null}

      <section aria-label="Indicadores de notas fiscais" className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-gutter-md items-stretch">
        <GlassCard className="h-full p-gutter-lg flex flex-col justify-between gap-gutter-sm">
          <header className="flex items-center justify-between gap-gutter-sm">
            <span className="font-title text-title-md text-light-on-surface-variant">
              Notas de Entrada
            </span>
            <span className="inline-flex items-center justify-center w-9 h-9 rounded bg-success-container text-on-success-container">
              <span className="material-symbols-outlined text-[20px]" aria-hidden="true">
                arrow_downward
              </span>
            </span>
          </header>
          <div className="flex flex-col gap-gutter-xs">
            <p className="font-headline text-display-lg-mobile sm:text-display-lg text-light-on-surface tabular-nums">
              {loading ? "—" : kpis.inbound_count}
            </p>
            <p className="font-body text-body-sm text-success flex items-center gap-gutter-xs tabular-nums">
              <span className="material-symbols-outlined text-[16px]" aria-hidden="true">
                trending_up
              </span>
              <span>+{kpis.inbound_week_delta} recebidas esta semana</span>
            </p>
          </div>
        </GlassCard>

        <GlassCard className="h-full p-gutter-lg flex flex-col justify-between gap-gutter-sm">
          <header className="flex items-center justify-between gap-gutter-sm">
            <span className="font-title text-title-md text-light-on-surface-variant">
              Notas Pagas
            </span>
            <span className="inline-flex items-center justify-center w-9 h-9 rounded bg-light-primary-container/10 text-light-primary">
              <span className="material-symbols-outlined text-[20px]" aria-hidden="true">
                check_circle
              </span>
            </span>
          </header>
          <div className="flex flex-col gap-gutter-xs">
            <p className="font-headline text-display-lg-mobile sm:text-display-lg text-light-on-surface tabular-nums">
              {loading ? "—" : kpis.paid_count}
            </p>
            <p className="font-body text-body-sm text-light-on-surface-variant tabular-nums">
              {kpis.outbound_count} notas de saída registradas
            </p>
          </div>
        </GlassCard>

        <GlassCard className="h-full p-gutter-lg flex flex-col justify-between gap-gutter-sm">
          <header className="flex items-center justify-between gap-gutter-sm">
            <span className="font-title text-title-md text-light-on-surface-variant">Pendentes</span>
            <span className="inline-flex items-center justify-center w-9 h-9 rounded bg-warning-container text-on-warning-container">
              <span className="material-symbols-outlined text-[20px]" aria-hidden="true">
                schedule
              </span>
            </span>
          </header>
          <div className="flex flex-col gap-gutter-xs">
            <p className="font-headline text-display-lg-mobile sm:text-display-lg text-light-on-surface tabular-nums">
              {loading ? "—" : kpis.pending_count}
            </p>
            <p className="font-body text-body-sm text-warning flex items-center gap-gutter-xs">
              <span className="material-symbols-outlined text-[16px]" aria-hidden="true">
                pending_actions
              </span>
              <span>Aguardando pagamento / baixa</span>
            </p>
          </div>
        </GlassCard>

        <GlassCard className="h-full p-gutter-lg flex flex-col justify-between gap-gutter-sm">
          <header className="flex items-center justify-between gap-gutter-sm">
            <span className="font-title text-title-md text-light-on-surface-variant">
              Canceladas
            </span>
            <span className="inline-flex items-center justify-center w-9 h-9 rounded bg-light-secondary-container text-light-on-secondary-container">
              <span className="material-symbols-outlined text-[20px]" aria-hidden="true">
                cancel
              </span>
            </span>
          </header>
          <div className="flex flex-col gap-gutter-xs">
            <p className="font-headline text-display-lg-mobile sm:text-display-lg text-light-on-surface tabular-nums">
              {loading ? "—" : kpis.cancelled_count}
            </p>
            <p className="font-body text-body-sm text-light-secondary flex items-center gap-gutter-xs">
              <span className="material-symbols-outlined text-[16px]" aria-hidden="true">
                info
              </span>
              <span>Documentos cancelados</span>
            </p>
          </div>
        </GlassCard>
      </section>

      <section className="grid grid-cols-1 lg:grid-cols-12 gap-gutter-lg items-stretch">
        <WeeklyVolumeChart data={dashboard?.weekly_volume || []} />

        <GlassCard className="lg:col-span-4 p-gutter-lg flex flex-col justify-between gap-gutter-md">
          <div
            onDragOver={(e) => e.preventDefault()}
            onDrop={(e) => {
              e.preventDefault();
              if (hasPermission("invoices:upload") && e.dataTransfer.files?.length) {
                handleFilesPicked(e.dataTransfer.files);
              }
            }}
            className="flex-1 rounded border-2 border-dashed border-light-outline-variant/70 bg-light-surface-container-low/40 p-gutter-lg flex flex-col items-center justify-center text-center gap-gutter-sm"
          >
            <span className="inline-flex items-center justify-center w-12 h-12 rounded-full bg-light-primary-container/10 text-light-primary">
              <span className="material-symbols-outlined text-[24px]" aria-hidden="true">
                cloud_upload
              </span>
            </span>
            <h2 className="font-headline text-title-lg text-light-on-surface">
              Enviar Notas Fiscais
            </h2>
            <p className="font-body text-body-sm text-light-on-surface-variant">
              Arraste até 10 arquivos PDF DANFE ou XML para registrar no sistema.
            </p>
            <input
              ref={fileInputRef}
              type="file"
              multiple
              accept=".pdf,.xml,application/pdf,application/xml,text/xml"
              className="hidden"
              onChange={(e) => {
                handleFilesPicked(e.target.files);
                e.target.value = "";
              }}
            />
            {hasPermission("invoices:upload") ? (
              <button
                type="button"
                onClick={() => fileInputRef.current?.click()}
                className="mt-2 inline-flex items-center justify-center gap-gutter-sm px-4 py-2.5 rounded bg-light-primary text-light-on-primary shadow-sm hover:bg-light-primary-container transition-colors duration-state-change"
              >
                <span className="material-symbols-outlined text-[18px]" aria-hidden="true">
                  upload_file
                </span>
                <span className="font-label text-label-lg">Selecionar arquivos</span>
              </button>
            ) : (
              <span className="font-body text-body-sm text-light-on-surface-variant">
                Perfil sem permissão de envio
              </span>
            )}
          </div>
          <footer className="flex flex-col gap-gutter-xs text-light-on-surface-variant">
            <div className="flex items-center gap-gutter-xs font-body text-body-sm">
              <span className="material-symbols-outlined text-[16px] text-success" aria-hidden="true">
                check_circle
              </span>
              <span>PDF DANFE e XML até 60 MB por documento</span>
            </div>
            <div className="flex items-center gap-gutter-xs font-body text-body-sm">
              <span className="material-symbols-outlined text-[16px] text-success" aria-hidden="true">
                verified
              </span>
              <span>Até 10 arquivos por vez com leitura automática</span>
            </div>
          </footer>
        </GlassCard>
      </section>

      <section ref={resultsSectionRef} className="flex flex-col gap-gutter-md scroll-mt-24">
        <div className="flex flex-wrap items-center justify-between gap-gutter-md">
          <div className="flex flex-wrap items-center gap-gutter-sm">
            <h2 className="font-headline text-headline-md text-light-on-surface">
              {isSearching
                ? `Resultados da busca (${searchResults.total})`
                : "Últimas Notas Fiscais"}
            </h2>
            {isSearching ? (
              <button
                type="button"
                onClick={() => setSearch("")}
                className="inline-flex items-center gap-1 px-2.5 py-1 rounded-full bg-light-surface-container-low border border-light-outline-variant/50 font-label text-label-sm text-light-on-surface-variant hover:text-light-on-surface transition-colors"
              >
                <span>&ldquo;{search.trim()}&rdquo;</span>
                <span className="material-symbols-outlined text-[14px]" aria-hidden="true">
                  close
                </span>
              </button>
            ) : null}
          </div>
          <Link
            to={
              isSearching
                ? `/notas-fiscais?search=${encodeURIComponent(search.trim())}`
                : "/notas-fiscais"
            }
            className="inline-flex items-center gap-gutter-xs font-label text-label-md text-light-primary hover:underline"
          >
            <span>Ver todas</span>
            <span className="material-symbols-outlined text-[16px]" aria-hidden="true">
              arrow_forward
            </span>
          </Link>
        </div>

        <InvoicesTable
          invoices={isSearching ? searchResults.items : dashboard?.recent_invoices || []}
          loading={isSearching ? searchLoading : loading}
          emptyMessage={
            isSearching
              ? `Nenhuma nota fiscal encontrada para "${search.trim()}".`
              : "Nenhuma nota fiscal registrada ainda. Envie um arquivo PDF ou XML acima."
          }
          onEdit={(id) => setSelectedInvoiceId(id)}
          onViewPdf={(inv) => setPreviewInvoice(inv)}
          onUpdateReceivablePercentage={handleUpdateReceivablePercentage}
        />
      </section>

      <UploadInvoiceModal
        open={uploadOpen}
        initialFiles={droppedFiles}
        onClose={() => {
          setUploadOpen(false);
          setDroppedFiles([]);
        }}
        onSuccess={handleRefreshAll}
      />

      <InvoiceDetailModal
        invoiceId={selectedInvoiceId}
        onClose={() => setSelectedInvoiceId(null)}
        onUpdated={handleRefreshAll}
      />

      <PdfPreviewModal
        invoice={previewInvoice}
        onClose={() => setPreviewInvoice(null)}
      />
    </AppShell>
  );
}
