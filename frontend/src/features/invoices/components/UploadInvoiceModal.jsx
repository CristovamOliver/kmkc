import { useCallback, useEffect, useRef, useState } from "react";
import { Button } from "../../../components/ui/Button";
import { Modal } from "../../../components/ui/Modal";
import { useAsyncAction } from "../../../hooks/useAsyncAction";
import { extractErrorMessage } from "../../../services/apiClient";
import {
  MAX_UPLOAD_FILES,
  MAX_UPLOAD_SIZE_BYTES,
  MAX_UPLOAD_SIZE_MB,
  invoicesService,
} from "../../../services/invoicesService";
import {
  DEFAULT_RECEIVABLE_PERCENTAGE,
  calculateReceivableAmount,
  formatCurrencyBRL,
  formatFileSize,
  formatPercentageBR,
  formatPercentageInput,
  parsePercentageInput,
} from "../../../utils/formatters";

const SUPPORTED_EXTENSIONS = [".pdf", ".xml"];

function createDefaultFields(
  initialStatus = "PENDING",
  receivablePercentage = formatPercentageInput(DEFAULT_RECEIVABLE_PERCENTAGE)
) {
  return {
    operationType: "INBOUND",
    fiscalModel: "NFE",
    invoiceNumber: "",
    series: "1",
    issuerDocument: "",
    issuerName: "",
    recipientDocument: "",
    recipientName: "",
    accessKey: "",
    totalAmount: "",
    receivablePercentage,
    operationNature: "",
    initialStatus,
  };
}

function normalizeAmount(value) {
  const raw = String(value ?? "").trim();
  if (!raw) return "";
  if (raw.includes(",") && raw.includes(".")) {
    return raw.replace(/\./g, "").replace(",", ".");
  }
  return raw.replace(",", ".");
}

function isItemComplete(fields) {
  if (!fields.invoiceNumber.trim()) return false;
  const normalized = normalizeAmount(fields.totalAmount);
  if (!normalized || Number.isNaN(Number(normalized)) || Number(normalized) < 0) return false;
  if (parsePercentageInput(fields.receivablePercentage) === null) return false;
  if (fields.operationType !== "OUTBOUND" && !fields.issuerDocument.replace(/\D/g, "")) {
    return false;
  }
  return true;
}

function hasSupportedExtension(filename) {
  const lower = String(filename || "").toLowerCase();
  return SUPPORTED_EXTENSIONS.some((ext) => lower.endsWith(ext));
}

function getFileExtensionTag(filename) {
  const lower = String(filename || "").toLowerCase();
  if (lower.endsWith(".xml")) return "XML";
  if (lower.endsWith(".pdf")) return "PDF";
  return "ARQ";
}

function fileSignature(file) {
  return `${file.name}::${file.size}::${file.lastModified}`;
}

function InvoiceFieldsForm({ fields, onChange, disabled = false, required = false }) {
  const normalizedAmount = normalizeAmount(fields.totalAmount);
  const amountNum = normalizedAmount ? Number(normalizedAmount) : NaN;
  const parsedPct = parsePercentageInput(fields.receivablePercentage);
  const previewReceivable =
    !Number.isNaN(amountNum) && amountNum >= 0 && parsedPct !== null
      ? calculateReceivableAmount(amountNum, parsedPct)
      : null;

  return (
    <div className="flex flex-col gap-gutter-md">
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-gutter-md">
        <label className="flex flex-col gap-gutter-xs">
          <span className="font-label text-label-md text-light-on-surface">Tipo de operação</span>
          <select
            value={fields.operationType}
            disabled={disabled}
            onChange={(e) => onChange({ operationType: e.target.value })}
            className="w-full h-[42px] rounded bg-light-surface-container-lowest border border-light-outline-variant/70 px-3 py-2 text-body-md disabled:opacity-60"
          >
            <option value="INBOUND">Entrada (Compra / Serviço)</option>
            <option value="OUTBOUND">Saída (Faturamento)</option>
          </select>
        </label>

        <label className="flex flex-col gap-gutter-xs">
          <span className="font-label text-label-md text-light-on-surface">Modelo fiscal</span>
          <select
            value={fields.fiscalModel}
            disabled={disabled}
            onChange={(e) => onChange({ fiscalModel: e.target.value })}
            className="w-full h-[42px] rounded bg-light-surface-container-lowest border border-light-outline-variant/70 px-3 py-2 text-body-md disabled:opacity-60"
          >
            <option value="NFE">NF-e</option>
            <option value="NFSE">NFS-e</option>
          </select>
        </label>

        <label className="flex flex-col gap-gutter-xs">
          <span className="font-label text-label-md text-light-on-surface">Status inicial</span>
          <select
            value={fields.initialStatus}
            disabled={disabled}
            onChange={(e) => onChange({ initialStatus: e.target.value })}
            className="w-full h-[42px] rounded bg-light-surface-container-lowest border border-light-outline-variant/70 px-3 py-2 text-body-md disabled:opacity-60"
          >
            <option value="PENDING">Pendente</option>
            <option value="PAID">Pago</option>
          </select>
        </label>

        <label className="flex flex-col gap-gutter-xs">
          <span className="font-label text-label-md text-light-on-surface">Número</span>
          <input
            type="text"
            required={required}
            disabled={disabled}
            value={fields.invoiceNumber}
            onChange={(e) => onChange({ invoiceNumber: e.target.value })}
            placeholder="Ex.: 004130"
            className="w-full h-[42px] rounded bg-light-surface-container-lowest border border-light-outline-variant/70 px-3 py-2 text-body-md disabled:opacity-60"
          />
        </label>

        <label className="flex flex-col gap-gutter-xs">
          <span className="font-label text-label-md text-light-on-surface">Série</span>
          <input
            type="text"
            required={required}
            disabled={disabled}
            value={fields.series}
            onChange={(e) => onChange({ series: e.target.value })}
            placeholder="Ex.: 1 ou U"
            className="w-full h-[42px] rounded bg-light-surface-container-lowest border border-light-outline-variant/70 px-3 py-2 text-body-md disabled:opacity-60"
          />
        </label>

        <label className="flex flex-col gap-gutter-xs">
          <span className="font-label text-label-md text-light-on-surface">Valor Total (R$)</span>
          <input
            type="text"
            required={required}
            disabled={disabled}
            value={fields.totalAmount}
            onChange={(e) => onChange({ totalAmount: e.target.value })}
            placeholder="0,00"
            className="w-full h-[42px] rounded bg-light-surface-container-lowest border border-light-outline-variant/70 px-3 py-2 text-body-md font-mono tabular-nums disabled:opacity-60"
          />
        </label>

        <label className="flex flex-col gap-gutter-xs">
          <span className="font-label text-label-md text-light-on-surface">CNPJ/CPF Emitente</span>
          <input
            type="text"
            required={required && fields.operationType !== "OUTBOUND"}
            disabled={disabled}
            value={fields.issuerDocument}
            onChange={(e) => onChange({ issuerDocument: e.target.value })}
            placeholder="00.000.000/0001-00"
            className="w-full h-[42px] rounded bg-light-surface-container-lowest border border-light-outline-variant/70 px-3 py-2 text-body-md font-mono disabled:opacity-60"
          />
        </label>

        <label className="flex flex-col gap-gutter-xs">
          <span className="font-label text-label-md text-light-on-surface">
            Nome / Razão Social (Destinatário)
          </span>
          <input
            type="text"
            disabled={disabled}
            value={fields.recipientName}
            onChange={(e) => onChange({ recipientName: e.target.value })}
            placeholder="Nome / Razão social do destinatário"
            className="w-full h-[42px] rounded bg-light-surface-container-lowest border border-light-outline-variant/70 px-3 py-2 text-body-md disabled:opacity-60"
          />
        </label>

        <label className="flex flex-col gap-gutter-xs">
          <span className="font-label text-label-md text-light-on-surface">Razão Social Emitente</span>
          <input
            type="text"
            disabled={disabled}
            value={fields.issuerName}
            onChange={(e) => onChange({ issuerName: e.target.value })}
            placeholder="Nome do emitente"
            className="w-full h-[42px] rounded bg-light-surface-container-lowest border border-light-outline-variant/70 px-3 py-2 text-body-md disabled:opacity-60"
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
              required={required}
              disabled={disabled}
              value={fields.receivablePercentage}
              onChange={(e) => onChange({ receivablePercentage: e.target.value })}
              placeholder="5"
              className="w-full h-[42px] rounded bg-light-surface-container-lowest border border-light-outline-variant/70 pl-3 pr-8 py-2 text-body-md font-mono tabular-nums disabled:opacity-60"
            />
            <span className="pointer-events-none absolute right-3 font-mono text-body-sm text-light-on-surface-variant">
              %
            </span>
          </div>
          {previewReceivable !== null ? (
            <span className="font-mono text-label-sm text-light-primary tabular-nums">
              Valor a receber: {formatCurrencyBRL(previewReceivable)}
            </span>
          ) : parsedPct === null ? (
            <span className="font-body text-label-sm text-light-error">
              Informe um percentual entre 0% e 100%.
            </span>
          ) : null}
        </label>
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-2 gap-gutter-md">
        <label className="flex flex-col gap-gutter-xs">
          <span className="font-label text-label-md text-light-on-surface">
            Chave de Acesso (44 dígitos, opcional para NFS-e)
          </span>
          <input
            type="text"
            disabled={disabled}
            value={fields.accessKey}
            onChange={(e) => onChange({ accessKey: e.target.value })}
            placeholder="35261212345678000190550010000041281029384756"
            className="w-full h-[42px] rounded bg-light-surface-container-lowest border border-light-outline-variant/70 px-3 py-2 text-mono-sm font-mono disabled:opacity-60"
          />
        </label>

        <label className="flex flex-col gap-gutter-xs">
          <span className="font-label text-label-md text-light-on-surface">Natureza da Operação</span>
          <input
            type="text"
            disabled={disabled}
            value={fields.operationNature}
            onChange={(e) => onChange({ operationNature: e.target.value })}
            placeholder="Ex.: Compra para manutenção de frota"
            className="w-full h-[42px] rounded bg-light-surface-container-lowest border border-light-outline-variant/70 px-3 py-2 text-body-md disabled:opacity-60"
          />
        </label>
      </div>
    </div>
  );
}

function ItemStatusPill({ status }) {
  const styles = {
    parsing:
      "bg-light-surface-container text-light-on-surface-variant border-light-outline-variant/40",
    ready: "bg-success-container text-on-success-container border-success/20",
    needs_review: "bg-warning-container text-on-warning-container border-warning/25",
    submitting: "bg-light-primary-container/15 text-light-primary border-light-primary/25",
    success: "bg-success-container text-on-success-container border-success/30",
    error: "bg-light-error-container text-light-on-error-container border-light-error/25",
  };
  const labels = {
    parsing: "Analisando...",
    ready: "Pronto",
    needs_review: "Revisar dados",
    submitting: "Enviando...",
    success: "Registrada",
    error: "Erro",
  };
  return (
    <span
      className={`inline-flex items-center px-2 py-0.5 rounded-full border font-label text-label-sm shrink-0 ${
        styles[status] || styles.parsing
      }`}
    >
      {labels[status] || status}
    </span>
  );
}

export function UploadInvoiceModal({
  open,
  initialFile = null,
  initialFiles = null,
  onClose,
  onSuccess,
}) {
  const { loading, error, setError, run } = useAsyncAction();
  const [items, setItems] = useState([]);
  const [globalStatus, setGlobalStatus] = useState("PENDING");
  const [globalReceivablePct, setGlobalReceivablePct] = useState(
    formatPercentageInput(DEFAULT_RECEIVABLE_PERCENTAGE)
  );
  const [warning, setWarning] = useState("");
  const [batchSummary, setBatchSummary] = useState("");
  const [isDragging, setIsDragging] = useState(false);

  const fileInputRef = useRef(null);
  const sessionIdRef = useRef(0);
  const itemSeqRef = useRef(0);
  const itemsRef = useRef([]);
  const globalStatusRef = useRef(globalStatus);
  const globalReceivablePctRef = useRef(globalReceivablePct);

  useEffect(() => {
    itemsRef.current = items;
  }, [items]);

  useEffect(() => {
    globalStatusRef.current = globalStatus;
  }, [globalStatus]);

  useEffect(() => {
    globalReceivablePctRef.current = globalReceivablePct;
  }, [globalReceivablePct]);

  const resetModalState = useCallback(() => {
    sessionIdRef.current += 1;
    setItems([]);
    itemsRef.current = [];
    setGlobalStatus("PENDING");
    setGlobalReceivablePct(formatPercentageInput(DEFAULT_RECEIVABLE_PERCENTAGE));
    setWarning("");
    setBatchSummary("");
    setError("");
    setIsDragging(false);
  }, [setError]);

  const parseQueueItems = useCallback(async (itemsToParse, activeSession) => {
    const concurrency = 3;
    let cursor = 0;

    const worker = async () => {
      while (cursor < itemsToParse.length) {
        const current = itemsToParse[cursor];
        cursor += 1;
        if (sessionIdRef.current !== activeSession) return;

        try {
          const preview = await invoicesService.parsePreview(current.file, { skipOverlay: true });
          if (sessionIdRef.current !== activeSession) return;

          setItems((prev) =>
            prev.map((it) => {
              if (it.id !== current.id) return it;
              const nextFields = {
                ...it.fields,
                fiscalModel: preview.fiscal_model || it.fields.fiscalModel,
                operationType: preview.operation_type || it.fields.operationType,
                invoiceNumber: preview.invoice_number || it.fields.invoiceNumber,
                series: preview.series || it.fields.series,
                issuerDocument: preview.issuer_document || it.fields.issuerDocument,
                issuerName: preview.issuer_name || it.fields.issuerName,
                recipientDocument: preview.recipient_document || it.fields.recipientDocument,
                recipientName: preview.recipient_name || it.fields.recipientName,
                accessKey: preview.access_key || it.fields.accessKey,
                totalAmount:
                  preview.total_amount !== null && preview.total_amount !== undefined
                    ? String(preview.total_amount)
                    : it.fields.totalAmount,
                operationNature: preview.operation_nature || it.fields.operationNature,
              };

              const extractionNote =
                preview.extraction_status === "EXTRACTED"
                  ? `Dados extraídos automaticamente do ${preview.file_type}. Confira antes de registrar.`
                  : preview.extraction_status === "PARTIAL"
                    ? `Leitura parcial do ${preview.file_type}. Complete os campos restantes.`
                    : "Não foi possível ler o documento automaticamente. Preencha os dados manualmente.";

              return {
                ...it,
                fields: nextFields,
                extractionNote,
                status: isItemComplete(nextFields) ? "ready" : "needs_review",
              };
            })
          );
        } catch (err) {
          if (sessionIdRef.current !== activeSession) return;
          const isValidationFailure = err?.response?.status === 422 || err?.response?.status === 413;
          setItems((prev) =>
            prev.map((it) => {
              if (it.id !== current.id) return it;
              if (isValidationFailure) {
                return {
                  ...it,
                  status: "error",
                  clientBlocked: true,
                  error: extractErrorMessage(err),
                };
              }
              return {
                ...it,
                status: "needs_review",
                extractionNote: "Arquivo carregado. Preencha os dados fiscais manualmente.",
              };
            })
          );
        }
      }
    };

    const workers = Array.from({ length: Math.min(concurrency, itemsToParse.length) }, () =>
      worker()
    );
    await Promise.all(workers);
  }, []);

  const handleAddFiles = useCallback(
    (incomingList) => {
      const rawFiles = Array.from(incomingList || []).filter(Boolean);
      if (rawFiles.length === 0) return;

      setError("");
      setBatchSummary("");

      const currentItems = itemsRef.current;
      const existingSignatures = new Set(currentItems.map((it) => fileSignature(it.file)));
      const uniqueIncoming = rawFiles.filter((file) => {
        const sig = fileSignature(file);
        if (existingSignatures.has(sig)) return false;
        existingSignatures.add(sig);
        return true;
      });

      if (uniqueIncoming.length === 0) {
        setWarning("Os arquivos selecionados já estão na lista de envio.");
        return;
      }

      const remainingSlots = MAX_UPLOAD_FILES - currentItems.length;
      if (remainingSlots <= 0) {
        setWarning(
          `Limite máximo de ${MAX_UPLOAD_FILES} arquivos por envio atingido. Remova um item para adicionar outro.`
        );
        return;
      }

      let acceptedFiles = uniqueIncoming;
      if (uniqueIncoming.length > remainingSlots) {
        acceptedFiles = uniqueIncoming.slice(0, remainingSlots);
        setWarning(
          `Você pode enviar no máximo ${MAX_UPLOAD_FILES} arquivos por vez. Apenas os ${acceptedFiles.length} primeiros arquivos foram adicionados.`
        );
      } else {
        setWarning("");
      }

      const newItems = acceptedFiles.map((file) => {
        const id = `upload-${++itemSeqRef.current}`;
        if (!hasSupportedExtension(file.name)) {
          return {
            id,
            file,
            status: "error",
            clientBlocked: true,
            extractionNote: "",
            error: "Formato não suportado. Envie apenas PDF ou XML.",
            expanded: false,
            fields: createDefaultFields(globalStatusRef.current, globalReceivablePctRef.current),
          };
        }
        if (file.size > MAX_UPLOAD_SIZE_BYTES) {
          return {
            id,
            file,
            status: "error",
            clientBlocked: true,
            extractionNote: "",
            error: `O arquivo excede o limite máximo de ${MAX_UPLOAD_SIZE_MB} MB.`,
            expanded: false,
            fields: createDefaultFields(globalStatusRef.current, globalReceivablePctRef.current),
          };
        }
        return {
          id,
          file,
          status: "parsing",
          clientBlocked: false,
          extractionNote: "",
          error: "",
          expanded: false,
          fields: createDefaultFields(globalStatusRef.current, globalReceivablePctRef.current),
        };
      });

      const nextItems = [...currentItems, ...newItems];
      itemsRef.current = nextItems;
      setItems(nextItems);

      const parseable = newItems.filter((it) => !it.clientBlocked);
      if (parseable.length > 0) {
        parseQueueItems(parseable, sessionIdRef.current);
      }
    },
    [parseQueueItems, setError]
  );

  useEffect(() => {
    if (!open) {
      resetModalState();
      return;
    }
    const seedFiles =
      Array.isArray(initialFiles) && initialFiles.length > 0
        ? initialFiles
        : initialFile
          ? [initialFile]
          : [];
    if (seedFiles.length > 0) {
      handleAddFiles(seedFiles);
    }
  }, [open, initialFile, initialFiles, handleAddFiles, resetModalState]);

  const handleRemoveItem = (id) => {
    setWarning("");
    setError("");
    setItems((prev) => {
      const next = prev.filter((it) => it.id !== id);
      itemsRef.current = next;
      return next;
    });
  };

  const handleToggleExpand = (id) => {
    setItems((prev) =>
      prev.map((it) => (it.id === id ? { ...it, expanded: !it.expanded } : it))
    );
  };

  const handleUpdateItemFields = (id, patch) => {
    setItems((prev) =>
      prev.map((it) => {
        if (it.id !== id) return it;
        const nextFields = { ...it.fields, ...patch };
        if (it.clientBlocked || it.status === "success") {
          return { ...it, fields: nextFields };
        }
        return {
          ...it,
          fields: nextFields,
          error: "",
          status: isItemComplete(nextFields) ? "ready" : "needs_review",
        };
      })
    );
  };

  const handleGlobalStatusChange = (nextStatus) => {
    setGlobalStatus(nextStatus);
    setItems((prev) =>
      prev.map((it) =>
        it.status === "success"
          ? it
          : { ...it, fields: { ...it.fields, initialStatus: nextStatus } }
      )
    );
  };

  const handleGlobalReceivablePctChange = (nextPct) => {
    setGlobalReceivablePct(nextPct);
    setItems((prev) =>
      prev.map((it) => {
        if (it.status === "success") return it;
        const nextFields = { ...it.fields, receivablePercentage: nextPct };
        if (it.clientBlocked || it.status === "parsing") {
          return { ...it, fields: nextFields };
        }
        return {
          ...it,
          fields: nextFields,
          status: isItemComplete(nextFields) ? "ready" : "needs_review",
        };
      })
    );
  };

  const isBatchMode = items.length > 1;
  const singleItem = items.length === 1 ? items[0] : null;
  const anyParsing = items.some((it) => it.status === "parsing");
  const submittableItems = items.filter((it) => it.status !== "success" && !it.clientBlocked);
  const failedRetryCount = items.filter((it) => it.status === "error" && !it.clientBlocked).length;

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError("");
    setBatchSummary("");

    if (items.length === 0) {
      setError("Selecione ao menos um arquivo PDF DANFE ou XML.");
      return;
    }

    if (anyParsing) {
      setError("Aguarde a análise automática dos arquivos terminar antes de registrar.");
      return;
    }

    // Fluxo de arquivo único
    if (singleItem) {
      if (singleItem.clientBlocked) {
        setError(singleItem.error || "Arquivo inválido para envio.");
        return;
      }

      await run(async () => {
        const f = singleItem.fields;
        const formData = new FormData();
        formData.append("file", singleItem.file);
        formData.append("operation_type", f.operationType);
        formData.append("fiscal_model", f.fiscalModel);
        formData.append("invoice_number", f.invoiceNumber.trim());
        formData.append("series", f.series.trim() || "1");
        formData.append("issuer_document", f.issuerDocument.replace(/\D/g, ""));
        if (f.issuerName.trim()) formData.append("issuer_name", f.issuerName.trim());
        if (f.recipientDocument.replace(/\D/g, "")) {
          formData.append("recipient_document", f.recipientDocument.replace(/\D/g, ""));
        }
        if (f.recipientName.trim()) formData.append("recipient_name", f.recipientName.trim());
        if (f.accessKey.replace(/\D/g, "")) {
          formData.append("access_key", f.accessKey.replace(/\D/g, ""));
        }
        if (f.operationNature.trim()) {
          formData.append("operation_nature", f.operationNature.trim());
        }
        const parsedPct = parsePercentageInput(f.receivablePercentage);
        if (parsedPct === null) {
          throw new Error("Informe uma porcentagem de valor a receber entre 0% e 100%.");
        }
        formData.append("total_amount", normalizeAmount(f.totalAmount));
        formData.append("receivable_percentage", String(parsedPct));
        formData.append("initial_status", f.initialStatus);

        await invoicesService.uploadInvoice(formData);
        onSuccess?.();
        onClose();
      });
      return;
    }

    // Fluxo em lote (2 a 10 arquivos)
    if (submittableItems.length === 0) {
      setError(
        "Não há arquivos válidos pendentes para envio. Remova os arquivos com erro ou adicione novos documentos."
      );
      return;
    }

    const firstIncomplete = submittableItems.find((it) => !isItemComplete(it.fields));
    if (firstIncomplete) {
      setItems((prev) =>
        prev.map((it) => (it.id === firstIncomplete.id ? { ...it, expanded: true } : it))
      );
      setError(
        'Preencha os campos obrigatórios dos arquivos marcados como "Revisar dados" ou remova-os antes de enviar.'
      );
      return;
    }

    await run(async () => {
      const formData = new FormData();
      formData.append("initial_status", globalStatus);

      const metadataPayload = submittableItems.map((it) => {
        const f = it.fields;
        const normalizedAmount = normalizeAmount(f.totalAmount);
        const parsedPct = parsePercentageInput(f.receivablePercentage);
        const digitsKey = f.accessKey.replace(/\D/g, "");
        const digitsDoc = f.issuerDocument.replace(/\D/g, "");
        const digitsRecDoc = f.recipientDocument.replace(/\D/g, "");
        return {
          operation_type: f.operationType,
          fiscal_model: f.fiscalModel,
          invoice_number: f.invoiceNumber.trim() || null,
          series: f.series.trim() || "1",
          issuer_document: digitsDoc || null,
          issuer_name: f.issuerName.trim() || null,
          recipient_document: digitsRecDoc || null,
          recipient_name: f.recipientName.trim() || null,
          access_key: digitsKey || null,
          operation_nature: f.operationNature.trim() || null,
          total_amount: normalizedAmount || null,
          receivable_percentage: parsedPct !== null ? parsedPct : DEFAULT_RECEIVABLE_PERCENTAGE,
          initial_status: f.initialStatus,
        };
      });

      formData.append("items_metadata", JSON.stringify(metadataPayload));
      submittableItems.forEach((it) => {
        formData.append("files", it.file);
      });

      const batchResponse = await invoicesService.uploadInvoicesBatch(formData);
      const outcomeById = new Map();
      batchResponse.results.forEach((res) => {
        const target = submittableItems[res.index];
        if (target) {
          outcomeById.set(target.id, res);
        }
      });

      setItems((prev) => {
        const updated = prev.map((it) => {
          const outcome = outcomeById.get(it.id);
          if (!outcome) return it;
          if (outcome.success) {
            return { ...it, status: "success", error: "", expanded: false };
          }
          return {
            ...it,
            status: "error",
            error: outcome.error || "Não foi possível registrar este documento.",
          };
        });
        itemsRef.current = updated;
        return updated;
      });

      if (batchResponse.succeeded > 0) {
        onSuccess?.();
      }

      const hasBlockedItems = itemsRef.current.some((it) => it.clientBlocked);
      if (batchResponse.failed === 0 && !hasBlockedItems) {
        onClose();
        return;
      }

      if (batchResponse.succeeded > 0 && batchResponse.failed > 0) {
        setBatchSummary(
          `${batchResponse.succeeded} de ${batchResponse.total} notas registradas com sucesso. Corrija ou remova os ${batchResponse.failed} arquivo(s) com erro abaixo.`
        );
      } else if (batchResponse.failed > 0) {
        setError(
          "Nenhuma nota do lote pôde ser registrada. Verifique os erros indicados em cada arquivo."
        );
      } else if (hasBlockedItems) {
        setBatchSummary(
          `${batchResponse.succeeded} nota(s) registrada(s) com sucesso. Os arquivos inválidos permaneceram na lista para conferência.`
        );
      }
    });
  };

  const submitLabel = loading
    ? isBatchMode
      ? "Registrando lote..."
      : "Registrando..."
    : isBatchMode
      ? failedRetryCount > 0 && failedRetryCount === submittableItems.length
        ? `Reenviar com erro (${submittableItems.length})`
        : `Registrar ${submittableItems.length} ${submittableItems.length === 1 ? "nota" : "notas"}`
      : "Registrar nota";

  return (
    <Modal
      open={open}
      onClose={onClose}
      maxWidth={isBatchMode ? "max-w-5xl" : "max-w-4xl"}
      title={isBatchMode ? "Enviar Notas Fiscais em Lote" : "Enviar Nota Fiscal"}
      subtitle={`Importe até ${MAX_UPLOAD_FILES} arquivos PDF DANFE ou XML por vez (máximo de ${MAX_UPLOAD_SIZE_MB} MB cada).`}
    >
      <form onSubmit={handleSubmit} className="px-6 py-5 flex flex-col gap-gutter-md">
        {error ? (
          <div
            role="alert"
            className="rounded bg-light-error-container text-light-on-error-container px-4 py-3 font-body text-body-sm"
          >
            {error}
          </div>
        ) : null}

        {warning ? (
          <div
            role="status"
            className="rounded bg-warning-container text-on-warning-container px-4 py-3 font-body text-body-sm"
          >
            {warning}
          </div>
        ) : null}

        {batchSummary ? (
          <div
            role="status"
            className="rounded bg-success-container text-on-success-container px-4 py-3 font-body text-body-sm"
          >
            {batchSummary}
          </div>
        ) : null}

        <label
          onDragOver={(e) => {
            e.preventDefault();
            if (!isDragging) setIsDragging(true);
          }}
          onDragLeave={() => setIsDragging(false)}
          onDrop={(e) => {
            e.preventDefault();
            setIsDragging(false);
            if (e.dataTransfer.files?.length) handleAddFiles(e.dataTransfer.files);
          }}
          className={`cursor-pointer rounded border-2 border-dashed p-5 flex flex-col items-center text-center gap-gutter-xs transition-colors ${
            isDragging
              ? "border-light-primary bg-light-primary-container/10"
              : "border-light-outline-variant/70 bg-light-surface-container-low/50 hover:border-light-primary/60"
          }`}
        >
          <span className="material-symbols-outlined text-[28px] text-light-primary" aria-hidden="true">
            upload_file
          </span>
          <span className="font-label text-label-lg text-light-on-surface">
            {items.length === 0
              ? "Selecione ou arraste até 10 arquivos PDF / XML"
              : items.length < MAX_UPLOAD_FILES
                ? `${items.length} de ${MAX_UPLOAD_FILES} arquivos selecionados — clique ou arraste para adicionar mais`
                : `Limite de ${MAX_UPLOAD_FILES} arquivos atingido`}
          </span>
          <span className="font-body text-body-sm text-light-on-surface-variant">
            {anyParsing
              ? "Extraindo metadados fiscais..."
              : `Máximo de ${MAX_UPLOAD_FILES} arquivos por envio e ${MAX_UPLOAD_SIZE_MB} MB por documento.`}
          </span>
          <input
            ref={fileInputRef}
            type="file"
            multiple
            accept=".pdf,.xml,application/pdf,application/xml,text/xml"
            className="hidden"
            disabled={loading || items.length >= MAX_UPLOAD_FILES}
            onChange={(e) => {
              handleAddFiles(e.target.files);
              e.target.value = "";
            }}
          />
        </label>

        {/* Modo arquivo único: mantém o formulário expandido imediatamente */}
        {singleItem ? (
          <>
            <div className="flex items-center justify-between gap-2 rounded bg-light-surface-container-low/60 border border-light-outline-variant/40 px-3.5 py-2.5">
              <div className="flex items-center gap-2.5 min-w-0">
                <span className="inline-flex items-center justify-center px-2 py-0.5 rounded bg-light-primary-container/15 text-light-primary font-mono text-label-sm shrink-0">
                  {getFileExtensionTag(singleItem.file.name)}
                </span>
                <div className="min-w-0">
                  <p className="font-label text-label-md text-light-on-surface truncate">
                    {singleItem.file.name}
                  </p>
                  <p className="font-mono text-mono-sm text-light-on-surface-variant tabular-nums">
                    {formatFileSize(singleItem.file.size)}
                  </p>
                </div>
              </div>
              <div className="flex items-center gap-2 shrink-0">
                <ItemStatusPill status={singleItem.status} />
                <button
                  type="button"
                  onClick={() => handleRemoveItem(singleItem.id)}
                  disabled={loading}
                  aria-label={`Remover ${singleItem.file.name}`}
                  className="inline-flex items-center justify-center w-7 h-7 rounded-full text-light-on-surface-variant hover:bg-light-error-container hover:text-light-on-error-container transition-colors"
                >
                  <span className="material-symbols-outlined text-[18px]" aria-hidden="true">
                    close
                  </span>
                </button>
              </div>
            </div>

            {singleItem.error ? (
              <div className="rounded bg-light-error-container text-light-on-error-container px-3.5 py-2.5 font-body text-body-sm">
                {singleItem.error}
              </div>
            ) : singleItem.extractionNote ? (
              <div className="rounded bg-light-tertiary-container/60 text-light-on-tertiary-container px-3.5 py-2.5 font-body text-body-sm">
                {singleItem.extractionNote}
              </div>
            ) : null}

            {!singleItem.clientBlocked ? (
              <InvoiceFieldsForm
                fields={singleItem.fields}
                onChange={(patch) => handleUpdateItemFields(singleItem.id, patch)}
                disabled={loading}
                required
              />
            ) : null}
          </>
        ) : null}

        {/* Modo lote (2 a 10 arquivos) */}
        {isBatchMode ? (
          <div className="flex flex-col gap-gutter-sm">
            <div className="flex flex-wrap items-center justify-between gap-gutter-sm rounded bg-light-surface-container-low/60 border border-light-outline-variant/40 px-4 py-3">
              <div className="flex flex-wrap items-center gap-4">
                <div className="flex items-center gap-2">
                  <span className="font-label text-label-md text-light-on-surface">
                    Status inicial:
                  </span>
                  <select
                    value={globalStatus}
                    disabled={loading}
                    aria-label="Status inicial para o lote"
                    onChange={(e) => handleGlobalStatusChange(e.target.value)}
                    className="rounded bg-light-surface-container-lowest border border-light-outline-variant/70 px-3 py-1.5 text-body-sm"
                  >
                    <option value="PENDING">Pendente</option>
                    <option value="PAID">Pago</option>
                  </select>
                </div>

                <label className="flex items-center gap-2">
                  <span className="font-label text-label-md text-light-on-surface">
                    Valor a receber (%):
                  </span>
                  <div className="relative flex items-center">
                    <input
                      type="text"
                      inputMode="decimal"
                      disabled={loading}
                      aria-label="Porcentagem padrão de valor a receber para o lote"
                      value={globalReceivablePct}
                      onChange={(e) => handleGlobalReceivablePctChange(e.target.value)}
                      className="w-20 rounded bg-light-surface-container-lowest border border-light-outline-variant/70 pl-2.5 pr-6 py-1.5 text-body-sm font-mono tabular-nums"
                    />
                    <span className="pointer-events-none absolute right-2 font-mono text-label-sm text-light-on-surface-variant">
                      %
                    </span>
                  </div>
                </label>
              </div>
              <button
                type="button"
                disabled={loading}
                onClick={resetModalState}
                className="font-label text-label-md text-light-secondary hover:underline disabled:opacity-50"
              >
                Limpar lista
              </button>
            </div>

            <ul className="flex flex-col gap-2 max-h-[42vh] overflow-y-auto pr-1">
              {items.map((item) => {
                const amountNum = Number(normalizeAmount(item.fields.totalAmount));
                const hasAmount =
                  item.fields.totalAmount !== "" && !Number.isNaN(amountNum) && amountNum >= 0;
                const modelLabel = item.fields.fiscalModel === "NFSE" ? "NFS-e" : "NF-e";

                return (
                  <li
                    key={item.id}
                    className={`rounded border transition-colors ${
                      item.status === "error"
                        ? "border-light-error/45 bg-light-error-container/15"
                        : item.status === "success"
                          ? "border-success/35 bg-success-container/20"
                          : "border-light-outline-variant/50 bg-light-surface-container-lowest/75"
                    }`}
                  >
                    <div className="flex items-center justify-between gap-3 px-3.5 py-2.5">
                      <div className="flex items-center gap-2.5 min-w-0">
                        <span className="inline-flex items-center justify-center px-2 py-0.5 rounded bg-light-primary-container/15 text-light-primary font-mono text-label-sm shrink-0">
                          {getFileExtensionTag(item.file.name)}
                        </span>
                        <div className="min-w-0">
                          <p className="font-label text-label-md text-light-on-surface truncate">
                            {item.file.name}
                          </p>
                          <div className="flex flex-wrap items-center gap-x-2 gap-y-0.5 font-body text-body-sm text-light-on-surface-variant">
                            <span className="font-mono text-mono-sm tabular-nums">
                              {formatFileSize(item.file.size)}
                            </span>
                            {item.fields.invoiceNumber ? (
                              <span className="font-mono text-mono-sm tabular-nums">
                                • {modelLabel} {item.fields.invoiceNumber}
                              </span>
                            ) : null}
                            {item.fields.issuerName ? (
                              <span className="truncate max-w-[200px]">
                                • {item.fields.issuerName}
                              </span>
                            ) : null}
                            {hasAmount ? (
                              <span className="font-mono text-mono-sm font-semibold text-light-on-surface tabular-nums">
                                • {formatCurrencyBRL(amountNum)}
                              </span>
                            ) : null}
                            {hasAmount && parsePercentageInput(item.fields.receivablePercentage) !== null ? (
                              <span className="font-mono text-mono-sm font-semibold text-light-primary tabular-nums">
                                • Receber ({formatPercentageBR(item.fields.receivablePercentage)}):{" "}
                                {formatCurrencyBRL(
                                  calculateReceivableAmount(
                                    amountNum,
                                    item.fields.receivablePercentage
                                  )
                                )}
                              </span>
                            ) : null}
                          </div>
                        </div>
                      </div>

                      <div className="flex items-center gap-1.5 shrink-0">
                        <ItemStatusPill status={item.status} />
                        {!item.clientBlocked && item.status !== "success" ? (
                          <button
                            type="button"
                            onClick={() => handleToggleExpand(item.id)}
                            disabled={loading || item.status === "parsing"}
                            aria-expanded={item.expanded}
                            aria-label={
                              item.expanded
                                ? `Recolher edição de ${item.file.name}`
                                : `Editar dados de ${item.file.name}`
                            }
                            title={item.expanded ? "Recolher campos" : "Revisar ou editar campos"}
                            className="inline-flex items-center justify-center w-7 h-7 rounded-full text-light-on-surface-variant hover:bg-light-surface-container-low hover:text-light-primary transition-colors disabled:opacity-50"
                          >
                            <span className="material-symbols-outlined text-[18px]" aria-hidden="true">
                              {item.expanded ? "expand_less" : "edit"}
                            </span>
                          </button>
                        ) : null}
                        <button
                          type="button"
                          onClick={() => handleRemoveItem(item.id)}
                          disabled={loading}
                          aria-label={`Remover ${item.file.name}`}
                          title="Remover arquivo"
                          className="inline-flex items-center justify-center w-7 h-7 rounded-full text-light-on-surface-variant hover:bg-light-error-container hover:text-light-on-error-container transition-colors disabled:opacity-50"
                        >
                          <span className="material-symbols-outlined text-[18px]" aria-hidden="true">
                            close
                          </span>
                        </button>
                      </div>
                    </div>

                    {item.error ? (
                      <div className="px-3.5 pb-2.5 text-body-sm text-light-on-error-container">
                        {item.error}
                      </div>
                    ) : null}

                    {item.expanded && !item.clientBlocked && item.status !== "success" ? (
                      <div className="px-3.5 pb-3.5 pt-2.5 border-t border-light-outline-variant/35">
                        {item.extractionNote ? (
                          <p className="mb-3 rounded bg-light-tertiary-container/60 text-light-on-tertiary-container px-3 py-2 font-body text-body-sm">
                            {item.extractionNote}
                          </p>
                        ) : null}
                        <InvoiceFieldsForm
                          fields={item.fields}
                          onChange={(patch) => handleUpdateItemFields(item.id, patch)}
                          disabled={loading}
                        />
                      </div>
                    ) : null}
                  </li>
                );
              })}
            </ul>
          </div>
        ) : null}

        <footer className="flex items-center justify-end gap-gutter-sm pt-4 border-t border-light-outline-variant/40">
          <Button variant="secondary" onClick={onClose}>
            {batchSummary ? "Fechar" : "Cancelar"}
          </Button>
          <Button
            variant="primary"
            type="submit"
            disabled={loading || anyParsing || items.length === 0 || submittableItems.length === 0}
          >
            {submitLabel}
          </Button>
        </footer>
      </form>
    </Modal>
  );
}
