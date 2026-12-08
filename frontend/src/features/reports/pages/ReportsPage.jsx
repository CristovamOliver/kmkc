import { useCallback, useEffect, useState } from "react";
import { AppShell } from "../../../components/layout/AppShell";
import { Button } from "../../../components/ui/Button";
import { GlassCard } from "../../../components/ui/GlassCard";
import { Modal } from "../../../components/ui/Modal";
import { useAsyncAction } from "../../../hooks/useAsyncAction";
import { extractErrorMessage } from "../../../services/apiClient";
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
  const isAdmin = user?.role?.code === "admin";
  const { loading: actionLoading, error, run } = useAsyncAction();
  const competenceOptions = buildCompetenceOptions(12);

  const [competence, setCompetence] = useState(competenceOptions[0]?.value || "2026-12-01");
  const [docFilter, setDocFilter] = useState("ALL");
  const [statusFilter, setStatusFilter] = useState("ALL");
  const [summary, setSummary] = useState(null);
  const [history, setHistory] = useState({ items: [] });
  const [loadError, setLoadError] = useState("");
  const [feedbackMessage, setFeedbackMessage] = useState("");
  const [exportOpen, setExportOpen] = useState(false);
  const [selectedIds, setSelectedIds] = useState([]);
  const [confirmDelete, setConfirmDelete] = useState(null);

  const loadData = useCallback(async () => {
    setLoadError("");
    try {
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
      setSelectedIds((prev) => {
        const validIds = new Set((histRes.items || []).map((item) => item.id));
        return prev.filter((id) => validIds.has(id));
      });
    } catch (err) {
      setLoadError(extractErrorMessage(err));
    }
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
    setFeedbackMessage("");
    try {
      await run(async () => {
        const res = await reportsService.downloadReport(report.id);
        const ext = report.export_format.toLowerCase();
        triggerBlobDownload(res.data, `${report.title.toLowerCase().replace(/\s+/g, "_")}.${ext}`);
      });
    } catch {
      // Erro exibido pelo useAsyncAction
    }
  };

  const toggleSelectOne = (reportId) => {
    setSelectedIds((prev) =>
      prev.includes(reportId) ? prev.filter((id) => id !== reportId) : [...prev, reportId]
    );
  };

  const allSelected =
    history.items.length > 0 && selectedIds.length === history.items.length;

  const toggleSelectAll = () => {
    if (allSelected) {
      setSelectedIds([]);
    } else {
      setSelectedIds(history.items.map((rep) => rep.id));
    }
  };

  const handleConfirmDelete = async () => {
    if (!confirmDelete) return;
    setFeedbackMessage("");
    try {
      await run(async () => {
        if (confirmDelete.mode === "single") {
          const res = await reportsService.deleteReport(confirmDelete.report.id);
          setFeedbackMessage(res.message || "Relatório removido do histórico.");
        } else if (confirmDelete.mode === "selected") {
          const res = await reportsService.bulkDeleteReports({
            reportIds: confirmDelete.ids,
            clearAll: false,
          });
          setFeedbackMessage(res.message);
        } else if (confirmDelete.mode === "all") {
          const res = await reportsService.bulkDeleteReports({
            clearAll: true,
          });
          setFeedbackMessage(res.message);
        }
        setConfirmDelete(null);
        setSelectedIds([]);
        await loadData();
      });
    } catch {
      // Erro exibido pelo useAsyncAction
    }
  };

  return (
    <AppShell showSearch={false}>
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

      {error || loadError ? (
        <div
          role="alert"
          className="rounded bg-light-error-container text-light-on-error-container px-4 py-3 font-body text-body-sm flex items-center justify-between gap-3"
        >
          <span>{error || loadError}</span>
          {loadError ? (
            <button
              type="button"
              onClick={loadData}
              className="underline font-label text-label-md shrink-0"
            >
              Tentar novamente
            </button>
          ) : null}
        </div>
      ) : null}

      <GlassCard className="p-gutter-md border-t-2 border-t-[#98B9E8] dark:border-t-[#E05252] bg-[#DCE4F0]/90 dark:bg-[#0E223E]/90">
        <div className="mx-auto max-w-4xl grid grid-cols-1 sm:grid-cols-3 gap-gutter-md">
          <label className="flex flex-col gap-gutter-xs">
            <span className="font-label text-label-md text-light-primary">
              Competência
            </span>
            <select
              value={competence}
              onChange={(e) => setCompetence(e.target.value)}
              className="rounded bg-[#EDF2F8]/95 dark:bg-[#132B4D] border border-[#AEBED4] dark:border-[#2C4B78] px-3 py-2 text-body-md text-light-on-surface hover:border-[#98B9E8] focus:border-light-primary focus:ring-2 focus:ring-[#98B9E8]/40 focus:outline-none"
            >
              {competenceOptions.map((opt) => (
                <option key={opt.value} value={opt.value}>
                  {opt.label}
                </option>
              ))}
            </select>
          </label>

          <label className="flex flex-col gap-gutter-xs">
            <span className="font-label text-label-md text-light-primary">
              Tipo de documento
            </span>
            <select
              value={docFilter}
              onChange={(e) => setDocFilter(e.target.value)}
              className="rounded bg-[#EDF2F8]/95 dark:bg-[#132B4D] border border-[#AEBED4] dark:border-[#2C4B78] px-3 py-2 text-body-md text-light-on-surface hover:border-[#98B9E8] focus:border-light-primary focus:ring-2 focus:ring-[#98B9E8]/40 focus:outline-none"
            >
              <option value="ALL">Todos</option>
              <option value="NFE_INBOUND">NF-e Entrada</option>
              <option value="NFE_OUTBOUND">NF-e Saída</option>
            </select>
          </label>

          <label className="flex flex-col gap-gutter-xs">
            <span className="font-label text-label-md text-light-primary">Status</span>
            <select
              value={statusFilter}
              onChange={(e) => setStatusFilter(e.target.value)}
              className="rounded bg-[#EDF2F8]/95 dark:bg-[#132B4D] border border-[#AEBED4] dark:border-[#2C4B78] px-3 py-2 text-body-md text-light-on-surface hover:border-[#98B9E8] focus:border-light-primary focus:ring-2 focus:ring-[#98B9E8]/40 focus:outline-none"
            >
              <option value="ALL">Todos os status</option>
              <option value="PAID">Somente pagas</option>
              <option value="PENDING">Somente pendentes</option>
              <option value="CANCELLED">Somente canceladas</option>
            </select>
          </label>
        </div>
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
            <p className="font-mono text-display-lg-mobile sm:text-display-lg text-light-on-surface tabular-nums">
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
            <p className="font-mono text-display-lg-mobile sm:text-display-lg text-light-on-surface tabular-nums">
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
            <p className="font-mono text-display-lg-mobile sm:text-display-lg text-light-on-surface tabular-nums">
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
              const barColor = idx === 0 ? "bg-light-primary" : "bg-light-secondary";
              return (
                <div key={item.label} className="flex flex-col gap-gutter-xs">
                  <div className="flex items-center justify-between font-body text-body-md">
                    <span className="font-medium text-light-on-surface">{item.label}</span>
                    <span className="font-semibold text-light-on-surface tabular-nums">
                      {item.count} notas ({item.percentage}%)
                    </span>
                  </div>
                  <div
                    role="progressbar"
                    aria-label={item.label}
                    aria-valuemin={0}
                    aria-valuemax={100}
                    aria-valuenow={Math.round(item.percentage)}
                    className="w-full h-2.5 rounded-full bg-light-surface-container overflow-hidden"
                  >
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
                  Razão social, CNPJ/CPF, valor total, valor a receber (5%) e totais em CSV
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
                  Gerar relatório
                </button>
              ) : null}
            </div>

            <div className="rounded bg-light-surface-container-low/60 border border-light-outline-variant/40 p-3.5 flex items-center justify-between gap-gutter-sm">
              <div className="flex flex-col">
                <span className="font-label text-label-lg text-light-on-surface">
                  Auditoria de Pendentes
                </span>
                <span className="font-body text-body-sm text-light-on-surface-variant">
                  Notas pendentes em PDF com valor total, valor a receber (5%) e somatório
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
                  Gerar PDF
                </button>
              ) : null}
            </div>
          </div>
        </GlassCard>
      </section>

      <section className="flex flex-col gap-gutter-md">
        <div className="flex flex-wrap items-center justify-between gap-gutter-sm">
          <h2 className="font-headline text-headline-md text-light-on-surface">
            Histórico de Relatórios Gerados
          </h2>
          {isAdmin && history.items.length > 0 ? (
            <div className="flex flex-wrap items-center gap-gutter-sm">
              {selectedIds.length > 0 ? (
                <Button
                  variant="danger"
                  icon="delete_sweep"
                  disabled={actionLoading}
                  onClick={() => setConfirmDelete({ mode: "selected", ids: selectedIds })}
                >
                  Excluir selecionados ({selectedIds.length})
                </Button>
              ) : null}
              <Button
                variant="secondary"
                icon="delete_forever"
                disabled={actionLoading}
                onClick={() => setConfirmDelete({ mode: "all" })}
              >
                Limpar histórico
              </Button>
            </div>
          ) : null}
        </div>

        {feedbackMessage ? (
          <div
            role="status"
            className="rounded bg-success-container text-on-success-container px-4 py-3 font-body text-body-sm flex items-center justify-between gap-3"
          >
            <span>{feedbackMessage}</span>
            <button
              type="button"
              onClick={() => setFeedbackMessage("")}
              aria-label="Fechar aviso"
              className="inline-flex items-center justify-center w-6 h-6 rounded-full hover:bg-black/10"
            >
              <span className="material-symbols-outlined text-[16px]" aria-hidden="true">
                close
              </span>
            </button>
          </div>
        ) : null}

        <div className="w-full overflow-x-auto rounded-md bg-light-surface-container-lowest/75 backdrop-blur-xl border border-light-surface-bright shadow-sm">
          <table className="w-full text-left border-collapse">
            <thead className="bg-light-surface-container-low/60 border-b border-light-outline-variant/40">
              <tr>
                {isAdmin ? (
                  <th scope="col" className="w-10 px-4 py-3 text-center">
                    <input
                      type="checkbox"
                      checked={allSelected}
                      disabled={history.items.length === 0 || actionLoading}
                      onChange={toggleSelectAll}
                      aria-label="Selecionar todos os relatórios"
                      className="w-4 h-4 rounded border-light-outline-variant text-light-primary focus:ring-light-primary cursor-pointer"
                    />
                  </th>
                ) : null}
                <th scope="col" className="px-4 py-3 text-light-on-surface-variant font-label text-label-md">Gerado em</th>
                <th scope="col" className="px-4 py-3 text-light-on-surface-variant font-label text-label-md">Relatório</th>
                <th scope="col" className="px-4 py-3 text-light-on-surface-variant font-label text-label-md">Competência</th>
                <th scope="col" className="px-4 py-3 text-light-on-surface-variant font-label text-label-md">Responsável</th>
                <th scope="col" className="px-4 py-3 text-light-on-surface-variant font-label text-label-md">Formato</th>
                <th scope="col" className="px-4 py-3 text-light-on-surface-variant font-label text-label-md text-center">Ações</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-light-outline-variant/30">
              {history.items.length === 0 ? (
                <tr>
                  <td colSpan={isAdmin ? 7 : 6} className="px-4 py-8 text-center font-body text-body-md text-light-on-surface-variant">
                    Nenhum relatório exportado ainda.
                  </td>
                </tr>
              ) : (
                history.items.map((rep) => {
                  const isSelected = selectedIds.includes(rep.id);
                  return (
                    <tr
                      key={rep.id}
                      className={`hover:bg-light-surface-container-low/50 transition-colors ${
                        isSelected ? "bg-light-primary-container/10" : ""
                      }`}
                    >
                      {isAdmin ? (
                        <td className="px-4 py-3 text-center">
                          <input
                            type="checkbox"
                            checked={isSelected}
                            disabled={actionLoading}
                            onChange={() => toggleSelectOne(rep.id)}
                            aria-label={`Selecionar relatório ${rep.title}`}
                            className="w-4 h-4 rounded border-light-outline-variant text-light-primary focus:ring-light-primary cursor-pointer"
                          />
                        </td>
                      ) : null}
                      <td className="px-4 py-3 font-body text-body-md tabular-nums whitespace-nowrap">
                        {formatDateTimeBR(rep.created_at)}
                      </td>
                      <td className="px-4 py-3 font-body text-body-md font-medium">{rep.title}</td>
                      <td className="px-4 py-3 font-body text-body-md whitespace-nowrap">
                        {formatCompetenceLabel(rep.competence_month)}
                      </td>
                      <td className="px-4 py-3 font-body text-body-md">{rep.generated_by_name}</td>
                      <td className="px-4 py-3 font-mono text-mono-sm">{rep.export_format}</td>
                      <td className="px-4 py-3 text-center whitespace-nowrap">
                        <div className="inline-flex items-center justify-center gap-1.5">
                          <button
                            type="button"
                            disabled={actionLoading}
                            onClick={() => handleDownloadReport(rep)}
                            className="inline-flex items-center gap-1 px-3 py-1.5 rounded bg-light-surface-container-lowest border border-light-outline-variant/60 text-light-on-surface hover:bg-light-surface-container-low hover:border-light-primary/40 hover:text-light-primary transition-colors font-label text-label-md focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-light-primary disabled:opacity-50"
                          >
                            <span className="material-symbols-outlined text-[16px]" aria-hidden="true">
                              download
                            </span>
                            Baixar
                          </button>
                          {isAdmin ? (
                            <button
                              type="button"
                              disabled={actionLoading}
                              onClick={() => setConfirmDelete({ mode: "single", report: rep })}
                              title={`Excluir relatório ${rep.title}`}
                              aria-label={`Excluir relatório ${rep.title}`}
                              className="inline-flex items-center justify-center w-8 h-8 rounded bg-light-surface-container-lowest border border-light-outline-variant/60 text-light-on-surface-variant hover:bg-light-error-container hover:border-light-error/40 hover:text-light-on-error-container transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-light-primary disabled:opacity-50"
                            >
                              <span className="material-symbols-outlined text-[18px]" aria-hidden="true">
                                delete
                              </span>
                            </button>
                          ) : null}
                        </div>
                      </td>
                    </tr>
                  );
                })
              )}
            </tbody>
          </table>
        </div>
      </section>

      <Modal
        open={Boolean(confirmDelete)}
        onClose={() => {
          if (!actionLoading) setConfirmDelete(null);
        }}
        title={
          confirmDelete?.mode === "all"
            ? "Limpar histórico de relatórios"
            : confirmDelete?.mode === "selected"
              ? `Excluir ${confirmDelete.ids.length} relatórios selecionados`
              : "Excluir relatório do histórico"
        }
        subtitle="Ação irreversível restrita ao administrador do sistema."
      >
        <div className="px-6 py-5 flex flex-col gap-gutter-md">
          <div
            role="alert"
            className="rounded bg-light-error-container/85 text-light-on-error-container px-4 py-3 font-body text-body-sm"
          >
            {confirmDelete?.mode === "all"
              ? "Todos os relatórios gerados no histórico desta unidade serão excluídos permanentemente, incluindo os arquivos exportados armazenados."
              : confirmDelete?.mode === "selected"
                ? `Os ${confirmDelete.ids.length} relatórios selecionados serão excluídos permanentemente do histórico e do armazenamento.`
                : `O relatório "${confirmDelete?.report?.title}" (${confirmDelete?.report?.export_format}) será excluído permanentemente do histórico e do armazenamento.`}
          </div>
          <footer className="flex items-center justify-end gap-gutter-sm pt-2 border-t border-light-outline-variant/40">
            <Button
              variant="secondary"
              disabled={actionLoading}
              onClick={() => setConfirmDelete(null)}
            >
              Cancelar
            </Button>
            <Button
              variant="danger"
              icon="delete"
              disabled={actionLoading}
              onClick={handleConfirmDelete}
            >
              {actionLoading ? "Excluindo..." : "Confirmar exclusão"}
            </Button>
          </footer>
        </div>
      </Modal>

      <ExportReportModal
        open={exportOpen}
        defaultCompetence={competence}
        onClose={() => setExportOpen(false)}
        onGenerated={loadData}
      />
    </AppShell>
  );
}
