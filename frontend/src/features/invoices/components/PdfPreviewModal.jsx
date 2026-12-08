import { useEffect, useState } from "react";
import { Button } from "../../../components/ui/Button";
import { Modal } from "../../../components/ui/Modal";
import { extractErrorMessage } from "../../../services/apiClient";
import { invoicesService } from "../../../services/invoicesService";

async function extractBlobErrorMessage(err) {
  const blob = err?.response?.data;
  if (blob instanceof Blob) {
    try {
      const text = await blob.text();
      const parsed = JSON.parse(text);
      if (parsed?.error?.message) return parsed.error.message;
    } catch {
      // Fallback para extractErrorMessage padrão
    }
  }
  return extractErrorMessage(err);
}

export function PdfPreviewModal({ invoice, onClose }) {
  const [pdfUrl, setPdfUrl] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    if (!invoice?.id) {
      setPdfUrl("");
      setError("");
      setLoading(false);
      return undefined;
    }

    let active = true;
    let objectUrl = "";

    const loadPdf = async () => {
      setLoading(true);
      setError("");
      setPdfUrl("");
      try {
        const res = await invoicesService.viewPdf(invoice.id);
        if (!active) return;
        const blob = new Blob([res.data], { type: "application/pdf" });
        objectUrl = URL.createObjectURL(blob);
        setPdfUrl(objectUrl);
      } catch (err) {
        if (!active) return;
        const msg = await extractBlobErrorMessage(err);
        setError(msg);
      } finally {
        if (active) setLoading(false);
      }
    };

    loadPdf();

    return () => {
      active = false;
      if (objectUrl) {
        URL.revokeObjectURL(objectUrl);
      }
    };
  }, [invoice?.id]);

  const modelLabel = invoice?.fiscal_model === "NFSE" ? "NFS-e" : "NF-e";
  const title = invoice
    ? `Visualizar PDF — ${modelLabel} ${invoice.invoice_number}`
    : "Visualizar PDF";
  const partyName =
    invoice?.operation_type === "INBOUND"
      ? invoice?.issuer?.legal_name
      : invoice?.recipient?.legal_name || invoice?.issuer?.legal_name;

  return (
    <Modal
      open={Boolean(invoice)}
      onClose={onClose}
      maxWidth="max-w-5xl"
      title={title}
      subtitle={partyName || "Documento auxiliar da nota fiscal (PDF)"}
    >
      <div className="flex flex-col">
        <div className="bg-light-surface-container-low/60">
          {loading ? (
            <div className="h-[72vh] flex flex-col items-center justify-center gap-3 text-light-on-surface-variant p-6">
              <span
                className="material-symbols-outlined text-[32px] text-light-primary animate-pulse"
                aria-hidden="true"
              >
                picture_as_pdf
              </span>
              <p className="font-body text-body-md">Carregando arquivo PDF...</p>
            </div>
          ) : error ? (
            <div className="h-[40vh] flex flex-col items-center justify-center gap-3 p-6 text-center">
              <span
                className="material-symbols-outlined text-[36px] text-light-error"
                aria-hidden="true"
              >
                error_outline
              </span>
              <p className="font-body text-body-md text-light-on-error-container max-w-md">
                {error}
              </p>
            </div>
          ) : pdfUrl ? (
            <iframe
              src={pdfUrl}
              title={title}
              className="w-full h-[74vh] border-0 bg-white"
            />
          ) : null}
        </div>

        <footer className="flex flex-wrap items-center justify-between gap-gutter-sm px-6 py-4 bg-light-surface-container-low/50 border-t border-light-outline-variant/40">
          <Button variant="secondary" onClick={onClose}>
            Fechar
          </Button>
          {pdfUrl ? (
            <Button
              variant="primary"
              icon="open_in_new"
              onClick={() => window.open(pdfUrl, "_blank", "noopener,noreferrer")}
            >
              Abrir em nova aba
            </Button>
          ) : null}
        </footer>
      </div>
    </Modal>
  );
}
