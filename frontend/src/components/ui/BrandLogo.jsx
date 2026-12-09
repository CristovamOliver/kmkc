import kmkcLogo from "../../assets/kmkc-logo.png";

export function BrandLogo({ compact = false, mini = false }) {
  const sizeClass = mini ? "w-10 h-auto" : compact ? "w-32 h-auto" : "w-56 h-auto";

  return (
    <div className="inline-flex items-center justify-center select-none shrink-0">
      <img
        src={kmkcLogo}
        alt="KMKC Transportes & Turismo"
        className={`object-contain ${sizeClass}`}
      />
    </div>
  );
}
