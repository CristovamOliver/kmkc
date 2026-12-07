import { useCallback, useEffect, useRef, useState } from "react";
import { Link } from "react-router-dom";
import { AppShell } from "../../../components/layout/AppShell";
import { InvoiceStatusBadge, OperationTypeBadge } from "../../../components/ui/Badge";
import { GlassCard } from "../../../components/ui/GlassCard";
import { invoicesService } from "../../../services/invoicesService";
import { extractErrorMessage } from "../../../services/apiClient";
import { useAuth } from "../../../store/AuthContext";
import { formatCurrencyBRL, formatDateBR } from "../../../utils/formatters";
import { InvoiceDetailModal } from "../../invoices/components/InvoiceDetailModal";
import { UploadInvoiceModal } from "../../invoices/components/UploadInvoiceModal";
import { WeeklyVolumeChart } from "../components/WeeklyVolumeChart";

export function DashboardPage() {
  const { user, hasPermission } = useAuth();
  const [search, setSearch] = useState("");
  const [dashboard, setDashboard] = useState(null);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState("");
  const [uploadOpen, setUploadOpen] = useState(false);
  const [droppedFile, setDroppedFile] = useState(null);
  const [selectedInvoiceId, setSelectedInvoiceId] = useState(null);
  const fileInputRef = useRef(null);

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

  useEffect(() => {
    loadDashboard();
  }, [loadDashboard]);

  const handleFilePicked = (file) => {
    if (!file) return;
    setDroppedFile(file);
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
    <AppShell searchQuery={search} onSearchChange={setSearch}>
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
              if (hasPermission("invoices:upload") && e.dataTransfer.files?.[0]) {
                handleFilePicked(e.dataTransfer.files[0]);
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
              Enviar Nota Fiscal
            </h2>
            <p className="font-body text-body-sm text-light-on-surface-variant">
              Arraste um arquivo PDF DANFE ou XML para registrar no sistema.
            </p>
            <input
              ref={fileInputRef}
              type="file"
              accept=".pdf,.xml,application/pdf,application/xml,text/xml"
              className="hidden"
              onChange={(e) => {
                handleFilePicked(e.target.files?.[0]);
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
                <span className="font-label text-label-lg">Selecionar arquivo</span>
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
              <span>Suporta PDF DANFE e XML NF-e / NFS-e</span>
            </div>
            <div className="flex items-center gap-gutter-xs font-body text-body-sm">
              <span className="material-symbols-outlined text-[16px] text-success" aria-hidden="true">
                verified
              </span>
              <span>Leitura automática de chave de acesso</span>
            </div>
          </footer>
        </GlassCard>
      </section>

      <section className="flex flex-col gap-gutter-md">
        <div className="flex items-center justify-between gap-gutter-md">
          <h2 className="font-headline text-headline-md text-light-on-surface">
            Últimas Notas Fiscais
          </h2>
          <Link
            to="/notas-fiscais"
            className="inline-flex items-center gap-gutter-xs font-label text-label-md text-light-primary hover:underline"
          >
            <span>Ver todas</span>
            <span className="material-symbols-outlined text-[16px]" aria-hidden="true">
              arrow_forward
            </span>
          </Link>
        </div>

        <div className="w-full overflow-x-auto rounded-md bg-light-surface-container-lowest/75 backdrop-blur-xl border border-light-surface-bright shadow-sm">
          <table className="w-full text-left border-collapse">
            <thead className="bg-light-surface-container-low/60 border-b border-light-outline-variant/40">
              <tr>
                <th scope="col" className="px-4 py-3 text-light-on-surface-variant font-label text-label-md">Emissão</th>
                <th scope="col" className="px-4 py-3 text-light-on-surface-variant font-label text-label-md">Emitente / Destinatário</th>
                <th scope="col" className="px-4 py-3 text-light-on-surface-variant font-label text-label-md">Número</th>
                <th scope="col" className="px-4 py-3 text-light-on-surface-variant font-label text-label-md">Tipo</th>
                <th scope="col" className="px-4 py-3 text-light-on-surface-variant font-label text-label-md">Status</th>
                <th scope="col" className="px-4 py-3 text-light-on-surface-variant font-label text-label-md text-right">Valor</th>
                <th scope="col" className="px-4 py-3 text-light-on-surface-variant font-label text-label-md text-right">Ações</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-light-outline-variant/30">
              {(dashboard?.recent_invoices || []).length === 0 ? (
                <tr>
                  <td colSpan={7} className="px-4 py-8 text-center font-body text-body-md text-light-on-surface-variant">
                    Nenhuma nota fiscal registrada ainda. Envie um arquivo PDF ou XML acima.
                  </td>
                </tr>
              ) : (
                dashboard.recent_invoices.map((inv) => (
                  <tr key={inv.id} className="hover:bg-light-surface-container-low/50 transition-colors">
                    <td className="px-4 py-3 font-body text-body-md tabular-nums">
                      {formatDateBR(inv.issue_date)}
                    </td>
                    <td className="px-4 py-3 font-body text-body-md font-medium">
                      {inv.operation_type === "INBOUND"
                        ? inv.issuer.legal_name
                        : inv.recipient?.legal_name || inv.issuer.legal_name}
                    </td>
                    <td className="px-4 py-3 font-mono text-mono-sm tabular-nums">
                      {inv.fiscal_model === "NFE" ? "NF-e" : "NFS-e"} {inv.invoice_number}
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
                        Visualizar
                      </button>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </section>

      <UploadInvoiceModal
        open={uploadOpen}
        initialFile={droppedFile}
        onClose={() => {
          setUploadOpen(false);
          setDroppedFile(null);
        }}
        onSuccess={loadDashboard}
      />

      <InvoiceDetailModal
        invoiceId={selectedInvoiceId}
        onClose={() => setSelectedInvoiceId(null)}
        onUpdated={loadDashboard}
      />
    </AppShell>
  );
}
