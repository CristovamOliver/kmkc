import { useEffect, useMemo, useState } from "react";
import { Button } from "../../../components/ui/Button";
import { Modal } from "../../../components/ui/Modal";
import { useAsyncAction } from "../../../hooks/useAsyncAction";
import { extractErrorMessage } from "../../../services/apiClient";
import { clientsService } from "../../../services/clientsService";
import { useReportJobs } from "../../../store/ReportJobsContext";
import {
  PERIOD_PRESET_OPTIONS,
  buildCompetenceOptions,
  isPeriodPreset,
  stripAccents,
} from "../../../utils/formatters";

export function ExportClientReportModal({
  open,
  defaultPartyId = "",
  defaultClientName = "",
  defaultPeriod = "",
  defaultOperationType = "",
  defaultStatus = "ALL",
  onClose,
}) {
  const { loading, error, setError, run } = useAsyncAction();
  const { enqueueReportJob } = useReportJobs();
  const competenceOptions = useMemo(() => buildCompetenceOptions(12), []);

  const [clients, setClients] = useState([]);
  const [loadingClients, setLoadingClients] = useState(false);
  const [clientsError, setClientsError] = useState("");

  const [selectedPartyId, setSelectedPartyId] = useState("");
  const [period, setPeriod] = useState("");
  const [statusFilter, setStatusFilter] = useState("ALL");
  const [includeXlsx, setIncludeXlsx] = useState(true);
  const [includeSummaryPdf, setIncludeSummaryPdf] = useState(true);
  const [includePdf, setIncludePdf] = useState(true);
  const [includeXml, setIncludeXml] = useState(true);

  useEffect(() => {
    if (!open) return undefined;
    let active = true;
    setError("");
    setClientsError("");
    setPeriod(defaultPeriod || "");
    setStatusFilter(defaultStatus || "ALL");
    setIncludeXlsx(true);
    setIncludeSummaryPdf(true);
    setIncludePdf(true);
    setIncludeXml(true);

    const fetchOptions = async () => {
      setLoadingClients(true);
      try {
        const list = await clientsService.listClientOptions();
        if (!active) return;
        setClients(list);
        if (defaultPartyId && list.some((c) => c.party_id === defaultPartyId)) {
          setSelectedPartyId(defaultPartyId);
        } else if (defaultClientName) {
          const target = defaultClientName.trim().toLowerCase();
          const matched = list.find((c) => c.legal_name.trim().toLowerCase() === target);
          setSelectedPartyId(matched ? matched.party_id : list.length === 1 ? list[0].party_id : "");
        } else if (list.length === 1) {
          setSelectedPartyId(list[0].party_id);
        } else {
          setSelectedPartyId("");
        }
      } catch (err) {
        if (!active) return;
        setClientsError(extractErrorMessage(err));
      } finally {
        if (active) setLoadingClients(false);
      }
    };

    fetchOptions();
    return () => {
      active = false;
    };
  }, [open, defaultPartyId, defaultClientName, defaultPeriod, defaultStatus, setError]);

  const selectedClient = useMemo(
    () => clients.find((c) => c.party_id === selectedPartyId) || null,
    [clients, selectedPartyId]
  );

  const hasContentSelected = includeXlsx || includeSummaryPdf || includePdf || includeXml;
  const canSubmit = Boolean(selectedPartyId) && hasContentSelected && !loading && !loadingClients;

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (!selectedPartyId || !hasContentSelected) return;

    const cleanClientName = selectedClient
      ? stripAccents(selectedClient.legal_name)
          .replace(/[^a-zA-Z0-9_-]+/g, "_")
          .replace(/^_+|_+$/g, "")
      : "";
    const rawTitle = cleanClientName
      ? `Relatorio_Cliente_${cleanClientName}`
      : "Relatorio_por_Cliente";

    try {
      await run(async () => {
        await enqueueReportJob({
          title: rawTitle.slice(0, 190),
          template_type: "CUSTOM_EXPORT",
          competence_month: isPeriodPreset(period) ? null : period || null,
          period_preset: isPeriodPreset(period) ? period : null,
          status_filter: statusFilter || "ALL",
          document_filter: "ALL",
          operation_type: defaultOperationType || null,
          party_id: selectedPartyId,
          include_xml: includeXml,
          include_pdf: includePdf,
          include_csv: false,
          include_xlsx: includeXlsx,
          include_summary_pdf: includeSummaryPdf,
        });
        onClose();
      });
    } catch {
      // Erro exibido pelo useAsyncAction
    }
  };

  const displayError = clientsError || error;

  return (
    <Modal
      open={open}
      onClose={onClose}
      maxWidth="max-w-2xl"
      title="Exportar Relatório por Cliente"
      subtitle="Gere planilha Excel, resumo em PDF e as notas fiscais anexadas do cliente selecionado."
    >
      <form onSubmit={handleSubmit} className="px-6 py-5 flex flex-col gap-gutter-md">
        {displayError ? (
          <div className="rounded bg-light-error-container text-light-on-error-container px-4 py-3 font-body text-body-sm">
            {displayError}
          </div>
        ) : null}

        <label className="flex flex-col gap-gutter-xs">
          <span className="font-label text-label-md text-light-on-surface">Cliente</span>
          <select
            required
            disabled={loadingClients || clients.length === 0}
            value={selectedPartyId}
            onChange={(e) => setSelectedPartyId(e.target.value)}
            className="w-full h-[42px] rounded bg-light-surface-container-lowest border border-light-outline-variant/70 px-3 py-2 text-body-md disabled:opacity-60"
          >
            <option value="">
              {loadingClients
                ? "Carregando clientes..."
                : clients.length === 0
                  ? "Nenhum cliente com notas ativas"
                  : "Selecione um cliente"}
            </option>
            {clients.map((c) => {
              const countLabel = `${c.invoice_count} ${c.invoice_count === 1 ? "nota" : "notas"}`;
              return (
                <option key={c.party_id} value={c.party_id}>
                  {c.legal_name} ({countLabel})
                </option>
              );
            })}
          </select>
        </label>

        <div className="grid grid-cols-1 sm:grid-cols-2 gap-gutter-md">
          <label className="flex flex-col gap-gutter-xs">
            <span className="font-label text-label-md text-light-on-surface">Período</span>
            <select
              value={period}
              onChange={(e) => setPeriod(e.target.value)}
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
            Conteúdo do relatório
          </legend>
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-gutter-sm pt-1">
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
            <label className="inline-flex items-center gap-gutter-sm cursor-pointer">
              <input
                type="checkbox"
                checked={includePdf}
                onChange={(e) => setIncludePdf(e.target.checked)}
                className="rounded-sm border-light-outline-variant text-light-primary focus:ring-light-primary"
              />
              <span className="font-body text-body-md text-light-on-surface">
                Notas fiscais em PDF (DANFE)
              </span>
            </label>
            <label className="inline-flex items-center gap-gutter-sm cursor-pointer">
              <input
                type="checkbox"
                checked={includeXml}
                onChange={(e) => setIncludeXml(e.target.checked)}
                className="rounded-sm border-light-outline-variant text-light-primary focus:ring-light-primary"
              />
              <span className="font-body text-body-md text-light-on-surface">
                Arquivos XML das notas fiscais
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
          <Button variant="primary" type="submit" disabled={!canSubmit}>
            {loading ? "Gerando..." : "Gerar Relatório"}
          </Button>
        </footer>
      </form>
    </Modal>
  );
}
