import { useEffect, useState } from "react";
import { Button } from "../../../components/ui/Button";
import { Modal } from "../../../components/ui/Modal";
import { useAsyncAction } from "../../../hooks/useAsyncAction";
import { reportsService } from "../../../services/reportsService";
import { buildCompetenceOptions } from "../../../utils/formatters";

export function ExportReportModal({ open, defaultCompetence, onClose, onGenerated }) {
  const { loading, error, run } = useAsyncAction();
  const competenceOptions = buildCompetenceOptions(12);

  const [competence, setCompetence] = useState(
    defaultCompetence || competenceOptions[0]?.value || "2026-12-01"
  );
  const [title, setTitle] = useState("Fechamento Fiscal — Matriz");
  const [includeXml, setIncludeXml] = useState(true);
  const [includePdf, setIncludePdf] = useState(true);
  const [includeCsv, setIncludeCsv] = useState(true);

  useEffect(() => {
    if (open) {
      setCompetence(defaultCompetence || competenceOptions[0]?.value || "2026-12-01");
      setTitle("Fechamento Fiscal — Matriz");
      setIncludeXml(true);
      setIncludePdf(true);
      setIncludeCsv(true);
    }
  }, [open, defaultCompetence]);

  const handleSubmit = async (e) => {
    e.preventDefault();
    await run(async () => {
      await reportsService.generateExport({
        title,
        template_type: "CUSTOM_EXPORT",
        competence_month: competence,
        status_filter: "ALL",
        document_filter: "ALL",
        include_xml: includeXml,
        include_pdf: includePdf,
        include_csv: includeCsv,
      });
      onGenerated?.();
      onClose();
    });
  };

  return (
    <Modal
      open={open}
      onClose={onClose}
      maxWidth="max-w-lg"
      title="Exportar Pacote Contábil"
      subtitle="Selecione os arquivos e o período desejado para exportação."
    >
      <form onSubmit={handleSubmit} className="px-6 py-5 flex flex-col gap-gutter-md">
        {error ? (
          <div className="rounded bg-light-error-container text-light-on-error-container px-4 py-3 font-body text-body-sm">
            {error}
          </div>
        ) : null}

        <label className="flex flex-col gap-gutter-xs">
          <span className="font-label text-label-md text-light-on-surface">Nome do relatório</span>
          <input
            type="text"
            required
            value={title}
            onChange={(e) => setTitle(e.target.value)}
            className="rounded bg-light-surface-container-lowest border border-light-outline-variant/70 px-3 py-2 text-body-md"
          />
        </label>

        <label className="flex flex-col gap-gutter-xs">
          <span className="font-label text-label-md text-light-on-surface">Competência</span>
          <select
            value={competence}
            onChange={(e) => setCompetence(e.target.value)}
            className="rounded bg-light-surface-container-lowest border border-light-outline-variant/70 px-3 py-2 text-body-md"
          >
            {competenceOptions.map((opt) => (
              <option key={opt.value} value={opt.value}>
                {opt.label}
              </option>
            ))}
          </select>
        </label>

        <fieldset className="flex flex-col gap-gutter-sm">
          <legend className="font-label text-label-md text-light-on-surface mb-1">
            Conteúdo do pacote
          </legend>
          <label className="inline-flex items-center gap-gutter-sm cursor-pointer">
            <input
              type="checkbox"
              checked={includeXml}
              onChange={(e) => setIncludeXml(e.target.checked)}
              className="rounded-sm border-light-outline-variant text-light-primary focus:ring-light-primary"
            />
            <span className="font-body text-body-md text-light-on-surface">
              Arquivos XML originais (NF-e e NFS-e)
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
              checked={includeCsv}
              onChange={(e) => setIncludeCsv(e.target.checked)}
              className="rounded-sm border-light-outline-variant text-light-primary focus:ring-light-primary"
            />
            <span className="font-body text-body-md text-light-on-surface">
              Planilha resumo em CSV
            </span>
          </label>
        </fieldset>

        <footer className="flex items-center justify-end gap-gutter-sm pt-4 border-t border-light-outline-variant/40">
          <Button variant="secondary" onClick={onClose}>
            Cancelar
          </Button>
          <Button variant="primary" type="submit" disabled={loading}>
            {loading ? "Gerando..." : "Gerar arquivo"}
          </Button>
        </footer>
      </form>
    </Modal>
  );
}
