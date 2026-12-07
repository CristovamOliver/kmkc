export function Button({
  variant = "primary",
  icon,
  children,
  className = "",
  type = "button",
  ...props
}) {
  const variants = {
    primary:
      "bg-light-primary text-light-on-primary shadow-sm hover:bg-light-primary-container focus-visible:ring-light-primary",
    secondary:
      "bg-light-surface-container-lowest/85 border border-light-outline-variant/60 text-light-on-surface hover:bg-light-surface-container-low focus-visible:ring-light-primary",
    danger:
      "bg-light-secondary text-light-on-secondary shadow-sm hover:opacity-90 focus-visible:ring-light-secondary",
  };

  return (
    <button
      type={type}
      className={`inline-flex items-center justify-center gap-gutter-sm px-4 py-2.5 rounded font-label text-label-lg transition-colors duration-state-change focus-visible:outline-none focus-visible:ring-2 disabled:opacity-50 disabled:cursor-not-allowed ${variants[variant]} ${className}`}
      {...props}
    >
      {icon ? (
        <span className="material-symbols-outlined text-[18px]" aria-hidden="true">
          {icon}
        </span>
      ) : null}
      {children}
    </button>
  );
}
