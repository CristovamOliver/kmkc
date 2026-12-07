export function Pagination({ page, totalPages, total, pageSize, itemLabel, onPageChange }) {
  const start = total === 0 ? 0 : (page - 1) * pageSize + 1;
  const end = Math.min(page * pageSize, total);

  return (
    <footer className="flex flex-col sm:flex-row sm:items-center justify-between gap-gutter-sm px-4 py-3 bg-light-surface-container-low/40 border-t border-light-outline-variant/40">
      <span className="font-body text-body-sm text-light-on-surface-variant tabular-nums">
        Mostrando {start} a {end} de {total} {itemLabel}
      </span>
      <div className="inline-flex items-center gap-gutter-xs">
        <button
          type="button"
          disabled={page <= 1}
          onClick={() => onPageChange(page - 1)}
          aria-label="Página anterior"
          className="w-8 h-8 rounded bg-light-surface-container-lowest border border-light-outline-variant/60 inline-flex items-center justify-center text-light-on-surface-variant hover:text-light-on-surface disabled:opacity-40"
        >
          <span className="material-symbols-outlined text-[18px]" aria-hidden="true">
            chevron_left
          </span>
        </button>
        <span className="px-3 py-1 rounded bg-light-primary text-light-on-primary font-label text-label-md tabular-nums">
          {page} / {Math.max(totalPages, 1)}
        </span>
        <button
          type="button"
          disabled={page >= totalPages}
          onClick={() => onPageChange(page + 1)}
          aria-label="Próxima página"
          className="w-8 h-8 rounded bg-light-surface-container-lowest border border-light-outline-variant/60 inline-flex items-center justify-center text-light-on-surface-variant hover:text-light-on-surface disabled:opacity-40"
        >
          <span className="material-symbols-outlined text-[18px]" aria-hidden="true">
            chevron_right
          </span>
        </button>
      </div>
    </footer>
  );
}
