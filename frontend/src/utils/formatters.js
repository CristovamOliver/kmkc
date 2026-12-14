export function normalizeAmount(value) {
  const raw = String(value ?? "").trim();
  if (!raw) return "";
  if (raw.includes(",") && raw.includes(".")) {
    return raw.replace(/\./g, "").replace(",", ".");
  }
  return raw.replace(",", ".");
}

export function formatCurrencyBRL(value) {
  const num = Number(value || 0);
  return new Intl.NumberFormat("pt-BR", {
    style: "currency",
    currency: "BRL",
  }).format(num);
}

export const DEFAULT_RECEIVABLE_PERCENTAGE = 5;

export function parsePercentageInput(value) {
  const raw = String(value ?? "")
    .trim()
    .replace(/%/g, "")
    .replace(",", ".");
  if (!raw) return null;
  const num = Number(raw);
  if (Number.isNaN(num) || !Number.isFinite(num) || num < 0 || num > 100) return null;
  return Math.round(num * 100) / 100;
}

export function formatPercentageInput(value) {
  const parsed = parsePercentageInput(value);
  const num = parsed === null ? DEFAULT_RECEIVABLE_PERCENTAGE : parsed;
  if (Number.isInteger(num)) return String(num);
  return String(num).replace(".", ",");
}

export function formatPercentageBR(value) {
  return `${formatPercentageInput(value)}%`;
}

export function calculateReceivableAmount(totalAmount, percentage = DEFAULT_RECEIVABLE_PERCENTAGE) {
  const num = Number(totalAmount || 0);
  const pct = parsePercentageInput(percentage);
  if (Number.isNaN(num) || pct === null) return 0;
  return Math.round(num * (pct / 100) * 100) / 100;
}

export function formatDateBR(isoString) {
  if (!isoString) return "—";
  const d = new Date(isoString);
  if (Number.isNaN(d.getTime())) return "—";
  return d.toLocaleDateString("pt-BR");
}

export function formatDateTimeBR(isoString) {
  if (!isoString) return "—";
  const d = new Date(isoString);
  if (Number.isNaN(d.getTime())) return "—";
  return d.toLocaleString("pt-BR", {
    day: "2-digit",
    month: "2-digit",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
}

const SYNTHETIC_FOREIGN_DOC_RE = /^EX[0-9A-F]{12}$/i;

export function isSyntheticDocument(doc) {
  return Boolean(doc && SYNTHETIC_FOREIGN_DOC_RE.test(String(doc).trim()));
}

export function formatDocument(doc) {
  if (!doc || isSyntheticDocument(doc)) return "—";
  const digits = String(doc).replace(/\D/g, "");
  if (digits.length === 14) {
    return digits.replace(/^(\d{2})(\d{3})(\d{3})(\d{4})(\d{2})$/, "$1.$2.$3/$4-$5");
  }
  if (digits.length === 11) {
    return digits.replace(/^(\d{3})(\d{3})(\d{3})(\d{2})$/, "$1.$2.$3-$4");
  }
  return doc;
}

export function formatAccessKey(key) {
  if (!key) return "Não informada";
  const digits = String(key).replace(/\D/g, "");
  return digits.replace(/(.{4})/g, "$1 ").trim();
}

export function getInitials(fullName) {
  if (!fullName) return "KM";
  const parts = fullName.trim().split(/\s+/);
  if (parts.length === 1) return parts[0].slice(0, 2).toUpperCase();
  return `${parts[0][0]}${parts[parts.length - 1][0]}`.toUpperCase();
}

function formatCompetenceLabel(monthDateStr) {
  if (!monthDateStr) return "—";
  const [year, month] = monthDateStr.split("-");
  const months = [
    "Janeiro",
    "Fevereiro",
    "Março",
    "Abril",
    "Maio",
    "Junho",
    "Julho",
    "Agosto",
    "Setembro",
    "Outubro",
    "Novembro",
    "Dezembro",
  ];
  const idx = Number(month) - 1;
  return `${months[idx] || month} ${year}`;
}

export const PERIOD_PRESET_OPTIONS = [
  { value: "LAST_7_DAYS", label: "Últimos 7 dias" },
  { value: "LAST_14_DAYS", label: "Últimos 14 dias" },
];

export function isPeriodPreset(value) {
  return value === "LAST_7_DAYS" || value === "LAST_14_DAYS";
}

export function stripAccents(value) {
  return String(value ?? "")
    .normalize("NFD")
    .replace(/[\u0300-\u036f]/g, "");
}

export function sanitizeFilenameSlug(value, fallback = "relatorio") {
  return (
    stripAccents(value)
      .replace(/[^a-zA-Z0-9_-]+/g, "_")
      .replace(/^_+|_+$/g, "")
      .slice(0, 80) || fallback
  );
}

export function formatPeriodLabel(value) {
  if (!value) return "Todo o período";
  const preset = PERIOD_PRESET_OPTIONS.find((opt) => opt.value === value);
  if (preset) return preset.label;
  return formatCompetenceLabel(value);
}

export function buildPeriodQueryParams(value, { includeAllPeriodsFlag = false } = {}) {
  if (!value) {
    return includeAllPeriodsFlag
      ? { competence_month: undefined, period_preset: undefined, all_periods: true }
      : { competence_month: undefined, period_preset: undefined };
  }
  if (isPeriodPreset(value)) {
    return { competence_month: undefined, period_preset: value };
  }
  return { competence_month: value, period_preset: undefined };
}

export function buildCompetenceOptions(count = 12) {
  const options = [];
  const now = new Date();
  for (let i = 0; i < count; i += 1) {
    const d = new Date(now.getFullYear(), now.getMonth() - i, 1);
    const value = `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-01`;
    options.push({
      value,
      label: formatCompetenceLabel(value),
    });
  }
  return options;
}

export function formatFileSize(bytes) {
  if (bytes === null || bytes === undefined || Number.isNaN(Number(bytes))) return "—";
  const value = Number(bytes);
  if (value < 1024) return `${value} B`;
  if (value < 1024 * 1024) return `${(value / 1024).toFixed(1).replace(".", ",")} KB`;
  return `${(value / (1024 * 1024)).toFixed(2).replace(".", ",")} MB`;
}

export function triggerBlobDownload(blob, filename) {
  const url = window.URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  a.remove();
  window.URL.revokeObjectURL(url);
}
