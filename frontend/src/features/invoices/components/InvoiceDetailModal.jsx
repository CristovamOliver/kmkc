import { useEffect, useRef, useState } from "react";
import { InvoiceStatusBadge, OperationTypeBadge } from "../../../components/ui/Badge";
import { Button } from "../../../components/ui/Button";
import { Modal } from "../../../components/ui/Modal";
import { useAsyncAction } from "../../../hooks/useAsyncAction";
import { invoicesService } from "../../../services/invoicesService";
import { useAuth } from "../../../store/AuthContext";
import {
  DEFAULT_RECEIVABLE_PERCENTAGE,
  calculateReceivableAmount,
  formatAccessKey,
  formatCurrencyBRL,
  formatDateBR,
  formatDateTimeBR,
  formatDocument,
  formatPercentageBR,
  formatPercentageInput,
  parsePercentageInput,
  triggerBlobDownload,
} from "../../../utils/formatters";

function toDateInputBRT(isoString) {
  if (!isoString) return "";
  const d = new Date(isoString);
  if (Number.isNaN(d.getTime())) return "";
  return new Intl.DateTimeFormat("sv-SE", { timeZone: "America/Sao_Paulo" }).format(d);
}

function normalizeAmount(value) {
  const raw = String(value ?? "").trim();
  if (!raw) return "";
  if (raw.includes(",") && raw.includes(".")) {
    return raw.replace(/\./g, "").replace(",", ".");
  }
  return raw.replace(",", ".");
}

function buildEditFormState(inv) {
  return {
    fiscalModel: inv.fiscal_model || "NFE",
    operationType: inv.operation_type || "INBOUND",
    invoiceNumber: inv.invoice_number || "",
    series: inv.series || "1",
    issuerName: inv.issuer?.legal_name || "",
    issuerDocument: inv.issuer?.document_number || "",
    recipientName: inv.recipient?.legal_name || "",
    recipientDocument: inv.recipient?.document_number || "",
    issueDate: toDateInputBRT(inv.issue_date),
    entryExitDate: toDateInputBRT(inv.created_at),
    totalAmount:
      inv.total_amount !== null && inv.total_amount !== undefined ? String(inv.total_amount) : "",
    receivablePercentage: formatPercentageInput(
      inv.receivable_percentage ?? DEFAULT_RECEIVABLE_PERCENTAGE
    ),
    accessKey: inv.access_key || "",
    operationNature: inv.operation_nature || "",
  };
}

export function InvoiceDetailModal({ invoiceId, onClose, onUpdated }) {
  const { hasPermission } = useAuth();
  const { loading, error, setError, run } = useAsyncAction();
  const [invoice, setInvoice] = useState(null);
  const [copied, setCopied] = useState(false);
  const [cancelMode, setCancelMode] = useState(false);
  const [cancelReason, setCancelReason] = useState("");
  const [deleteMode, setDeleteMode] = useState(false);
  const [editMode, setEditMode] = useState(false);
  const [editForm, setEditForm] = useState(null);
  const [initialDates, setInitialDates] = useState({ issueDate: "", entryExitDate: "" });
  const [saveSuccess, setSaveSuccess] = useState("");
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
    setDeleteMode(false);
    setEditMode(false);
    setEditForm(null);
    setSaveSuccess("");
    setError("");
    if (invoiceId) {
      fetchDetail();
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [invoiceId]);

  const handleOpenEdit = () => {
    if (!invoice) return;
    const formState = buildEditFormState(invoice);
    setEditForm(formState);
    setInitialDates({
      issueDate: formState.issueDate,
      entryExitDate: formState.entryExitDate,
    });
    setCancelMode(false);
    setDeleteMode(false);
    setSaveSuccess("");
    setError("");
    setEditMode(true);
  };

  const handleCancelEdit = () => {
    setEditMode(false);
    setEditForm(null);
    setError("");
  };

  const handleSaveEdit = async (e) => {
    e.preventDefault();
    if (!invoice || !editForm) return;

    const normalizedAmount = normalizeAmount(editForm.totalAmount);
    if (!normalizedAmount || Number.isNaN(Number(normalizedAmount)) || Number(normalizedAmount) < 0) {
      setError("Informe um valor total válido.");
      return;
    }

    const parsedPct = parsePercentageInput(editForm.receivablePercentage);
    if (parsedPct === null) {
      setError("Informe uma porcentagem de valor a receber entre 0% e 100%.");
      return;
    }

    const payload = {
      fiscal_model: editForm.fiscalModel,
      operation_type: editForm.operationType,
      invoice_number: editForm.invoiceNumber.trim(),
      series: editForm.series.trim() || "1",
      issuer_document: editForm.issuerDocument.replace(/\D/g, ""),
      issuer_name: editForm.issuerName.trim() || null,
      recipient_document: editForm.recipientDocument.replace(/\D/g, "") || null,
      recipient_name: editForm.recipientName.trim() || null,
      access_key: editForm.accessKey.replace(/\D/g, "") || null,
      total_amount: normalizedAmount,
      receivable_percentage: parsedPct,
      operation_nature: editForm.operationNature.trim() || null,
    };

    if (editForm.issueDate && editForm.issueDate !== initialDates.issueDate) {
      payload.issue_date = `${editForm.issueDate}T12:00:00-03:00`;
    }
    if (editForm.entryExitDate && editForm.entryExitDate !== initialDates.entryExitDate) {
      payload.created_at = `${editForm.entryExitDate}T12:00:00-03:00`;
    }

    try {
      await run(async () => {
        const updated = await invoicesService.updateInvoice(invoice.id, payload);
        setInvoice(updated);
        setEditMode(false);
        setEditForm(null);
        setSaveSuccess("Dados da nota fiscal atualizados com sucesso.");
        onUpdated?.();
      });
    } catch {
      // Erro exibido pelo useAsyncAction
    }
  };

  const handleCopyKey = async () => {
    if (!invoice?.access_key) return;
    await navigator.clipboard.writeText(invoice.access_key);
    setCopied(true);
    setTimeout(() => setCopied(false), 1800);
  };

  const handleTransition = async (nextStatus, reason = null) => {
    setSaveSuccess("");
    try {
      await run(async () => {
        const updated = await invoicesService.updateStatus(invoice.id, {
          status: nextStatus,
          reason,
        });
        setInvoice(updated);
        setCancelMode(false);
        setCancelReason("");
        if (nextStatus === "CANCELLED") {
          setEditMode(false);
        }
        onUpdated?.();
      });
    } catch {
      // Erro exibido pelo useAsyncAction
    }
  };

  const handleDownload = async (fileType) => {
    try {
      await run(async () => {
        const res = await invoicesService.downloadFile(invoice.id, fileType);
        const ext = fileType.toLowerCase();
        triggerBlobDownload(res.data, `${invoice.fiscal_model}_${invoice.invoice_number}.${ext}`);
      });
    } catch {
      // Erro exibido pelo useAsyncAction
    }
  };

  const handleAttachFile = async (file) => {
    if (!file) return;
    setSaveSuccess("");
    try {
      await run(async () => {
        const updated = await invoicesService.attachFile(invoice.id, file);
        setInvoice(updated);
        onUpdated?.();
      });
    } catch {
      // Erro exibido pelo useAsyncAction
    }
  };

  const handleDeleteInvoice = async () => {
    if (!invoice) return;
    setSaveSuccess("");
    try {
      await run(async () => {
        await invoicesService.deleteInvoice(invoice.id);
        onUpdated?.();
        onClose();
      });
    } catch {
      // Erro exibido pelo useAsyncAction
    }
  };

  const hasXml = invoice?.files?.some((f) => f.file_type === "XML");
  const hasPdf = invoice?.files?.some((f) => f.file_type === "PDF");
  const canEditData = invoice && invoice.status !== "CANCELLED" && hasPermission("invoices:upload");
  const canDelete = invoice && hasPermission("invoices:cancel");

  return (
    <Modal
      open={Boolean(invoiceId)}
      onClose={onClose}
      maxWidth="max-w-4xl"
      title={
        invoice
          ? `${invoice.fiscal_model === "NFE" ? "NF-e" : "NFS-e"} ${invoice.invoice_number} — Série ${invoice.series}`
          : "Carregando nota fiscal..."
      }
      subtitle={
        invoice
          ? `Emissão: ${formatDateBR(invoice.issue_date)} · Entrada/saída: ${formatDateBR(invoice.created_at)}`
          : ""
      }
    >
      {invoice ? (
        <div className="flex flex-col">
          <div className="px-6 py-5 flex flex-col gap-gutter-md">
            <div className="flex flex-wrap items-center justify-between gap-gutter-sm">
              <div className="flex flex-wrap items-center gap-2">
                <InvoiceStatusBadge status={invoice.status} />
                <OperationTypeBadge type={invoice.operation_type} />
              </div>
              <div className="flex flex-wrap items-center gap-3">
                <span className="font-body text-body-sm text-light-on-surface-variant">
                  Registrada por <strong>{invoice.uploaded_by_name}</strong>
                </span>
                {canEditData && !editMode ? (
                  <Button
                    variant="secondary"
                    icon="edit"
                    disabled={loading}
                    onClick={handleOpenEdit}
                  >
                    Editar dados
                  </Button>
                ) : null}
              </div>
            </div>

            {error ? (
              <div
                role="alert"
                className="rounded bg-light-error-container text-light-on-error-container px-4 py-3 font-body text-body-sm"
              >
                {error}
              </div>
            ) : null}

            {saveSuccess ? (
              <div
                role="status"
                className="rounded bg-success-container text-on-success-container px-4 py-3 font-body text-body-sm"
              >
                {saveSuccess}
              </div>
            ) : null}

            {editMode && editForm ? (
              <form
                onSubmit={handleSaveEdit}
                className="rounded bg-light-surface-container-low/55 border border-light-primary/30 p-4 flex flex-col gap-gutter-md"
              >
                <div className="flex items-center justify-between gap-2 border-b border-light-outline-variant/30 pb-2">
                  <span className="font-title text-title-md text-light-on-surface">
                    Editar dados da nota fiscal
                  </span>
                </div>

                <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-gutter-md">
                  <label className="flex flex-col gap-gutter-xs">
                    <span className="font-label text-label-md text-light-on-surface">Número da NF</span>
                    <input
                      type="text"
                      required
                      disabled={loading}
                      value={editForm.invoiceNumber}
                      onChange={(e) =>
                        setEditForm((prev) => ({ ...prev, invoiceNumber: e.target.value }))
                      }
                      className="rounded bg-light-surface-container-lowest border border-light-outline-variant/70 px-3 py-2 text-body-md font-mono"
                    />
                  </label>

                  <label className="flex flex-col gap-gutter-xs">
                    <span className="font-label text-label-md text-light-on-surface">Série</span>
                    <input
                      type="text"
                      required
                      disabled={loading}
                      value={editForm.series}
                      onChange={(e) =>
                        setEditForm((prev) => ({ ...prev, series: e.target.value }))
                      }
                      className="rounded bg-light-surface-container-lowest border border-light-outline-variant/70 px-3 py-2 text-body-md font-mono"
                    />
                  </label>

                  <label className="flex flex-col gap-gutter-xs">
                    <span className="font-label text-label-md text-light-on-surface">Tipo de operação</span>
                    <select
                      disabled={loading}
                      value={editForm.operationType}
                      onChange={(e) =>
                        setEditForm((prev) => ({ ...prev, operationType: e.target.value }))
                      }
                      className="rounded bg-light-surface-container-lowest border border-light-outline-variant/70 px-3 py-2 text-body-md"
                    >
                      <option value="INBOUND">Entrada</option>
                      <option value="OUTBOUND">Saída</option>
                    </select>
                  </label>

                  <label className="flex flex-col gap-gutter-xs">
                    <span className="font-label text-label-md text-light-on-surface">Modelo fiscal</span>
                    <select
                      disabled={loading}
                      value={editForm.fiscalModel}
                      onChange={(e) =>
                        setEditForm((prev) => ({ ...prev, fiscalModel: e.target.value }))
                      }
                      className="rounded bg-light-surface-container-lowest border border-light-outline-variant/70 px-3 py-2 text-body-md"
                    >
                      <option value="NFE">NF-e</option>
                      <option value="NFSE">NFS-e</option>
                    </select>
                  </label>

                  <label className="flex flex-col gap-gutter-xs">
                    <span className="font-label text-label-md text-light-on-surface">Data de emissão</span>
                    <input
                      type="date"
                      required
                      disabled={loading}
                      value={editForm.issueDate}
                      onChange={(e) =>
                        setEditForm((prev) => ({ ...prev, issueDate: e.target.value }))
                      }
                      className="rounded bg-light-surface-container-lowest border border-light-outline-variant/70 px-3 py-2 text-body-md tabular-nums"
                    />
                  </label>

                  <label className="flex flex-col gap-gutter-xs">
                    <span className="font-label text-label-md text-light-on-surface">
                      Data de entrada/saída
                    </span>
                    <input
                      type="date"
                      required
                      disabled={loading}
                      value={editForm.entryExitDate}
                      onChange={(e) =>
                        setEditForm((prev) => ({ ...prev, entryExitDate: e.target.value }))
                      }
                      className="rounded bg-light-surface-container-lowest border border-light-outline-variant/70 px-3 py-2 text-body-md tabular-nums"
                    />
                  </label>

                  <label className="flex flex-col gap-gutter-xs">
                    <span className="font-label text-label-md text-light-on-surface">
                      Razão Social (Emitente)
                    </span>
                    <input
                      type="text"
                      disabled={loading}
                      value={editForm.issuerName}
                      onChange={(e) =>
                        setEditForm((prev) => ({ ...prev, issuerName: e.target.value }))
                      }
                      className="rounded bg-light-surface-container-lowest border border-light-outline-variant/70 px-3 py-2 text-body-md"
                    />
                  </label>

                  <label className="flex flex-col gap-gutter-xs">
                    <span className="font-label text-label-md text-light-on-surface">
                      CNPJ / CPF (Emitente)
                    </span>
                    <input
                      type="text"
                      required
                      disabled={loading}
                      value={editForm.issuerDocument}
                      onChange={(e) =>
                        setEditForm((prev) => ({ ...prev, issuerDocument: e.target.value }))
                      }
                      placeholder="00.000.000/0001-00"
                      className="rounded bg-light-surface-container-lowest border border-light-outline-variant/70 px-3 py-2 text-body-md font-mono"
                    />
                  </label>

                  <label className="flex flex-col gap-gutter-xs">
                    <span className="font-label text-label-md text-light-on-surface">
                      Valor Total (R$)
                    </span>
                    <input
                      type="text"
                      required
                      disabled={loading}
                      value={editForm.totalAmount}
                      onChange={(e) =>
                        setEditForm((prev) => ({ ...prev, totalAmount: e.target.value }))
                      }
                      className="rounded bg-light-surface-container-lowest border border-light-outline-variant/70 px-3 py-2 text-body-md font-mono tabular-nums"
                    />
                  </label>

                  <label className="flex flex-col gap-gutter-xs">
                    <span className="font-label text-label-md text-light-on-surface">
                      Razão Social (Destinatário)
                    </span>
                    <input
                      type="text"
                      disabled={loading}
                      value={editForm.recipientName}
                      onChange={(e) =>
                        setEditForm((prev) => ({ ...prev, recipientName: e.target.value }))
                      }
                      className="rounded bg-light-surface-container-lowest border border-light-outline-variant/70 px-3 py-2 text-body-md"
                    />
                  </label>

                  <label className="flex flex-col gap-gutter-xs">
                    <span className="font-label text-label-md text-light-on-surface">
                      CNPJ / CPF (Destinatário)
                    </span>
                    <input
                      type="text"
                      disabled={loading}
                      value={editForm.recipientDocument}
                      onChange={(e) =>
                        setEditForm((prev) => ({ ...prev, recipientDocument: e.target.value }))
                      }
                      placeholder="00.000.000/0001-00"
                      className="rounded bg-light-surface-container-lowest border border-light-outline-variant/70 px-3 py-2 text-body-md font-mono"
                    />
                  </label>

                  <label className="flex flex-col gap-gutter-xs">
                    <span className="font-label text-label-md text-light-on-surface">
                      Valor a receber (%)
                    </span>
                    <div className="relative flex items-center">
                      <input
                        type="text"
                        inputMode="decimal"
                        required
                        disabled={loading}
                        value={editForm.receivablePercentage}
                        onChange={(e) =>
                          setEditForm((prev) => ({ ...prev, receivablePercentage: e.target.value }))
                        }
                        className="w-full rounded bg-light-surface-container-lowest border border-light-outline-variant/70 pl-3 pr-8 py-2 text-body-md font-mono tabular-nums"
                      />
                      <span className="pointer-events-none absolute right-3 font-mono text-body-sm text-light-on-surface-variant">
                        %
                      </span>
                    </div>
                    {parsePercentageInput(editForm.receivablePercentage) !== null &&
                    normalizeAmount(editForm.totalAmount) &&
                    !Number.isNaN(Number(normalizeAmount(editForm.totalAmount))) ? (
                      <span className="font-mono text-label-sm text-light-primary tabular-nums">
                        Valor a receber:{" "}
                        {formatCurrencyBRL(
                          calculateReceivableAmount(
                            normalizeAmount(editForm.totalAmount),
                            editForm.receivablePercentage
                          )
                        )}
                      </span>
                    ) : null}
                  </label>
                </div>

                <div className="grid grid-cols-1 sm:grid-cols-2 gap-gutter-md">
                  <label className="flex flex-col gap-gutter-xs">
                    <span className="font-label text-label-md text-light-on-surface">
                      Chave de Acesso (44 dígitos)
                    </span>
                    <input
                      type="text"
                      disabled={loading}
                      value={editForm.accessKey}
                      onChange={(e) =>
                        setEditForm((prev) => ({ ...prev, accessKey: e.target.value }))
                      }
                      className="rounded bg-light-surface-container-lowest border border-light-outline-variant/70 px-3 py-2 text-mono-sm font-mono"
                    />
                  </label>

                  <label className="flex flex-col gap-gutter-xs">
                    <span className="font-label text-label-md text-light-on-surface">
                      Natureza da Operação
                    </span>
                    <input
                      type="text"
                      disabled={loading}
                      value={editForm.operationNature}
                      onChange={(e) =>
                        setEditForm((prev) => ({ ...prev, operationNature: e.target.value }))
                      }
                      className="rounded bg-light-surface-container-lowest border border-light-outline-variant/70 px-3 py-2 text-body-md"
                    />
                  </label>
                </div>

                <div className="flex items-center justify-end gap-2 pt-2 border-t border-light-outline-variant/30">
                  <Button variant="secondary" disabled={loading} onClick={handleCancelEdit}>
                    Cancelar edição
                  </Button>
                  <Button variant="primary" type="submit" icon="save" disabled={loading}>
                    {loading ? "Salvando..." : "Salvar alterações"}
                  </Button>
                </div>
              </form>
            ) : (
              <>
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

                <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-gutter-md">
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
                      Data de emissão
                    </span>
                    <span className="font-body text-body-md text-light-on-surface tabular-nums">
                      {formatDateBR(invoice.issue_date)}
                    </span>
                  </div>
                  <div className="flex flex-col gap-0.5">
                    <span className="font-label text-label-md text-light-on-surface-variant">
                      Data de entrada/saída
                    </span>
                    <span className="font-body text-body-md text-light-on-surface tabular-nums">
                      {formatDateTimeBR(invoice.created_at)}
                    </span>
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
                    <span className="font-mono text-mono-sm text-light-on-surface-variant tabular-nums">
                      Valor a receber ({formatPercentageBR(invoice.receivable_percentage)}):{" "}
                      {formatCurrencyBRL(
                        calculateReceivableAmount(invoice.total_amount, invoice.receivable_percentage)
                      )}
                    </span>
                  </div>
                </div>
              </>
            )}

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
                  onChange={(e) => {
                    handleAttachFile(e.target.files?.[0]);
                    e.target.value = "";
                  }}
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
                        <strong>
                          {entry.new_status === "PAID"
                            ? "Pago"
                            : entry.new_status === "PENDING"
                              ? "Pendente"
                              : "Cancelada"}
                        </strong>{" "}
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

          {deleteMode && canDelete ? (
            <div
              role="alert"
              className="mx-6 mb-4 rounded bg-light-error-container/85 border border-light-error/30 text-light-on-error-container p-4 flex flex-col gap-3"
            >
              <p className="font-body text-body-sm">
                <strong>Excluir nota fiscal?</strong> A{" "}
                {invoice.fiscal_model === "NFE" ? "NF-e" : "NFS-e"} {invoice.invoice_number} será
                removida das listagens e dos indicadores do painel, preservando o registro para
                auditoria.
              </p>
              <div className="flex items-center justify-end gap-2">
                <Button
                  variant="secondary"
                  disabled={loading}
                  onClick={() => setDeleteMode(false)}
                >
                  Manter nota
                </Button>
                <Button
                  variant="danger"
                  icon="delete"
                  disabled={loading}
                  onClick={handleDeleteInvoice}
                >
                  {loading ? "Excluindo..." : "Confirmar exclusão"}
                </Button>
              </div>
            </div>
          ) : null}

          <footer className="flex flex-wrap items-center justify-between gap-gutter-sm px-6 py-4 bg-light-surface-container-low/50 border-t border-light-outline-variant/40">
            <div className="flex items-center gap-gutter-sm">
              <Button variant="secondary" onClick={onClose}>
                Fechar
              </Button>
              {canDelete && !deleteMode ? (
                <Button
                  variant="danger"
                  icon="delete"
                  disabled={loading}
                  onClick={() => {
                    setCancelMode(false);
                    setDeleteMode(true);
                  }}
                >
                  Excluir nota
                </Button>
              ) : null}
            </div>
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
