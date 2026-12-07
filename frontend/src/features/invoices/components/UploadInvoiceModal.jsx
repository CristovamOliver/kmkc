import { useEffect, useState } from "react";
import { Button } from "../../../components/ui/Button";
import { Modal } from "../../../components/ui/Modal";
import { useAsyncAction } from "../../../hooks/useAsyncAction";
import { invoicesService } from "../../../services/invoicesService";

export function UploadInvoiceModal({ open, initialFile = null, onClose, onSuccess }) {
  const { loading, error, setError, run } = useAsyncAction();
  const [file, setFile] = useState(null);
  const [parsing, setParsing] = useState(false);
  const [extractionNote, setExtractionNote] = useState("");

  const [operationType, setOperationType] = useState("INBOUND");
  const [fiscalModel, setFiscalModel] = useState("NFE");
  const [invoiceNumber, setInvoiceNumber] = useState("");
  const [series, setSeries] = useState("1");
  const [issuerDocument, setIssuerDocument] = useState("");
  const [issuerName, setIssuerName] = useState("");
  const [accessKey, setAccessKey] = useState("");
  const [totalAmount, setTotalAmount] = useState("");
  const [operationNature, setOperationNature] = useState("");
  const [initialStatus, setInitialStatus] = useState("PENDING");

  const resetForm = () => {
    setFile(null);
    setExtractionNote("");
    setError("");
    setOperationType("INBOUND");
    setFiscalModel("NFE");
    setInvoiceNumber("");
    setSeries("1");
    setIssuerDocument("");
    setIssuerName("");
    setAccessKey("");
    setTotalAmount("");
    setOperationNature("");
    setInitialStatus("PENDING");
  };

  const handleSelectFile = async (selected) => {
    if (!selected) return;
    setFile(selected);
    setError("");
    setParsing(true);
    try {
      const preview = await invoicesService.parsePreview(selected);
      if (preview.fiscal_model) setFiscalModel(preview.fiscal_model);
      if (preview.operation_type) setOperationType(preview.operation_type);
      if (preview.invoice_number) setInvoiceNumber(preview.invoice_number);
      if (preview.series) setSeries(preview.series);
      if (preview.issuer_document) setIssuerDocument(preview.issuer_document);
      if (preview.issuer_name) setIssuerName(preview.issuer_name);
      if (preview.access_key) setAccessKey(preview.access_key);
      if (preview.total_amount !== null && preview.total_amount !== undefined) {
        setTotalAmount(String(preview.total_amount));
      }
      if (preview.operation_nature) setOperationNature(preview.operation_nature);

      if (preview.extraction_status === "EXTRACTED") {
        setExtractionNote(`Dados extraídos automaticamente do ${preview.file_type}. Confira antes de registrar.`);
      } else if (preview.extraction_status === "PARTIAL") {
        setExtractionNote(`Leitura parcial do ${preview.file_type}. Complete os campos restantes.`);
      } else {
        setExtractionNote("Não foi possível ler o documento automaticamente. Preencha os dados manualmente.");
      }
    } catch {
      setExtractionNote("Arquivo carregado. Preencha os dados fiscais manualmente.");
    } finally {
      setParsing(false);
    }
  };

  useEffect(() => {
    if (open && initialFile) {
      handleSelectFile(initialFile);
    }
    if (!open) {
      resetForm();
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [open, initialFile]);

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (!file) {
      setError("Selecione um arquivo PDF DANFE ou XML.");
      return;
    }

    await run(async () => {
      const formData = new FormData();
      formData.append("file", file);
      formData.append("operation_type", operationType);
      formData.append("fiscal_model", fiscalModel);
      formData.append("invoice_number", invoiceNumber.trim());
      formData.append("series", series.trim() || "1");
      formData.append("issuer_document", issuerDocument.replace(/\D/g, ""));
      if (issuerName.trim()) formData.append("issuer_name", issuerName.trim());
      if (accessKey.replace(/\D/g, "")) formData.append("access_key", accessKey.replace(/\D/g, ""));
      if (operationNature.trim()) formData.append("operation_nature", operationNature.trim());
      formData.append("total_amount", String(totalAmount).replace(",", "."));
      formData.append("initial_status", initialStatus);

      await invoicesService.uploadInvoice(formData);
      onSuccess?.();
      onClose();
    });
  };

  return (
    <Modal
      open={open}
      onClose={onClose}
      title="Enviar Nota Fiscal"
      subtitle="Importe o PDF DANFE ou XML e confira os dados fiscais."
    >
      <form onSubmit={handleSubmit} className="px-6 py-5 flex flex-col gap-gutter-md">
        {error ? (
          <div className="rounded bg-light-error-container text-light-on-error-container px-4 py-3 font-body text-body-sm">
            {error}
          </div>
        ) : null}

        <label
          onDragOver={(e) => e.preventDefault()}
          onDrop={(e) => {
            e.preventDefault();
            if (e.dataTransfer.files?.[0]) handleSelectFile(e.dataTransfer.files[0]);
          }}
          className="cursor-pointer rounded border-2 border-dashed border-light-outline-variant/70 bg-light-surface-container-low/50 p-5 flex flex-col items-center text-center gap-gutter-xs hover:border-light-primary/60 transition-colors"
        >
          <span className="material-symbols-outlined text-[28px] text-light-primary" aria-hidden="true">
            upload_file
          </span>
          <span className="font-label text-label-lg text-light-on-surface">
            {file ? file.name : "Selecione ou arraste o arquivo PDF / XML"}
          </span>
          <span className="font-body text-body-sm text-light-on-surface-variant">
            {parsing ? "Extraindo metadados fiscais..." : "Tamanho máximo de 10 MB por documento."}
          </span>
          <input
            type="file"
            accept=".pdf,.xml,application/pdf,application/xml,text/xml"
            className="hidden"
            onChange={(e) => handleSelectFile(e.target.files?.[0])}
          />
        </label>

        {extractionNote ? (
          <div className="rounded bg-light-tertiary-container/60 text-light-on-tertiary-container px-3.5 py-2.5 font-body text-body-sm">
            {extractionNote}
          </div>
        ) : null}

        <div className="grid grid-cols-1 sm:grid-cols-2 gap-gutter-md">
          <label className="flex flex-col gap-gutter-xs">
            <span className="font-label text-label-md text-light-on-surface">Tipo de operação</span>
            <select
              value={operationType}
              onChange={(e) => setOperationType(e.target.value)}
              className="rounded bg-light-surface-container-lowest border border-light-outline-variant/70 px-3 py-2 text-body-md"
            >
              <option value="INBOUND">Entrada (Compra / Serviço)</option>
              <option value="OUTBOUND">Saída (Faturamento)</option>
            </select>
          </label>

          <label className="flex flex-col gap-gutter-xs">
            <span className="font-label text-label-md text-light-on-surface">Modelo fiscal</span>
            <select
              value={fiscalModel}
              onChange={(e) => setFiscalModel(e.target.value)}
              className="rounded bg-light-surface-container-lowest border border-light-outline-variant/70 px-3 py-2 text-body-md"
            >
              <option value="NFE">NF-e</option>
              <option value="NFSE">NFS-e</option>
            </select>
          </label>

          <label className="flex flex-col gap-gutter-xs">
            <span className="font-label text-label-md text-light-on-surface">Número</span>
            <input
              type="text"
              required
              value={invoiceNumber}
              onChange={(e) => setInvoiceNumber(e.target.value)}
              placeholder="Ex.: 004130"
              className="rounded bg-light-surface-container-lowest border border-light-outline-variant/70 px-3 py-2 text-body-md"
            />
          </label>

          <label className="flex flex-col gap-gutter-xs">
            <span className="font-label text-label-md text-light-on-surface">Série</span>
            <input
              type="text"
              required
              value={series}
              onChange={(e) => setSeries(e.target.value)}
              placeholder="Ex.: 1 ou U"
              className="rounded bg-light-surface-container-lowest border border-light-outline-variant/70 px-3 py-2 text-body-md"
            />
          </label>

          <label className="flex flex-col gap-gutter-xs">
            <span className="font-label text-label-md text-light-on-surface">CNPJ/CPF Emitente</span>
            <input
              type="text"
              required
              value={issuerDocument}
              onChange={(e) => setIssuerDocument(e.target.value)}
              placeholder="00.000.000/0001-00"
              className="rounded bg-light-surface-container-lowest border border-light-outline-variant/70 px-3 py-2 text-body-md font-mono"
            />
          </label>

          <label className="flex flex-col gap-gutter-xs">
            <span className="font-label text-label-md text-light-on-surface">Razão Social Emitente</span>
            <input
              type="text"
              value={issuerName}
              onChange={(e) => setIssuerName(e.target.value)}
              placeholder="Nome do emitente"
              className="rounded bg-light-surface-container-lowest border border-light-outline-variant/70 px-3 py-2 text-body-md"
            />
          </label>

          <label className="flex flex-col gap-gutter-xs">
            <span className="font-label text-label-md text-light-on-surface">Valor Total (R$)</span>
            <input
              type="text"
              required
              value={totalAmount}
              onChange={(e) => setTotalAmount(e.target.value)}
              placeholder="0,00"
              className="rounded bg-light-surface-container-lowest border border-light-outline-variant/70 px-3 py-2 text-body-md font-mono tabular-nums"
            />
          </label>

          <label className="flex flex-col gap-gutter-xs">
            <span className="font-label text-label-md text-light-on-surface">Status inicial</span>
            <select
              value={initialStatus}
              onChange={(e) => setInitialStatus(e.target.value)}
              className="rounded bg-light-surface-container-lowest border border-light-outline-variant/70 px-3 py-2 text-body-md"
            >
              <option value="PENDING">Pendente</option>
              <option value="PAID">Pago</option>
            </select>
          </label>
        </div>

        <label className="flex flex-col gap-gutter-xs">
          <span className="font-label text-label-md text-light-on-surface">
            Chave de Acesso (44 dígitos, opcional para NFS-e)
          </span>
          <input
            type="text"
            value={accessKey}
            onChange={(e) => setAccessKey(e.target.value)}
            placeholder="35261212345678000190550010000041281029384756"
            className="rounded bg-light-surface-container-lowest border border-light-outline-variant/70 px-3 py-2 text-mono-sm font-mono"
          />
        </label>

        <label className="flex flex-col gap-gutter-xs">
          <span className="font-label text-label-md text-light-on-surface">
            Natureza da Operação
          </span>
          <input
            type="text"
            value={operationNature}
            onChange={(e) => setOperationNature(e.target.value)}
            placeholder="Ex.: Compra para manutenção de frota"
            className="rounded bg-light-surface-container-lowest border border-light-outline-variant/70 px-3 py-2 text-body-md"
          />
        </label>

        <footer className="flex items-center justify-end gap-gutter-sm pt-4 border-t border-light-outline-variant/40">
          <Button variant="secondary" onClick={onClose}>
            Cancelar
          </Button>
          <Button variant="primary" type="submit" disabled={loading || parsing}>
            {loading ? "Registrando..." : "Registrar nota"}
          </Button>
        </footer>
      </form>
    </Modal>
  );
}
