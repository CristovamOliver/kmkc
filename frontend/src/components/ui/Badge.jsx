const STATUS_CONFIG = {
  PAID: {
    label: "Pago",
    icon: "check_circle",
    classes: "bg-success-container text-on-success-container",
  },
  PENDING: {
    label: "Pendente",
    icon: "schedule",
    classes: "bg-warning-container text-on-warning-container",
  },
};

export function InvoiceStatusBadge({ status }) {
  const cfg = STATUS_CONFIG[status] || STATUS_CONFIG.PENDING;
  return (
    <span
      className={`inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full font-label text-label-md ${cfg.classes}`}
    >
      <span className="material-symbols-outlined text-[14px]" aria-hidden="true">
        {cfg.icon}
      </span>
      {cfg.label}
    </span>
  );
}
