const listeners = new Set();

const tasks = new Map();
let batchTotal = 0;
let batchCompleted = 0;
let batchStartedAt = null;
let finishingTimer = null;
let isFinishing = false;

function buildSnapshot() {
  const activeList = Array.from(tasks.values());
  const hasOverlayTask = activeList.some(
    (t) => t.kind === "upload" || t.kind === "generation" || t.kind === "download"
  );

  // Pick the highest-priority task label for display
  const priorityOrder = { upload: 0, generation: 1, download: 2, route: 3, request: 4 };
  const primaryTask = [...activeList].sort(
    (a, b) => (priorityOrder[a.kind] ?? 9) - (priorityOrder[b.kind] ?? 9)
  )[0];

  let percent = null;
  if (isFinishing && activeList.length === 0) {
    percent = 100;
  } else if (primaryTask && typeof primaryTask.progress === "number") {
    percent = Math.min(100, Math.max(0, Math.round(primaryTask.progress)));
  } else if (batchTotal > 0 && batchCompleted > 0) {
    percent = Math.min(95, Math.round((batchCompleted / batchTotal) * 100));
  }

  return {
    activeCount: activeList.length,
    isActive: activeList.length > 0 || isFinishing,
    showOverlay: hasOverlayTask,
    isFinishing,
    label: primaryTask?.label || (isFinishing ? "Concluído" : "Carregando..."),
    kind: primaryTask?.kind || "request",
    percent,
    batchStartedAt,
    batchCompleted,
    batchTotal,
  };
}

let cachedSnapshot = buildSnapshot();

function emit() {
  cachedSnapshot = buildSnapshot();
  listeners.forEach((fn) => fn());
}

export const loadingTracker = {
  subscribe(listener) {
    listeners.add(listener);
    return () => listeners.delete(listener);
  },

  getSnapshot() {
    return cachedSnapshot;
  },

  startTask(id, { kind = "request", label = "Carregando...", progress = null } = {}) {
    if (finishingTimer) {
      clearTimeout(finishingTimer);
      finishingTimer = null;
    }
    isFinishing = false;

    if (tasks.size === 0 && batchTotal === 0) {
      batchStartedAt = performance.now();
    }
    if (!tasks.has(id)) {
      batchTotal += 1;
    }
    tasks.set(id, {
      id,
      kind,
      label,
      progress,
      startedAt: performance.now(),
    });
    emit();
  },

  updateTask(id, { progress, label } = {}) {
    const current = tasks.get(id);
    if (!current) return;
    tasks.set(id, {
      ...current,
      progress: progress !== undefined ? progress : current.progress,
      label: label !== undefined ? label : current.label,
    });
    emit();
  },

  finishTask(id) {
    if (!tasks.has(id)) return;
    tasks.delete(id);
    batchCompleted += 1;

    if (tasks.size === 0) {
      isFinishing = true;
      emit();
      finishingTimer = setTimeout(() => {
        isFinishing = false;
        batchTotal = 0;
        batchCompleted = 0;
        batchStartedAt = null;
        finishingTimer = null;
        emit();
      }, 180);
    } else {
      emit();
    }
  },
};
