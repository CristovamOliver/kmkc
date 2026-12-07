export function GlassCard({ children, className = "", ...props }) {
  return (
    <article
      className={`rounded-md bg-light-surface-container-lowest/75 backdrop-blur-xl border border-light-surface-bright shadow-sm ${className}`}
      {...props}
    >
      {children}
    </article>
  );
}
