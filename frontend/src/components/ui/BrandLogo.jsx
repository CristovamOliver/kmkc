export function BrandLogo({ compact = false }) {
  return (
    <div className="inline-flex items-center gap-2 bg-light-surface-container-lowest rounded-sm px-2.5 py-1.5 border border-light-outline-variant/30 shadow-sm shrink-0">
      <svg
        width={compact ? "28" : "34"}
        height={compact ? "24" : "28"}
        viewBox="0 0 64 52"
        fill="none"
        xmlns="http://www.w3.org/2000/svg"
        aria-hidden="true"
      >
        <rect x="10" y="4" width="12" height="44" rx="2" fill="#B02C2C" />
        <path d="M22 25L44 6H56L31 27L56 48H43L22 29V25Z" fill="#022448" />
        <path d="M6 15C18 30 34 31 53 13L57 17C37 37 18 35 4 18L6 15Z" fill="#ADC8F5" />
      </svg>
      <div className="flex flex-col leading-none text-left">
        <span className="font-headline font-bold tracking-tight text-light-primary text-sm">
          KMKC
        </span>
        <span className="font-label text-[9px] uppercase tracking-wider text-light-secondary font-semibold">
          Transportes
        </span>
      </div>
    </div>
  );
}
