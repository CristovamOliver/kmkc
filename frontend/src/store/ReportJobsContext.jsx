import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState } from "react";
import { extractErrorMessage } from "../services/apiClient";
import { reportsService } from "../services/reportsService";
import { triggerBlobDownload } from "../utils/formatters";
import { useAuth } from "./AuthContext";

const ReportJobsContext = createContext(null);

const POLL_INTERVAL_MS = 1500;
const MAX_TRACKED_JOBS = 6;

function storageKeyForUser(userId) {
  return `kmkc_report_jobs_${userId}`;
}

function buildDownloadFilename(job) {
  const ext = (job.export_format || "zip").toLowerCase();
  const baseName = (job.title || "pacote_contabil")
    .toLowerCase()
    .normalize("NFD")
    .replace(/[\u0300-\u036f]/g, "")
    .replace(/[^a-z0-9_-]+/g, "_")
    .replace(/^_+|_+$/g, "")
    .slice(0, 80) || "pacote_contabil";
  return `${baseName}.${ext}`;
}

export function ReportJobsProvider({ children }) {
  const { user } = useAuth();
  const [jobs, setJobs] = useState([]);
  const [downloadingIds, setDownloadingIds] = useState({});
  const jobsRef = useRef([]);

  useEffect(() => {
    jobsRef.current = jobs;
  }, [jobs]);

  // Restore tracked jobs per authenticated user across page refreshes
  useEffect(() => {
    if (!user?.id) {
      setJobs([]);
      return;
    }
    try {
      const raw = sessionStorage.getItem(storageKeyForUser(user.id));
      if (!raw) {
        setJobs([]);
        return;
      }
      const parsed = JSON.parse(raw);
      if (Array.isArray(parsed)) {
        setJobs(parsed.slice(0, MAX_TRACKED_JOBS));
      }
    } catch {
      setJobs([]);
    }
  }, [user?.id]);

  // Persist tracked jobs to sessionStorage
  useEffect(() => {
    if (!user?.id) return;
    try {
      sessionStorage.setItem(storageKeyForUser(user.id), JSON.stringify(jobs));
    } catch {
      // Ignore storage quota errors
    }
  }, [jobs, user?.id]);

  const downloadJob = useCallback(async (job) => {
    if (!job?.id) return;
    setDownloadingIds((prev) => ({ ...prev, [job.id]: true }));
    try {
      const res = await reportsService.downloadReport(job.id, { skipOverlay: true });
      triggerBlobDownload(res.data, buildDownloadFilename(job));
      setJobs((prev) => prev.filter((item) => item.id !== job.id));
    } catch (err) {
      const msg = extractErrorMessage(err);
      setJobs((prev) =>
        prev.map((item) => (item.id === job.id ? { ...item, downloadError: msg } : item))
      );
    } finally {
      setDownloadingIds((prev) => {
        const next = { ...prev };
        delete next[job.id];
        return next;
      });
    }
  }, []);

  const enqueueReportJob = useCallback(async (payload) => {
    const queued = await reportsService.generateExport(payload, { skipOverlay: true });
    setJobs((prev) => [queued, ...prev.filter((item) => item.id !== queued.id)].slice(0, MAX_TRACKED_JOBS));
    return queued;
  }, []);

  const dismissJob = useCallback((jobId) => {
    setJobs((prev) => prev.filter((item) => item.id !== jobId));
  }, []);

  const hasActiveJobs = jobs.some(
    (job) => job.status === "PENDING" || job.status === "PROCESSING"
  );

  // Silent background polling while any job is PENDING or PROCESSING
  useEffect(() => {
    if (!user?.id || !hasActiveJobs) return undefined;

    let cancelled = false;
    let inFlight = false;

    const pollOnce = async () => {
      if (cancelled || inFlight) return;
      const pendingJobs = jobsRef.current.filter(
        (job) => job.status === "PENDING" || job.status === "PROCESSING"
      );
      if (pendingJobs.length === 0) return;

      inFlight = true;
      try {
        const updates = await Promise.all(
          pendingJobs.map(async (job) => {
            try {
              const latest = await reportsService.getReportStatus(job.id, { skipOverlay: true });
              return { id: job.id, latest };
            } catch (err) {
              if (err?.response?.status === 404) {
                return { id: job.id, removed: true };
              }
              return null;
            }
          })
        );
        if (cancelled) return;

        const updateMap = new Map(updates.filter(Boolean).map((u) => [u.id, u]));
        let hasTerminalTransition = false;

        jobsRef.current.forEach((item) => {
          const entry = updateMap.get(item.id);
          if (!entry?.latest) return;
          const nextJob = { ...item, ...entry.latest };
          if (
            (item.status === "PENDING" || item.status === "PROCESSING") &&
            (nextJob.status === "COMPLETED" || nextJob.status === "FAILED")
          ) {
            hasTerminalTransition = true;
          }
        });

        setJobs((prev) =>
          prev
            .filter((item) => !updateMap.get(item.id)?.removed)
            .map((item) => {
              const entry = updateMap.get(item.id);
              if (!entry?.latest) return item;
              return { ...item, ...entry.latest };
            })
        );

        if (hasTerminalTransition) {
          window.dispatchEvent(new CustomEvent("kmkc:notifications-refresh"));
        }
      } finally {
        inFlight = false;
      }
    };

    const timer = window.setInterval(pollOnce, POLL_INTERVAL_MS);
    // Run an immediate check shortly after mount/enqueue
    const initialTimer = window.setTimeout(pollOnce, 600);

    return () => {
      cancelled = true;
      window.clearInterval(timer);
      window.clearTimeout(initialTimer);
    };
  }, [user?.id, hasActiveJobs]);

  const value = useMemo(
    () => ({
      jobs,
      downloadingIds,
      hasActiveJobs,
      enqueueReportJob,
      downloadJob,
      dismissJob,
    }),
    [jobs, downloadingIds, hasActiveJobs, enqueueReportJob, downloadJob, dismissJob]
  );

  return <ReportJobsContext.Provider value={value}>{children}</ReportJobsContext.Provider>;
}

export function useReportJobs() {
  const ctx = useContext(ReportJobsContext);
  if (!ctx) throw new Error("useReportJobs deve ser utilizado dentro de ReportJobsProvider");
  return ctx;
}
