export function GlassCard({ children, className = "", ...props }) {
  return (
    <article
      className={`rounded-md bg-gradient-to-br from-[#EAEFF6]/90 via-[#E2E8F2]/85 to-[#E9E4EA]/75 dark:from-[#0E223E]/90 dark:via-[#122A4C]/85 dark:to-[#291724]/75 backdrop-blur-xl border border-[#B0C0D6]/80 dark:border-[#3A629B]/45 shadow-sm ${className}`}
      {...props}
    >
      {children}
    </article>
  );
}
