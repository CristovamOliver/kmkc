import { useCallback, useEffect, useState } from "react";
import { AppShell } from "../../../components/layout/AppShell";
import { Button } from "../../../components/ui/Button";
import { GlassCard } from "../../../components/ui/GlassCard";
import { useAsyncAction } from "../../../hooks/useAsyncAction";
import { reportsService } from "../../../services/reportsService";
import { useAuth } from "../../../store/AuthContext";
import {
  buildCompetenceOptions,
  formatCompetenceLabel,
  formatCurrencyBRL,
  formatDateTimeBR,
  triggerBlobDownload,
} from "../../../utils/formatters";
import { ExportReportModal } from "../components/ExportReportModal";

export function ReportsPage() {
  const { user, hasPermission } = useAuth();
  const { loading: actionLoading, error, run } = useAsyncAction();
  const competenceOptions = buildCompetenceOptions(12);

  const [competence, setCompetence] = useState(competenceOptions[0]?.value || "2026-12-01");
  const [docFilter, setDocFilter] = useState("ALL");
  const [statusFilter, setStatusFilter] = useState("ALL");
  const [summary, setSummary] = useState(null);
  const [history, setHistory] = useState({ items: [] });
  const [exportOpen, setExportOpen] = useState(false);

  const loadData = useCallback(async () => {
    const [sumRes, histRes] = await Promise.all([
      reportsService.getSummary({
        competence_month: competence,
        document_filter: docFilter,
        status: statusFilter,
      }),
      reportsService.listHistory({ page: 1, page_size: 10 }),
    ]);
    setSummary(sumRes);
    setHistory(histRes);
  }, [competence, docFilter, statusFilter]);

  useEffect(() => {
    loadData();
  }, [loadData]);

  const handleQuickExport = async (templateType, title) => {
    await run(async () => {
      await reportsService.generateExport({
        title,
        template_type: templateType,
        competence_month: competence,
        status_filter: statusFilter,
        document_filter: docFilter,
        include_xml: true,
        include_pdf: true,
        include_csv: true,
      });
      await loadData();
    });
  };

  const handleDownloadReport = async (report) => {
    await run(async () => {
      const res = await reportsService.downloadReport(report.id);
      const ext = report.export_format.toLowerCase();
      triggerBlobDownload(res.data, `${report.title.toLowerCase().replace(/\s+/g, "_")}.${ext}`);
    });
  };

  return (
    <AppShell>
      <section className="flex flex-col sm:flex-row sm:items-center justify-between gap-gutter-md">
        <div>
          <h1 className="font-headline text-headline-lg text-light-on-surface">
            Relatórios Fiscais
          </h1>
          <p className="font-body text-body-md text-light-on-surface-variant">
            Consolide volumes de notas fiscais e exporte lotes para contabilidade.
          </p>
        </div>
        {hasPermission("invoices:export") ? (
          <Button variant="primary" icon="download" onClick={() => setExportOpen(true)}>
            Exportar pacote contábil
          </Button>
        ) : null}
      </section>

      {error ? (
        <div className="rounded bg-light-error-container text-light-on-error-container px-4 py-3 font-body text-body-sm">
          {error}
        </div>
      ) : null}

      <GlassCard className="p-gutter-md grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-gutter-md">
        <label className="flex flex-col gap-gutter-xs">
          <span className="font-label text-label-md text-light-on-surface-variant">
            Competência
          </span>
          <select
            value={competence}
            onChange={(e) => setCompetence(e.target.value)}
            className="rounded bg-light-surface-container-lowest/90 border border-light-outline-variant/60 px-3 py-2 text-body-md"
          >
            {competenceOptions.map((opt) => (
              <option key={opt.value} value={opt.value}>
                {opt.label}
              </option>
            ))}
          </select>
        </label>

        <label className="flex flex-col gap-gutter-xs">
          <span className="font-label text-label-md text-light-on-surface-variant">
            Tipo de documento
          </span>
          <select
            value={docFilter}
            onChange={(e) => setDocFilter(e.target.value)}
            className="rounded bg-light-surface-container-lowest/90 border border-light-outline-variant/60 px-3 py-2 text-body-md"
          >
            <option value="ALL">Todos (NF-e e NFS-e)</option>
            <option value="NFE_INBOUND">NF-e Entrada</option>
            <option value="NFE_OUTBOUND">NF-e Saída</option>
            <option value="NFSE">NFS-e Serviços</option>
          </select>
        </label>

        <label className="flex flex-col gap-gutter-xs">
          <span className="font-label text-label-md text-light-on-surface-variant">Status</span>
          <select
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
            className="rounded bg-light-surface-container-lowest/90 border border-light-outline-variant/60 px-3 py-2 text-body-md"
          >
            <option value="ALL">Todos os status</option>
            <option value="PAID">Somente pagas</option>
            <option value="PENDING">Somente pendentes</option>
            <option value="CANCELLED">Somente canceladas</option>
          </select>
        </label>

        <label className="flex flex-col gap-gutter-xs">
          <span className="font-label text-label-md text-light-on-surface-variant">Unidade</span>
          <input
            type="text"
            readOnly
            value={summary?.unit_name || user?.unit?.trade_name || "Matriz — KMKC Transportes"}
            className="rounded bg-light-surface-container-low/70 border border-light-outline-variant/60 px-3 py-2 text-body-md text-light-on-surface-variant"
          />
        </label>
      </GlassCard>

      <section className="grid grid-cols-1 sm:grid-cols-3 gap-gutter-md items-stretch">
        <GlassCard className="h-full p-gutter-lg flex flex-col justify-between gap-gutter-sm">
          <header className="flex items-center justify-between gap-gutter-sm">
            <span className="font-title text-title-md text-light-on-surface-variant">
              Total em Notas
            </span>
            <span className="inline-flex items-center justify-center w-9 h-9 rounded bg-light-primary-container/10 text-light-primary">
              <span className="material-symbols-outlined text-[20px]" aria-hidden="true">
                summarize
              </span>
            </span>
          </header>
          <div className="flex flex-col gap-gutter-xs">
            <p className="font-headline text-display-lg-mobile sm:text-display-lg text-light-on-surface tabular-nums">
              {formatCurrencyBRL(summary?.total_amount)}
            </p>
            <p className="font-body text-body-sm text-light-on-surface-variant tabular-nums">
              {summary?.total_count || 0} documentos no período
            </p>
          </div>
        </GlassCard>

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
              {formatCurrencyBRL(summary?.inbound_amount)}
            </p>
            <p className="font-body text-body-sm text-light-on-surface-variant tabular-nums">
              {summary?.inbound_count || 0} notas de compras e serviços
            </p>
          </div>
        </GlassCard>

        <GlassCard className="h-full p-gutter-lg flex flex-col justify-between gap-gutter-sm">
          <header className="flex items-center justify-between gap-gutter-sm">
            <span className="font-title text-title-md text-light-on-surface-variant">
              Notas de Saída
            </span>
            <span className="inline-flex items-center justify-center w-9 h-9 rounded bg-light-secondary-container text-light-on-secondary-container">
              <span className="material-symbols-outlined text-[20px]" aria-hidden="true">
                arrow_upward
              </span>
            </span>
          </header>
          <div className="flex flex-col gap-gutter-xs">
            <p className="font-headline text-display-lg-mobile sm:text-display-lg text-light-on-surface tabular-nums">
              {formatCurrencyBRL(summary?.outbound_amount)}
            </p>
            <p className="font-body text-body-sm text-light-on-surface-variant tabular-nums">
              {summary?.outbound_count || 0} notas de fretamento e transporte
            </p>
          </div>
        </GlassCard>
      </section>

      <section className="grid grid-cols-1 lg:grid-cols-12 gap-gutter-lg items-stretch">
        <GlassCard className="lg:col-span-7 p-gutter-lg flex flex-col gap-gutter-md">
          <header className="flex items-center justify-between gap-gutter-sm">
            <div className="flex items-center gap-gutter-sm">
              <span className="material-symbols-outlined text-[20px] text-light-primary" aria-hidden="true">
                donut_large
              </span>
              <h2 className="font-headline text-title-lg text-light-on-surface">
                Composição por Modelo Fiscal
              </h2>
            </div>
            <span className="font-label text-label-md text-light-on-surface-variant">
              {formatCompetenceLabel(competence)}
            </span>
          </header>

          <div className="flex flex-col gap-gutter-md">
            {(summary?.composition || []).map((item, idx) => {
              const barColor =
                idx === 0
                  ? "bg-light-primary"
                  : idx === 1
                    ? "bg-light-tertiary"
                    : "bg-light-secondary";
              return (
                <div key={item.label} className="flex flex-col gap-gutter-xs">
                  <div className="flex items-center justify-between font-body text-body-md">
                    <span className="font-medium text-light-on-surface">{item.label}</span>
                    <span className="font-semibold text-light-on-surface tabular-nums">
                      {item.count} notas ({item.percentage}%)
                    </span>
                  </div>
                  <div className="w-full h-2.5 rounded-full bg-light-surface-container overflow-hidden">
                    <div
                      className={`h-full rounded-full ${barColor}`}
                      style={{ width: `${item.percentage}%` }}
                    />
                  </div>
                </div>
              );
            })}
          </div>
        </GlassCard>

        <GlassCard className="lg:col-span-5 p-gutter-lg flex flex-col gap-gutter-md">
          <header className="flex items-center gap-gutter-sm">
            <span className="material-symbols-outlined text-[20px] text-light-primary" aria-hidden="true">
              folder_zip
            </span>
            <h2 className="font-headline text-title-lg text-light-on-surface">
              Modelos de Exportação
            </h2>
          </header>

          <div className="flex flex-col gap-gutter-sm">
            <div className="rounded bg-light-surface-container-low/60 border border-light-outline-variant/40 p-3.5 flex items-center justify-between gap-gutter-sm">
              <div className="flex flex-col">
                <span className="font-label text-label-lg text-light-on-surface">
                  Planilha Geral de Notas
                </span>
                <span className="font-body text-body-sm text-light-on-surface-variant">
                  Chaves, CNPJs e valores em CSV
                </span>
              </div>
              {hasPermission("invoices:export") ? (
                <button
                  type="button"
                  disabled={actionLoading}
                  onClick={() => handleQuickExport("GENERAL_CSV", "Planilha Geral de Notas")}
                  className="inline-flex items-center gap-1 px-3 py-1.5 rounded bg-light-surface-container-lowest border border-light-outline-variant/60 font-label text-label-md text-light-primary hover:bg-light-surface-container-low shrink-0"
                >
                  <span className="material-symbols-outlined text-[16px]" aria-hidden="true">
                    table_view
                  </span>
                  Gerar
                </button>
              ) : null}
            </div>

            <div className="rounded bg-light-surface-container-low/60 border border-light-outline-variant/40 p-3.5 flex items-center justify-between gap-gutter-sm">
              <div className="flex flex-col">
                <span className="font-label text-label-lg text-light-on-surface">
                  Lote XML + DANFE (ZIP)
                </span>
                <span className="font-body text-body-sm text-light-on-surface-variant">
                  Pacote mensal para contabilidade
                </span>
              </div>
              {hasPermission("invoices:export") ? (
                <button
                  type="button"
                  disabled={actionLoading}
                  onClick={() => handleQuickExport("ACCOUNTING_ZIP", "Fechamento Fiscal — Matriz")}
                  className="inline-flex items-center gap-1 px-3 py-1.5 rounded bg-light-surface-container-lowest border border-light-outline-variant/60 font-label text-label-md text-light-primary hover:bg-light-surface-container-low shrink-0"
                >
                  <span className="material-symbols-outlined text-[16px]" aria-hidden="true">
                    archive
                  </span>
                  Gerar
                </button>
              ) : null}
            </div>

            <div className="rounded bg-light-surface-container-low/60 border border-light-outline-variant/40 p-3.5 flex items-center justify-between gap-gutter-sm">
              <div className="flex flex-col">
                <span className="font-label text-label-lg text-light-on-surface">
                  Auditoria de Pendentes
                </span>
                <span className="font-body text-body-sm text-light-on-surface-variant">
                  Notas pendentes em PDF
                </span>
              </div>
              {hasPermission("invoices:export") ? (
                <button
                  type="button"
                  disabled={actionLoading}
                  onClick={() => handleQuickExport("PENDING_AUDIT_PDF", "Auditoria de Pendentes")}
                  className="inline-flex items-center gap-1 px-3 py-1.5 rounded bg-light-surface-container-lowest border border-light-outline-variant/60 font-label text-label-md text-light-primary hover:bg-light-surface-container-low shrink-0"
                >
                  <span className="material-symbols-outlined text-[16px]" aria-hidden="true">
                    picture_as_pdf
                  </span>
                  Gerar
                </button>
              ) : null}
            </div>
          </div>
        </GlassCard>
      </section>

      <section className="flex flex-col gap-gutter-md">
        <h2 className="font-headline text-headline-md text-light-on-surface">
          Histórico de Relatórios Gerados
        </h2>
        <div className="w-full overflow-x-auto rounded-md bg-light-surface-container-lowest/75 backdrop-blur-xl border border-light-surface-bright shadow-sm">
          <table className="w-full text-left border-collapse">
            <thead className="bg-light-surface-container-low/60 border-b border-light-outline-variant/40">
              <tr>
                <th scope="col" className="px-4 py-3 text-light-on-surface-variant font-label text-label-md">Gerado em</th>
                <th scope="col" className="px-4 py-3 text-light-on-surface-variant font-label text-label-md">Relatório</th>
                <th scope="col" className="px-4 py-3 text-light-on-surface-variant font-label text-label-md">Competência</th>
                <th scope="col" className="px-4 py-3 text-light-on-surface-variant font-label text-label-md">Responsável</th>
                <th scope="col" className="px-4 py-3 text-light-on-surface-variant font-label text-label-md">Formato</th>
                <th scope="col" className="px-4 py-3 text-light-on-surface-variant font-label text-label-md text-right">Ações</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-light-outline-variant/30">
              {history.items.length === 0 ? (
                <tr>
                  <td colSpan={6} className="px-4 py-8 text-center font-body text-body-md text-light-on-surface-variant">
                    Nenhum relatório exportado ainda.
                  </td>
                </tr>
              ) : (
                history.items.map((rep) => (
                  <tr key={rep.id} className="hover:bg-light-surface-container-low/50 transition-colors">
                    <td className="px-4 py-3 font-body text-body-md tabular-nums">
                      {formatDateTimeBR(rep.created_at)}
                    </td>
                    <td className="px-4 py-3 font-body text-body-md font-medium">{rep.title}</td>
                    <td className="px-4 py-3 font-body text-body-md">
                      {formatCompetenceLabel(rep.competence_month)}
                    </td>
                    <td className="px-4 py-3 font-body text-body-md">{rep.generated_by_name}</td>
                    <td className="px-4 py-3 font-mono text-mono-sm">{rep.export_format}</td>
                    <td className="px-4 py-3 text-right">
                      <button
                        type="button"
                        onClick={() => handleDownloadReport(rep)}
                        className="inline-flex items-center gap-1 px-3 py-1.5 rounded bg-light-surface-container-lowest border border-light-outline-variant/60 text-light-on-surface hover:bg-light-surface-container-low font-label text-label-md"
                      >
                        <span className="material-symbols-outlined text-[16px]" aria-hidden="true">
                          download
                        </span>
                        Baixar
                      </button>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </section>

      <ExportReportModal
        open={exportOpen}
        defaultCompetence={competence}
        onClose={() => setExportOpen(false)}
        onGenerated={loadData}
      />
    </AppShell>
  );
}
