import { useCallback, useEffect, useMemo, useState } from "react";
import { AppShell } from "../../../components/layout/AppShell";
import { Button } from "../../../components/ui/Button";
import { GlassCard } from "../../../components/ui/GlassCard";
import { extractErrorMessage } from "../../../services/apiClient";
import { reportsService } from "../../../services/reportsService";
import { useAuth } from "../../../store/AuthContext";
import {
  PERIOD_PRESET_OPTIONS,
  buildCompetenceOptions,
  buildPeriodQueryParams,
  formatCurrencyBRL,
  formatPeriodLabel,
} from "../../../utils/formatters";
import { ExportReportModal } from "../components/ExportReportModal";

export function ReportsPage() {
  const { hasPermission } = useAuth();
  const competenceOptions = useMemo(() => buildCompetenceOptions(12), []);

  const [period, setPeriod] = useState(competenceOptions[0]?.value || "2026-12-01");
  const [docFilter, setDocFilter] = useState("ALL");
  const [statusFilter, setStatusFilter] = useState("ALL");
  const [summary, setSummary] = useState(null);
  const [loadError, setLoadError] = useState("");
  const [feedbackMessage, setFeedbackMessage] = useState("");
  const [exportOpen, setExportOpen] = useState(false);

  const loadData = useCallback(async () => {
    setLoadError("");
    try {
      const sumRes = await reportsService.getSummary({
        ...buildPeriodQueryParams(period, { includeAllPeriodsFlag: true }),
        document_filter: docFilter,
        status: statusFilter,
      });
      setSummary(sumRes);
    } catch (err) {
      setLoadError(extractErrorMessage(err));
    }
  }, [period, docFilter, statusFilter]);

  useEffect(() => {
    loadData();
  }, [loadData]);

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

      <GlassCard className="p-gutter-md border-t-2 border-t-[#98B9E8] dark:border-t-[#E05252] bg-[#DCE4F0]/90 dark:bg-[#0E223E]/90">
        <div className="mx-auto max-w-4xl grid grid-cols-1 sm:grid-cols-3 gap-gutter-md">
          <label className="flex flex-col gap-gutter-xs">
            <span className="font-label text-label-md text-light-primary">
              Período
            </span>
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
            <span className="font-label text-label-md text-light-primary">
              Tipo de documento
            </span>
            <select
              value={docFilter}
              onChange={(e) => setDocFilter(e.target.value)}
              className="w-full h-[42px] rounded bg-[#EDF2F8]/95 dark:bg-[#132B4D] border border-[#AEBED4] dark:border-[#2C4B78] px-3 py-2 text-body-md text-light-on-surface hover:border-[#98B9E8] focus:border-light-primary focus:ring-2 focus:ring-[#98B9E8]/40 focus:outline-none"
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
              className="w-full h-[42px] rounded bg-[#EDF2F8]/95 dark:bg-[#132B4D] border border-[#AEBED4] dark:border-[#2C4B78] px-3 py-2 text-body-md text-light-on-surface hover:border-[#98B9E8] focus:border-light-primary focus:ring-2 focus:ring-[#98B9E8]/40 focus:outline-none"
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
        <GlassCard className="h-full min-w-0 p-gutter-lg flex flex-col justify-between gap-gutter-sm">
          <header className="flex items-center justify-between gap-gutter-sm">
            <span className="font-title text-title-md text-light-on-surface-variant">
              Total em Notas
            </span>
            <span className="inline-flex items-center justify-center w-9 h-9 rounded bg-light-primary-container/10 text-light-primary shrink-0">
              <span className="material-symbols-outlined text-[20px]" aria-hidden="true">
                summarize
              </span>
            </span>
          </header>
          <div className="flex-1 flex flex-col items-center justify-center text-center gap-gutter-xs min-w-0 py-1">
            <p className="w-full font-mono text-[clamp(1.125rem,2vw,2.125rem)] leading-tight font-bold tracking-tight text-light-on-surface tabular-nums break-words">
              {formatCurrencyBRL(summary?.total_amount)}
            </p>
            <p className="font-body text-body-sm text-light-on-surface-variant tabular-nums">
              {summary?.total_count || 0} documentos no período
            </p>
          </div>
        </GlassCard>

        <GlassCard className="h-full min-w-0 p-gutter-lg flex flex-col justify-between gap-gutter-sm">
          <header className="flex items-center justify-between gap-gutter-sm">
            <span className="font-title text-title-md text-light-on-surface-variant">
              Notas de Entrada
            </span>
            <span className="inline-flex items-center justify-center w-9 h-9 rounded bg-success-container text-on-success-container shrink-0">
              <span className="material-symbols-outlined text-[20px]" aria-hidden="true">
                arrow_downward
              </span>
            </span>
          </header>
          <div className="flex-1 flex flex-col items-center justify-center text-center gap-gutter-xs min-w-0 py-1">
            <p className="w-full font-mono text-[clamp(1.125rem,2vw,2.125rem)] leading-tight font-bold tracking-tight text-light-on-surface tabular-nums break-words">
              {formatCurrencyBRL(summary?.inbound_amount)}
            </p>
            <p className="font-body text-body-sm text-light-on-surface-variant tabular-nums">
              {summary?.inbound_count || 0} notas de compras e serviços
            </p>
          </div>
        </GlassCard>

        <GlassCard className="h-full min-w-0 p-gutter-lg flex flex-col justify-between gap-gutter-sm">
          <header className="flex items-center justify-between gap-gutter-sm">
            <span className="font-title text-title-md text-light-on-surface-variant">
              Notas de Saída
            </span>
            <span className="inline-flex items-center justify-center w-9 h-9 rounded bg-light-secondary-container text-light-on-secondary-container shrink-0">
              <span className="material-symbols-outlined text-[20px]" aria-hidden="true">
                arrow_upward
              </span>
            </span>
          </header>
          <div className="flex-1 flex flex-col items-center justify-center text-center gap-gutter-xs min-w-0 py-1">
            <p className="w-full font-mono text-[clamp(1.125rem,2vw,2.125rem)] leading-tight font-bold tracking-tight text-light-on-surface tabular-nums break-words">
              {formatCurrencyBRL(summary?.outbound_amount)}
            </p>
            <p className="font-body text-body-sm text-light-on-surface-variant tabular-nums">
              {summary?.outbound_count || 0} notas de fretamento e transporte
            </p>
          </div>
        </GlassCard>
      </section>

      <section>
        <GlassCard className="p-gutter-lg flex flex-col gap-gutter-md">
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
              {summary?.period_label || formatPeriodLabel(period)}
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
      </section>

      <ExportReportModal
        open={exportOpen}
        defaultPeriod={period}
        onClose={() => setExportOpen(false)}
        onGenerated={(report) => {
          setFeedbackMessage(
            `Relatório "${report?.title || "Pacote contábil"}" enviado para processamento em segundo plano. Você pode continuar navegando normalmente.`
          );
        }}
      />
    </AppShell>
  );
}
