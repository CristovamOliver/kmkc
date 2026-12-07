import { useEffect } from "react";

export function Modal({ open, onClose, title, subtitle, maxWidth = "max-w-xl", children }) {
  useEffect(() => {
    if (!open) return undefined;
    const onKeyDown = (e) => {
      if (e.key === "Escape") onClose();
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [open, onClose]);

  if (!open) return null;

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center p-gutter-md bg-black/35 backdrop-blur-sm"
      role="dialog"
      aria-modal="true"
    >
      <div
        className={`w-full ${maxWidth} rounded-lg bg-light-surface-container-lowest/95 backdrop-blur-2xl border border-light-surface-bright shadow-xl text-light-on-surface max-h-[90vh] flex flex-col overflow-hidden`}
      >
        <header className="flex items-start justify-between gap-gutter-md px-6 py-5 border-b border-light-outline-variant/40 shrink-0">
          <div>
            <h2 className="font-headline text-title-lg text-light-on-surface">{title}</h2>
            {subtitle ? (
              <p className="font-body text-body-sm text-light-on-surface-variant mt-0.5">
                {subtitle}
              </p>
            ) : null}
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label="Fechar janela"
            className="inline-flex items-center justify-center w-8 h-8 rounded-full text-light-on-surface-variant hover:bg-light-surface-container-low"
          >
            <span className="material-symbols-outlined text-[20px]" aria-hidden="true">
              close
            </span>
          </button>
        </header>
        <div className="overflow-y-auto">{children}</div>
      </div>
    </div>
  );
}
