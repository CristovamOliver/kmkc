import { useEffect, useState, useSyncExternalStore } from "react";
import { loadingTracker } from "../../store/loadingTracker";

function formatElapsed(ms) {
  const seconds = Math.max(0, ms) / 1000;
  return `${seconds.toFixed(1).replace(".", ",")}s`;
}

export function PageProgressOverlay() {
  const snapshot = useSyncExternalStore(
    loadingTracker.subscribe,
    loadingTracker.getSnapshot,
    loadingTracker.getSnapshot
  );

  const [elapsedMs, setElapsedMs] = useState(0);

  useEffect(() => {
    if (!snapshot.isActive || !snapshot.batchStartedAt) {
      setElapsedMs(0);
      return undefined;
    }
    setElapsedMs(performance.now() - snapshot.batchStartedAt);
    const interval = setInterval(() => {
      if (snapshot.batchStartedAt) {
        setElapsedMs(performance.now() - snapshot.batchStartedAt);
      }
    }, 100);
    return () => clearInterval(interval);
  }, [snapshot.isActive, snapshot.batchStartedAt]);

  if (!snapshot.isActive) return null;

  const hasDeterminatePercent = typeof snapshot.percent === "number";
  const barWidth = hasDeterminatePercent ? `${snapshot.percent}%` : "45%";

  return (
    <>
      {/* Barra de progresso superior discreta para troca de páginas e requisições */}
      <div
        aria-hidden="true"
        className="fixed top-0 inset-x-0 z-[60] h-1 bg-light-surface-container/60 overflow-hidden pointer-events-none"
      >
        <div
          className={`h-full bg-light-primary transition-[width] duration-150 ease-out ${
            hasDeterminatePercent ? "" : "animate-pulse"
          }`}
          style={{ width: barWidth }}
        />
      </div>

      {/* Card de progresso focado para importação, geração e download de arquivos */}
      {snapshot.showOverlay ? (
        <div
          role="status"
          aria-live="polite"
          aria-busy={!snapshot.isFinishing}
          className="fixed inset-0 z-[55] flex items-center justify-center p-gutter-md bg-light-background/45 backdrop-blur-sm"
        >
          <div className="w-full max-w-md rounded-lg bg-light-surface-container-lowest/95 backdrop-blur-2xl border border-light-surface-bright shadow-xl p-5 flex flex-col gap-3">
            <div className="flex items-center justify-between gap-3">
              <span className="font-title text-title-md text-light-on-surface">
                {snapshot.label}
              </span>
              <div className="flex items-center gap-2 shrink-0">
                {hasDeterminatePercent ? (
                  <span className="font-mono text-label-md font-semibold text-light-primary tabular-nums">
                    {snapshot.percent}%
                  </span>
                ) : null}
                <span className="font-mono text-mono-sm text-light-on-surface-variant tabular-nums">
                  {formatElapsed(elapsedMs)}
                </span>
              </div>
            </div>

            <div
              role="progressbar"
              aria-label={snapshot.label}
              aria-valuemin={0}
              aria-valuemax={100}
              aria-valuenow={hasDeterminatePercent ? snapshot.percent : undefined}
              className="w-full h-2.5 rounded-full bg-light-surface-container overflow-hidden"
            >
              <div
                className={`h-full rounded-full bg-light-primary transition-[width] duration-150 ease-out ${
                  hasDeterminatePercent ? "" : "animate-pulse"
                }`}
                style={{ width: barWidth }}
              />
            </div>

            <span className="text-body-sm text-light-on-surface-variant">
              {snapshot.batchTotal > 1
                ? `Etapas concluídas: ${snapshot.batchCompleted} de ${snapshot.batchTotal}`
                : "Aguarde a conclusão da operação."}
            </span>
          </div>
        </div>
      ) : null}
    </>
  );
}
