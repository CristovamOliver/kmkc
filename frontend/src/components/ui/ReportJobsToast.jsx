import { useReportJobs } from "../../store/ReportJobsContext";
import { formatFileSize } from "../../utils/formatters";

export function ReportJobsToast() {
  const { jobs, downloadingIds, downloadJob, dismissJob } = useReportJobs();

  if (!jobs || jobs.length === 0) return null;

  return (
    <aside
      aria-label="Relatórios em processamento"
      className="fixed bottom-4 right-4 z-40 w-[calc(100vw-2rem)] max-w-sm flex flex-col gap-2.5 pointer-events-none"
    >
      {jobs.map((job) => {
        const isPending = job.status === "PENDING";
        const isProcessing = job.status === "PROCESSING";
        const isCompleted = job.status === "COMPLETED";
        const isFailed = job.status === "FAILED";
        const isDownloading = Boolean(downloadingIds[job.id]);

        return (
          <div
            key={job.id}
            role="status"
            aria-live="polite"
            className="pointer-events-auto rounded-lg bg-light-surface-container-lowest/95 backdrop-blur-2xl border border-light-surface-bright shadow-xl p-3.5 flex flex-col gap-2 text-light-on-surface"
          >
            <div className="flex items-start justify-between gap-2.5">
              <div className="flex items-start gap-2.5 min-w-0">
                <span
                  className={`inline-flex items-center justify-center w-8 h-8 rounded-full shrink-0 mt-0.5 ${
                    isCompleted
                      ? "bg-success-container text-on-success-container"
                      : isFailed
                        ? "bg-light-error-container text-light-on-error-container"
                        : "bg-light-primary-container/15 text-light-primary"
                  }`}
                >
                  <span
                    className={`material-symbols-outlined text-[18px] ${
                      isPending || isProcessing ? "animate-spin" : ""
                    }`}
                    aria-hidden="true"
                  >
                    {isCompleted
                      ? "check_circle"
                      : isFailed
                        ? "error"
                        : "progress_activity"}
                  </span>
                </span>

                <div className="min-w-0">
                  <p className="font-label text-label-md text-light-on-surface truncate">
                    {job.title}
                  </p>
                  <p className="font-body text-body-sm text-light-on-surface-variant">
                    {isPending
                      ? "Na fila de processamento..."
                      : isProcessing
                        ? `Gerando ${job.export_format} em segundo plano...`
                        : isCompleted
                          ? `${job.export_format} pronto (${job.total_invoices} ${
                              job.total_invoices === 1 ? "nota" : "notas"
                            }${job.file_size_bytes ? ` · ${formatFileSize(job.file_size_bytes)}` : ""})`
                          : job.error_message || "Falha ao gerar relatório."}
                  </p>
                </div>
              </div>

              {isFailed ? (
                <button
                  type="button"
                  onClick={() => dismissJob(job.id)}
                  aria-label={`Fechar aviso de ${job.title}`}
                  className="inline-flex items-center justify-center w-6 h-6 rounded-full text-light-on-surface-variant hover:bg-light-surface-container-low shrink-0"
                >
                  <span className="material-symbols-outlined text-[16px]" aria-hidden="true">
                    close
                  </span>
                </button>
              ) : null}
            </div>

            {isPending || isProcessing ? (
              <p className="font-body text-[11px] text-light-on-surface-variant/85 pl-10">
                Você pode continuar usando o portal normalmente. Assim que concluir, o botão de
                download ficará disponível aqui.
              </p>
            ) : null}

            {job.downloadError ? (
              <p className="font-body text-[11px] text-light-error pl-10">{job.downloadError}</p>
            ) : null}

            {isCompleted ? (
              <div className="flex items-center justify-end gap-2 pt-1 border-t border-light-outline-variant/30">
                <button
                  type="button"
                  disabled={isDownloading}
                  onClick={() => downloadJob(job)}
                  className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded bg-light-primary text-light-on-primary font-label text-label-sm hover:bg-light-primary-container transition-colors disabled:opacity-60"
                >
                  <span className="material-symbols-outlined text-[16px]" aria-hidden="true">
                    download
                  </span>
                  {isDownloading ? "Baixando..." : "Baixar arquivo"}
                </button>
              </div>
            ) : null}
          </div>
        );
      })}
    </aside>
  );
}
