import { useEffect, useRef, useState } from "react";
import { InvoiceStatusBadge } from "../../../components/ui/Badge";
import { Button } from "../../../components/ui/Button";
import { Modal } from "../../../components/ui/Modal";
import { useAsyncAction } from "../../../hooks/useAsyncAction";
import { invoicesService } from "../../../services/invoicesService";
import { useAuth } from "../../../store/AuthContext";
import {
  formatAccessKey,
  formatCurrencyBRL,
  formatDateTimeBR,
  formatDocument,
  triggerBlobDownload,
} from "../../../utils/formatters";

export function InvoiceDetailModal({ invoiceId, onClose, onUpdated }) {
  const { hasPermission } = useAuth();
  const { loading, error, setError, run } = useAsyncAction();
  const [invoice, setInvoice] = useState(null);
  const [copied, setCopied] = useState(false);
  const [cancelMode, setCancelMode] = useState(false);
  const [cancelReason, setCancelReason] = useState("");
  const attachInputRef = useRef(null);

  const fetchDetail = async () => {
    if (!invoiceId) return;
    await run(async () => {
      const data = await invoicesService.getInvoiceDetail(invoiceId);
      setInvoice(data);
    });
  };

  useEffect(() => {
    setInvoice(null);
    setCancelMode(false);
    setCancelReason("");
    setError("");
    if (invoiceId) {
      fetchDetail();
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [invoiceId]);

  const handleCopyKey = async () => {
    if (!invoice?.access_key) return;
    await navigator.clipboard.writeText(invoice.access_key);
    setCopied(true);
    setTimeout(() => setCopied(false), 1800);
  };

  const handleTransition = async (nextStatus, reason = null) => {
    await run(async () => {
      const updated = await invoicesService.updateStatus(invoice.id, {
        status: nextStatus,
        reason,
      });
      setInvoice(updated);
      setCancelMode(false);
      setCancelReason("");
      onUpdated?.();
    });
  };

  const handleDownload = async (fileType) => {
    await run(async () => {
      const res = await invoicesService.downloadFile(invoice.id, fileType);
      const ext = fileType.toLowerCase();
      triggerBlobDownload(res.data, `${invoice.fiscal_model}_${invoice.invoice_number}.${ext}`);
    });
  };

  const handleAttachFile = async (file) => {
    if (!file) return;
    await run(async () => {
      const updated = await invoicesService.attachFile(invoice.id, file);
      setInvoice(updated);
      onUpdated?.();
    });
  };

  const hasXml = invoice?.files?.some((f) => f.file_type === "XML");
  const hasPdf = invoice?.files?.some((f) => f.file_type === "PDF");

  return (
    <Modal
      open={Boolean(invoiceId)}
      onClose={onClose}
      maxWidth="max-w-2xl"
      title={
        invoice
          ? `${invoice.fiscal_model === "NFE" ? "NF-e" : "NFS-e"} ${invoice.invoice_number} — Série ${invoice.series}`
          : "Carregando nota fiscal..."
      }
      subtitle={invoice ? `Emitida em ${formatDateTimeBR(invoice.issue_date)}` : ""}
    >
      {invoice ? (
        <div className="flex flex-col">
          <div className="px-6 py-5 flex flex-col gap-gutter-md">
            <div className="flex flex-wrap items-center justify-between gap-gutter-sm">
              <InvoiceStatusBadge status={invoice.status} />
              <span className="font-body text-body-sm text-light-on-surface-variant">
                Registrada por <strong>{invoice.uploaded_by_name}</strong>
              </span>
            </div>

            {error ? (
              <div className="rounded bg-light-error-container text-light-on-error-container px-4 py-3 font-body text-body-sm">
                {error}
              </div>
            ) : null}

            <div className="rounded bg-light-surface-container-low/70 border border-light-outline-variant/40 p-3.5 flex flex-col gap-gutter-xs">
              <span className="font-label text-label-md text-light-on-surface-variant">
                Chave de Acesso
              </span>
              <div className="flex items-center justify-between gap-gutter-sm">
                <span className="font-mono text-mono-sm text-light-on-surface tabular-nums break-all">
                  {formatAccessKey(invoice.access_key)}
                </span>
                {invoice.access_key ? (
                  <button
                    type="button"
                    onClick={handleCopyKey}
                    className="inline-flex items-center gap-1 px-2.5 py-1 rounded bg-light-surface-container-lowest border border-light-outline-variant/60 font-label text-label-md text-light-primary hover:bg-light-surface-container-low shrink-0"
                  >
                    <span className="material-symbols-outlined text-[16px]" aria-hidden="true">
                      content_copy
                    </span>
                    {copied ? "Copiada" : "Copiar"}
                  </button>
                ) : null}
              </div>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-gutter-md">
              <div className="flex flex-col gap-0.5">
                <span className="font-label text-label-md text-light-on-surface-variant">
                  Emitente
                </span>
                <span className="font-body text-body-md font-medium text-light-on-surface">
                  {invoice.issuer.legal_name}
                </span>
                <span className="font-mono text-mono-sm text-light-on-surface-variant tabular-nums">
                  {invoice.issuer.document_type} {formatDocument(invoice.issuer.document_number)}
                </span>
              </div>
              <div className="flex flex-col gap-0.5">
                <span className="font-label text-label-md text-light-on-surface-variant">
                  Destinatário
                </span>
                <span className="font-body text-body-md font-medium text-light-on-surface">
                  {invoice.recipient?.legal_name || "Não informado"}
                </span>
                {invoice.recipient ? (
                  <span className="font-mono text-mono-sm text-light-on-surface-variant tabular-nums">
                    {invoice.recipient.document_type}{" "}
                    {formatDocument(invoice.recipient.document_number)}
                  </span>
                ) : null}
              </div>
              <div className="flex flex-col gap-0.5">
                <span className="font-label text-label-md text-light-on-surface-variant">
                  Natureza da Operação
                </span>
                <span className="font-body text-body-md text-light-on-surface">
                  {invoice.operation_nature || "—"}
                </span>
              </div>
              <div className="flex flex-col gap-0.5">
                <span className="font-label text-label-md text-light-on-surface-variant">
                  Valor Total da Nota
                </span>
                <span className="font-mono text-headline-md text-light-primary tabular-nums">
                  {formatCurrencyBRL(invoice.total_amount)}
                </span>
              </div>
            </div>

            {invoice.status !== "CANCELLED" &&
            (hasPermission("invoices:update_status") || hasPermission("invoices:cancel")) ? (
              <div className="rounded bg-light-surface-container-low/50 border border-light-outline-variant/40 p-4 flex flex-col gap-3">
                <span className="font-label text-label-md text-light-on-surface">
                  Ações de ciclo de status
                </span>
                <div className="flex flex-wrap items-center gap-2">
                  {hasPermission("invoices:update_status") && invoice.status !== "PAID" ? (
                    <Button
                      variant="primary"
                      icon="check_circle"
                      disabled={loading}
                      onClick={() => handleTransition("PAID", "Baixa confirmada no portal")}
                    >
                      Marcar como Pago
                    </Button>
                  ) : null}
                  {hasPermission("invoices:update_status") && invoice.status === "PAID" ? (
                    <Button
                      variant="secondary"
                      icon="schedule"
                      disabled={loading}
                      onClick={() => handleTransition("PENDING", "Reaberta para Pendente")}
                    >
                      Voltar para Pendente
                    </Button>
                  ) : null}
                  {hasPermission("invoices:cancel") ? (
                    <Button
                      variant="danger"
                      icon="cancel"
                      disabled={loading}
                      onClick={() => setCancelMode((prev) => !prev)}
                    >
                      Cancelar nota
                    </Button>
                  ) : null}
                </div>

                {cancelMode ? (
                  <div className="flex flex-col gap-2.5 pt-2 border-t border-light-outline-variant/30">
                    <div
                      role="alert"
                      className="rounded bg-light-error-container/80 text-light-on-error-container px-3 py-2 font-body text-body-sm"
                    >
                      Atenção: o cancelamento é irreversível e preserva o registro na trilha de auditoria fiscal.
                    </div>
                    <label className="flex flex-col gap-1">
                      <span className="font-label text-label-md text-light-on-surface">
                        Motivo do cancelamento
                      </span>
                      <input
                        type="text"
                        value={cancelReason}
                        onChange={(e) => setCancelReason(e.target.value)}
                        placeholder="Informe o motivo obrigatório do cancelamento..."
                        className="rounded bg-light-surface-container-lowest border border-light-outline-variant/70 px-3 py-2 text-body-md focus:border-light-primary focus:ring-2 focus:ring-light-primary/20 focus:outline-none"
                      />
                    </label>
                    <div className="flex justify-end gap-2">
                      <Button variant="secondary" onClick={() => setCancelMode(false)}>
                        Manter nota
                      </Button>
                      <Button
                        variant="danger"
                        disabled={loading || !cancelReason.trim()}
                        onClick={() => handleTransition("CANCELLED", cancelReason)}
                      >
                        Confirmar cancelamento
                      </Button>
                    </div>
                  </div>
                ) : null}
              </div>
            ) : null}

            {(!hasXml || !hasPdf) && hasPermission("invoices:upload") ? (
              <div className="flex items-center justify-between gap-2 rounded border border-dashed border-light-outline-variant/70 px-4 py-3">
                <span className="font-body text-body-sm text-light-on-surface-variant">
                  Anexar arquivo complementar ({!hasPdf ? "PDF DANFE" : "XML"}):
                </span>
                <input
                  ref={attachInputRef}
                  type="file"
                  accept={!hasPdf && !hasXml ? ".pdf,.xml" : !hasPdf ? ".pdf" : ".xml"}
                  className="hidden"
                  onChange={(e) => handleAttachFile(e.target.files?.[0])}
                />
                <Button
                  variant="secondary"
                  icon="attach_file"
                  disabled={loading}
                  onClick={() => attachInputRef.current?.click()}
                >
                  Anexar {!hasPdf ? "PDF" : "XML"}
                </Button>
              </div>
            ) : null}

            {invoice.status_history?.length > 0 ? (
              <div className="flex flex-col gap-2">
                <span className="font-label text-label-md text-light-on-surface-variant">
                  Histórico de auditoria
                </span>
                <ul className="flex flex-col gap-1.5 text-body-sm">
                  {invoice.status_history.map((entry) => (
                    <li
                      key={entry.id}
                      className="flex items-center justify-between gap-2 rounded bg-light-surface-container-low/40 px-3 py-2"
                    >
                      <span>
                        <strong>{entry.new_status === "PAID" ? "Pago" : entry.new_status === "PENDING" ? "Pendente" : "Cancelada"}</strong>{" "}
                        por {entry.changed_by_name}
                        {entry.reason ? ` — ${entry.reason}` : ""}
                      </span>
                      <span className="font-mono text-mono-sm text-light-on-surface-variant tabular-nums shrink-0">
                        {formatDateTimeBR(entry.created_at)}
                      </span>
                    </li>
                  ))}
                </ul>
              </div>
            ) : null}
          </div>

          <footer className="flex flex-wrap items-center justify-between gap-gutter-sm px-6 py-4 bg-light-surface-container-low/50 border-t border-light-outline-variant/40">
            <Button variant="secondary" onClick={onClose}>
              Fechar
            </Button>
            <div className="flex items-center gap-gutter-sm">
              {hasXml && hasPermission("invoices:export") ? (
                <Button
                  variant="secondary"
                  icon="code"
                  onClick={() => handleDownload("XML")}
                >
                  Baixar XML
                </Button>
              ) : null}
              {hasPdf && hasPermission("invoices:export") ? (
                <Button
                  variant="primary"
                  icon="picture_as_pdf"
                  onClick={() => handleDownload("PDF")}
                >
                  Baixar DANFE
                </Button>
              ) : null}
            </div>
          </footer>
        </div>
      ) : (
        <div className="p-8 text-center font-body text-body-md text-light-on-surface-variant">
          {error || "Carregando detalhes da nota fiscal..."}
        </div>
      )}
    </Modal>
  );
}
