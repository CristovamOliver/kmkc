import { useEffect, useState } from "react";
import { InvoiceStatusBadge, OperationTypeBadge } from "../../../components/ui/Badge";
import { useAuth } from "../../../store/AuthContext";
import {
  DEFAULT_RECEIVABLE_PERCENTAGE,
  calculateReceivableAmount,
  formatCurrencyBRL,
  formatDateBR,
  formatDocument,
  formatPercentageBR,
  formatPercentageInput,
  parsePercentageInput,
} from "../../../utils/formatters";

function ReceivableCell({ invoice, canEdit, onUpdatePercentage }) {
  const savedPct =
    parsePercentageInput(invoice.receivable_percentage) ?? DEFAULT_RECEIVABLE_PERCENTAGE;
  const [draft, setDraft] = useState(() => formatPercentageInput(savedPct));
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    setDraft(formatPercentageInput(savedPct));
  }, [savedPct, invoice.id]);

  const parsedDraft = parsePercentageInput(draft);
  const effectivePct = parsedDraft !== null ? parsedDraft : savedPct;
  const receivableAmount = calculateReceivableAmount(invoice.total_amount, effectivePct);
  const editable = canEdit && invoice.status !== "CANCELLED" && Boolean(onUpdatePercentage);

  const commitChange = async () => {
    const parsed = parsePercentageInput(draft);
    if (parsed === null) {
      setDraft(formatPercentageInput(savedPct));
      return;
    }
    if (parsed === savedPct) {
      setDraft(formatPercentageInput(savedPct));
      return;
    }
    setSaving(true);
    try {
      await onUpdatePercentage(invoice, parsed);
    } catch {
      setDraft(formatPercentageInput(savedPct));
    } finally {
      setSaving(false);
    }
  };

  return (
    <td
      className="px-4 py-2.5 text-right whitespace-nowrap"
      title={`${formatPercentageBR(effectivePct)} sobre o valor total da nota`}
    >
      <div className="inline-flex flex-col items-end gap-0.5">
        <span className="font-mono text-mono-sm font-semibold text-light-primary tabular-nums">
          {formatCurrencyBRL(receivableAmount)}
        </span>
        {editable ? (
          <label className="inline-flex items-center gap-0.5 font-mono text-label-sm text-light-on-surface-variant">
            <input
              type="text"
              inputMode="decimal"
              disabled={saving}
              value={draft}
              onChange={(e) => setDraft(e.target.value)}
              onBlur={commitChange}
              onKeyDown={(e) => {
                if (e.key === "Enter") {
                  e.preventDefault();
                  e.currentTarget.blur();
                } else if (e.key === "Escape") {
                  e.preventDefault();
                  setDraft(formatPercentageInput(savedPct));
                  e.currentTarget.blur();
                }
              }}
              aria-label={`Porcentagem a receber da nota ${invoice.invoice_number}`}
              className="w-12 text-right font-mono text-label-sm tabular-nums rounded bg-light-surface-container-lowest/90 border border-light-outline-variant/60 px-1.5 py-0.5 text-light-on-surface hover:border-light-primary/60 focus:border-light-primary focus:ring-1 focus:ring-light-primary focus:outline-none disabled:opacity-50"
            />
            <span>%</span>
          </label>
        ) : (
          <span className="font-mono text-label-sm text-light-on-surface-variant tabular-nums">
            {formatPercentageBR(savedPct)}
          </span>
        )}
      </div>
    </td>
  );
}

export function InvoicesTable({
  invoices = [],
  loading = false,
  emptyMessage = "Nenhuma nota fiscal encontrada.",
  onEdit,
  onViewPdf,
  onUpdateReceivablePercentage,
  footer = null,
}) {
  const { hasPermission } = useAuth();
  const canEditReceivable = hasPermission("invoices:upload");

  return (
    <div className="w-full overflow-x-auto rounded-md bg-light-surface-container-lowest/75 backdrop-blur-xl border border-light-surface-bright shadow-sm">
      <table className="w-full text-left border-collapse">
        <thead className="bg-light-surface-container-low/60 border-b border-light-outline-variant/40">
          <tr>
            <th scope="col" className="px-4 py-3 text-light-on-surface-variant font-label text-label-md whitespace-nowrap">
              Nome / Razão social
            </th>
            <th scope="col" className="px-4 py-3 text-light-on-surface-variant font-label text-label-md whitespace-nowrap">
              CNPJ / CPF
            </th>
            <th scope="col" className="px-4 py-3 text-light-on-surface-variant font-label text-label-md whitespace-nowrap">
              Data de emissão
            </th>
            <th scope="col" className="px-4 py-3 text-light-on-surface-variant font-label text-label-md text-right whitespace-nowrap">
              Valor total
            </th>
            <th scope="col" className="px-4 py-3 text-light-on-surface-variant font-label text-label-md text-right whitespace-nowrap">
              Valor a receber
            </th>
            <th scope="col" className="px-4 py-3 text-light-on-surface-variant font-label text-label-md whitespace-nowrap">
              Tipo de operação
            </th>
            <th scope="col" className="px-4 py-3 text-light-on-surface-variant font-label text-label-md whitespace-nowrap">
              Status
            </th>
            <th scope="col" className="px-4 py-3 text-light-on-surface-variant font-label text-label-md text-center whitespace-nowrap">
              Ações
            </th>
          </tr>
        </thead>
        <tbody className="divide-y divide-light-outline-variant/30">
          {loading ? (
            <tr>
              <td colSpan={8} className="px-4 py-8 text-center font-body text-body-md text-light-on-surface-variant">
                Carregando notas fiscais...
              </td>
            </tr>
          ) : invoices.length === 0 ? (
            <tr>
              <td colSpan={8} className="px-4 py-8 text-center font-body text-body-md text-light-on-surface-variant">
                {emptyMessage}
              </td>
            </tr>
          ) : (
            invoices.map((inv) => {
              const party =
                inv.operation_type === "INBOUND"
                  ? inv.issuer
                  : inv.recipient || inv.issuer;
              const modelLabel = inv.fiscal_model === "NFE" ? "NF-e" : "NFS-e";
              const hasPdf = inv.files?.some((f) => f.file_type === "PDF");

              return (
                <tr key={inv.id} className="hover:bg-light-surface-container-low/50 transition-colors">
                  <td className="px-4 py-3 font-body text-body-md font-medium text-light-on-surface min-w-[200px]">
                    {party?.legal_name || "—"}
                  </td>
                  <td className="px-4 py-3 font-mono text-mono-sm text-light-on-surface-variant tabular-nums whitespace-nowrap">
                    {formatDocument(party?.document_number)}
                  </td>
                  <td className="px-4 py-3 font-body text-body-md tabular-nums whitespace-nowrap">
                    {formatDateBR(inv.issue_date)}
                  </td>
                  <td className="px-4 py-3 text-right font-mono text-mono-sm font-semibold tabular-nums whitespace-nowrap">
                    {formatCurrencyBRL(inv.total_amount)}
                  </td>
                  <ReceivableCell
                    invoice={inv}
                    canEdit={canEditReceivable}
                    onUpdatePercentage={onUpdateReceivablePercentage}
                  />
                  <td className="px-4 py-3 whitespace-nowrap">
                    <OperationTypeBadge type={inv.operation_type} />
                  </td>
                  <td className="px-4 py-3 whitespace-nowrap">
                    <InvoiceStatusBadge status={inv.status} />
                  </td>
                  <td className="px-4 py-3 text-center whitespace-nowrap">
                    <div className="inline-flex items-center justify-center gap-1.5">
                      <button
                        type="button"
                        disabled={!hasPdf}
                        onClick={() => onViewPdf?.(inv)}
                        title={
                          hasPdf
                            ? `Visualizar PDF de ${modelLabel} ${inv.invoice_number}`
                            : "Esta nota não possui arquivo PDF anexado"
                        }
                        aria-label={
                          hasPdf
                            ? `Visualizar PDF de ${modelLabel} ${inv.invoice_number}`
                            : `PDF indisponível para ${modelLabel} ${inv.invoice_number}`
                        }
                        className="inline-flex items-center justify-center w-8 h-8 rounded bg-light-surface-container-lowest border border-light-outline-variant/60 text-light-on-surface hover:bg-light-surface-container-low hover:border-light-primary/40 hover:text-light-primary transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-light-primary disabled:opacity-45 disabled:cursor-not-allowed disabled:hover:bg-light-surface-container-lowest disabled:hover:border-light-outline-variant/60 disabled:hover:text-light-on-surface"
                      >
                        <span className="material-symbols-outlined text-[18px]" aria-hidden="true">
                          visibility
                        </span>
                      </button>
                      <button
                        type="button"
                        onClick={() => onEdit?.(inv.id)}
                        title={`Editar ${modelLabel} ${inv.invoice_number}`}
                        aria-label={`Editar ${modelLabel} ${inv.invoice_number}`}
                        className="inline-flex items-center justify-center w-8 h-8 rounded bg-light-surface-container-lowest border border-light-outline-variant/60 text-light-on-surface hover:bg-light-surface-container-low hover:border-light-primary/40 hover:text-light-primary transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-light-primary"
                      >
                        <span className="material-symbols-outlined text-[18px]" aria-hidden="true">
                          edit
                        </span>
                      </button>
                    </div>
                  </td>
                </tr>
              );
            })
          )}
        </tbody>
      </table>
      {footer}
    </div>
  );
}
