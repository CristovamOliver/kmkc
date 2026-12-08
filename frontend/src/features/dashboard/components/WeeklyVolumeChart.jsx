import { GlassCard } from "../../../components/ui/GlassCard";

export function WeeklyVolumeChart({ data = [] }) {
  const maxVal = Math.max(
    1,
    ...data.flatMap((d) => [Number(d.inbound_count || 0), Number(d.outbound_count || 0)])
  );

  return (
    <GlassCard className="lg:col-span-8 p-gutter-lg flex flex-col justify-between gap-gutter-md">
      <header className="flex flex-wrap items-center justify-between gap-gutter-sm">
        <div className="flex items-center gap-gutter-sm">
          <span className="material-symbols-outlined text-[20px] text-light-primary" aria-hidden="true">
            bar_chart
          </span>
          <h2 className="font-headline text-title-lg text-light-on-surface">
            Volume Semanal de Notas
          </h2>
        </div>
        <div className="flex items-center gap-gutter-md">
          <span className="inline-flex items-center gap-gutter-xs font-label text-label-md text-light-on-surface-variant">
            <span className="w-2.5 h-2.5 rounded-full bg-light-primary-container inline-block" />
            Entradas
          </span>
          <span className="inline-flex items-center gap-gutter-xs font-label text-label-md text-light-on-surface-variant">
            <span className="w-2.5 h-2.5 rounded-full bg-light-secondary inline-block" />
            Saídas
          </span>
        </div>
      </header>

      <div className="grid grid-cols-7 gap-gutter-sm sm:gap-gutter-md items-end h-52 pt-gutter-md border-b border-light-outline-variant/40 pb-2">
        {data.map((bucket) => {
          const inHeight = Math.max(4, Math.round((bucket.inbound_count / maxVal) * 124));
          const outHeight = Math.max(4, Math.round((bucket.outbound_count / maxVal) * 124));
          return (
            <div key={bucket.date} className="flex flex-col items-center gap-gutter-xs h-full justify-end">
              <div className="flex items-end gap-1.5 h-40">
                <div className="flex flex-col items-center gap-1">
                  {bucket.inbound_count > 0 ? (
                    <span className="font-mono text-[11px] leading-none text-light-on-surface-variant tabular-nums">
                      {bucket.inbound_count}
                    </span>
                  ) : null}
                  <div
                    className="w-3.5 sm:w-5 rounded-t bg-light-primary-container transition-all"
                    style={{ height: `${bucket.inbound_count === 0 ? 4 : inHeight}px` }}
                    title={`Entradas: ${bucket.inbound_count}`}
                  />
                </div>
                <div className="flex flex-col items-center gap-1">
                  {bucket.outbound_count > 0 ? (
                    <span className="font-mono text-[11px] leading-none text-light-on-surface-variant tabular-nums">
                      {bucket.outbound_count}
                    </span>
                  ) : null}
                  <div
                    className="w-3.5 sm:w-5 rounded-t bg-light-secondary transition-all"
                    style={{ height: `${bucket.outbound_count === 0 ? 4 : outHeight}px` }}
                    title={`Saídas: ${bucket.outbound_count}`}
                  />
                </div>
              </div>
              <span className="font-label text-label-md text-light-on-surface-variant">
                {bucket.day_label}
              </span>
            </div>
          );
        })}
      </div>
    </GlassCard>
  );
}
