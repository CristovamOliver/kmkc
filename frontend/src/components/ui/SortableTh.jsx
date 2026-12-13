export function SortableTh({
  label,
  sortKey,
  activeSortBy,
  activeSortDir,
  onSort,
  align = "left",
  defaultDir = "asc",
  invertIcon = false,
  ascLabel,
  descLabel,
}) {
  const isActive = activeSortBy === sortKey;
  const ariaSort = isActive
    ? activeSortDir === "asc"
      ? "ascending"
      : "descending"
    : "none";

  const justifyClass =
    align === "right"
      ? "justify-end"
      : align === "center"
        ? "justify-center"
        : "justify-start";

  const alignClass =
    align === "right"
      ? "text-right"
      : align === "center"
        ? "text-center"
        : "text-left";

  const handleClick = () => {
    if (isActive) {
      onSort(sortKey, activeSortDir === "asc" ? "desc" : "asc");
    } else {
      onSort(sortKey, defaultDir);
    }
  };

  const showUpArrow = invertIcon ? activeSortDir === "desc" : activeSortDir === "asc";
  const iconName = isActive
    ? showUpArrow
      ? "arrow_upward"
      : "arrow_downward"
    : "unfold_more";

  const resolvedDescLabel = descLabel || (invertIcon ? "maior valor" : "decrescente");
  const resolvedAscLabel = ascLabel || (invertIcon ? "menor valor" : "crescente");
  const tooltip = isActive
    ? `${label} (${activeSortDir === "desc" ? resolvedDescLabel : resolvedAscLabel}) — clique para inverter`
    : `Ordenar por ${label}`;

  return (
    <th
      scope="col"
      aria-sort={ariaSort}
      className={`px-4 py-3 font-label text-label-md whitespace-nowrap select-none ${alignClass}`}
    >
      <button
        type="button"
        onClick={handleClick}
        title={tooltip}
        className={`group inline-flex items-center gap-1 ${justifyClass} w-full rounded transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-light-primary ${
          isActive
            ? "text-light-primary font-semibold"
            : "text-light-on-surface-variant hover:text-light-on-surface"
        }`}
      >
        <span>{label}</span>
        <span
          className={`material-symbols-outlined text-[16px] shrink-0 transition-opacity ${
            isActive
              ? "text-light-primary opacity-100"
              : "opacity-45 group-hover:opacity-90"
          }`}
          aria-hidden="true"
        >
          {iconName}
        </span>
      </button>
    </th>
  );
}
