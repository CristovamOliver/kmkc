import { useEffect, useMemo, useState } from "react";
import { Button } from "../../../components/ui/Button";
import { Modal } from "../../../components/ui/Modal";
import { useAsyncAction } from "../../../hooks/useAsyncAction";
import { useReportJobs } from "../../../store/ReportJobsContext";
import {
  PERIOD_PRESET_OPTIONS,
  buildCompetenceOptions,
  formatPeriodLabel,
  isPeriodPreset,
  stripAccents,
} from "../../../utils/formatters";

function buildDefaultReportTitle(periodValue) {
  const label = stripAccents(formatPeriodLabel(periodValue));
  return `Fechamento_${label.replace(/\s+/g, "_")}`;
}

export function ExportReportModal({
  open,
  defaultPeriod,
  defaultStatus = "ALL",
  onClose,
  onGenerated,
}) {
  const { loading, error, run } = useAsyncAction();
  const { enqueueReportJob } = useReportJobs();
  const competenceOptions = useMemo(() => buildCompetenceOptions(12), []);

  const initialPeriod =
    defaultPeriod !== undefined ? defaultPeriod : competenceOptions[0]?.value || "2026-12-01";

  const [period, setPeriod] = useState(initialPeriod);
  const [statusFilter, setStatusFilter] = useState(defaultStatus || "ALL");
  const [title, setTitle] = useState(() => buildDefaultReportTitle(initialPeriod));
  const [titleTouched, setTitleTouched] = useState(false);
  const [includeXml, setIncludeXml] = useState(true);
  const [includePdf, setIncludePdf] = useState(true);
  const [includeXlsx, setIncludeXlsx] = useState(true);
  const [includeSummaryPdf, setIncludeSummaryPdf] = useState(true);

  useEffect(() => {
    if (open) {
      const nextPeriod =
        defaultPeriod !== undefined ? defaultPeriod : competenceOptions[0]?.value || "2026-12-01";
      setPeriod(nextPeriod);
      setStatusFilter(defaultStatus || "ALL");
      setTitle(buildDefaultReportTitle(nextPeriod));
      setTitleTouched(false);
      setIncludeXml(true);
      setIncludePdf(true);
      setIncludeXlsx(true);
      setIncludeSummaryPdf(true);
    }
  }, [open, defaultPeriod, defaultStatus, competenceOptions]);

  const handlePeriodChange = (nextPeriod) => {
    setPeriod(nextPeriod);
    if (!titleTouched) {
      setTitle(buildDefaultReportTitle(nextPeriod));
    }
  };

  const hasContentSelected = includeXml || includePdf || includeXlsx || includeSummaryPdf;

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (!hasContentSelected) return;
    await run(async () => {
      const queuedReport = await enqueueReportJob({
        title,
        template_type: "CUSTOM_EXPORT",
        competence_month: isPeriodPreset(period) ? null : period || null,
        period_preset: isPeriodPreset(period) ? period : null,
        status_filter: statusFilter || "ALL",
        document_filter: "ALL",
        include_xml: includeXml,
        include_pdf: includePdf,
        include_csv: false,
        include_xlsx: includeXlsx,
        include_summary_pdf: includeSummaryPdf,
      });
      onGenerated?.(queuedReport);
      onClose();
    });
  };

  return (
    <Modal
      open={open}
      onClose={onClose}
      maxWidth="max-w-2xl"
      title="Exportar Relatório"
      subtitle="O arquivo será gerado em segundo plano para você continuar usando o portal normalmente."
    >
      <form onSubmit={handleSubmit} className="px-6 py-5 flex flex-col gap-gutter-md">
        {error ? (
          <div className="rounded bg-light-error-container text-light-on-error-container px-4 py-3 font-body text-body-sm">
            {error}
          </div>
        ) : null}

        <div className="grid grid-cols-1 sm:grid-cols-2 gap-gutter-md">
          <label className="flex flex-col gap-gutter-xs sm:col-span-2">
            <span className="font-label text-label-md text-light-on-surface">Nome do relatório</span>
            <input
              type="text"
              required
              value={title}
              onChange={(e) => {
                setTitle(e.target.value);
                setTitleTouched(true);
              }}
              className="w-full h-[42px] rounded bg-light-surface-container-lowest border border-light-outline-variant/70 px-3 py-2 text-body-md"
            />
          </label>

          <label className="flex flex-col gap-gutter-xs">
            <span className="font-label text-label-md text-light-on-surface">Período</span>
            <select
              value={period}
              onChange={(e) => handlePeriodChange(e.target.value)}
              className="w-full h-[42px] rounded bg-light-surface-container-lowest border border-light-outline-variant/70 px-3 py-2 text-body-md"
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
            <span className="font-label text-label-md text-light-on-surface">Status</span>
            <select
              value={statusFilter}
              onChange={(e) => setStatusFilter(e.target.value)}
              className="w-full h-[42px] rounded bg-light-surface-container-lowest border border-light-outline-variant/70 px-3 py-2 text-body-md"
            >
              <option value="ALL">Todos os status</option>
              <option value="PAID">Pagas</option>
              <option value="PENDING">Pendentes</option>
            </select>
          </label>
        </div>

        <fieldset className="rounded bg-light-surface-container-low/50 border border-light-outline-variant/40 p-4 flex flex-col gap-gutter-sm">
          <legend className="font-label text-label-md text-light-on-surface px-1">
            Conteúdo do pacote
          </legend>
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-gutter-sm pt-1">
            <label className="inline-flex items-center gap-gutter-sm cursor-pointer">
              <input
                type="checkbox"
                checked={includeXml}
                onChange={(e) => setIncludeXml(e.target.checked)}
                className="rounded-sm border-light-outline-variant text-light-primary focus:ring-light-primary"
              />
              <span className="font-body text-body-md text-light-on-surface">
                Arquivos XML originais (NF-e)
              </span>
            </label>
            <label className="inline-flex items-center gap-gutter-sm cursor-pointer">
              <input
                type="checkbox"
                checked={includePdf}
                onChange={(e) => setIncludePdf(e.target.checked)}
                className="rounded-sm border-light-outline-variant text-light-primary focus:ring-light-primary"
              />
              <span className="font-body text-body-md text-light-on-surface">
                Espelhos DANFE em PDF
              </span>
            </label>
            <label className="inline-flex items-center gap-gutter-sm cursor-pointer">
              <input
                type="checkbox"
                checked={includeXlsx}
                onChange={(e) => setIncludeXlsx(e.target.checked)}
                className="rounded-sm border-light-outline-variant text-light-primary focus:ring-light-primary"
              />
              <span className="font-body text-body-md text-light-on-surface">
                Planilha resumo em Excel (.xlsx)
              </span>
            </label>
            <label className="inline-flex items-center gap-gutter-sm cursor-pointer">
              <input
                type="checkbox"
                checked={includeSummaryPdf}
                onChange={(e) => setIncludeSummaryPdf(e.target.checked)}
                className="rounded-sm border-light-outline-variant text-light-primary focus:ring-light-primary"
              />
              <span className="font-body text-body-md text-light-on-surface">
                Planilha resumo em PDF
              </span>
            </label>
          </div>
          {!hasContentSelected ? (
            <p className="font-body text-body-sm text-light-error">
              Selecione ao menos um tipo de arquivo para exportar.
            </p>
          ) : null}
        </fieldset>

        <footer className="flex items-center justify-end gap-gutter-sm pt-4 border-t border-light-outline-variant/40">
          <Button variant="secondary" onClick={onClose}>
            Cancelar
          </Button>
          <Button variant="primary" type="submit" disabled={loading || !hasContentSelected}>
            {loading ? "Gerando..." : "Gerar Relatório"}
          </Button>
        </footer>
      </form>
    </Modal>
  );
}
