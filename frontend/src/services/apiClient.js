import axios from "axios";
import { env } from "../config/env";
import { loadingTracker } from "../store/loadingTracker";

const STORAGE_KEYS = {
  ACCESS_TOKEN: "kmkc_access_token",
  REFRESH_TOKEN: "kmkc_refresh_token",
  REMEMBER_ME: "kmkc_remember_me",
};

export function getStoredTokens() {
  const remember = localStorage.getItem(STORAGE_KEYS.REMEMBER_ME) === "true";
  const storage = remember ? localStorage : sessionStorage;
  return {
    accessToken:
      storage.getItem(STORAGE_KEYS.ACCESS_TOKEN) ||
      localStorage.getItem(STORAGE_KEYS.ACCESS_TOKEN) ||
      sessionStorage.getItem(STORAGE_KEYS.ACCESS_TOKEN),
    refreshToken:
      storage.getItem(STORAGE_KEYS.REFRESH_TOKEN) ||
      localStorage.getItem(STORAGE_KEYS.REFRESH_TOKEN) ||
      sessionStorage.getItem(STORAGE_KEYS.REFRESH_TOKEN),
    rememberMe: remember,
  };
}

export function setStoredTokens({ accessToken, refreshToken, rememberMe }) {
  localStorage.removeItem(STORAGE_KEYS.ACCESS_TOKEN);
  localStorage.removeItem(STORAGE_KEYS.REFRESH_TOKEN);
  sessionStorage.removeItem(STORAGE_KEYS.ACCESS_TOKEN);
  sessionStorage.removeItem(STORAGE_KEYS.REFRESH_TOKEN);

  if (typeof rememberMe === "boolean") {
    localStorage.setItem(STORAGE_KEYS.REMEMBER_ME, String(rememberMe));
  }
  const useLocal = localStorage.getItem(STORAGE_KEYS.REMEMBER_ME) === "true";
  const target = useLocal ? localStorage : sessionStorage;
  if (accessToken) target.setItem(STORAGE_KEYS.ACCESS_TOKEN, accessToken);
  if (refreshToken) target.setItem(STORAGE_KEYS.REFRESH_TOKEN, refreshToken);
}

export function clearStoredTokens() {
  localStorage.removeItem(STORAGE_KEYS.ACCESS_TOKEN);
  localStorage.removeItem(STORAGE_KEYS.REFRESH_TOKEN);
  localStorage.removeItem(STORAGE_KEYS.REMEMBER_ME);
  sessionStorage.removeItem(STORAGE_KEYS.ACCESS_TOKEN);
  sessionStorage.removeItem(STORAGE_KEYS.REFRESH_TOKEN);
}

export function extractErrorMessage(error) {
  const apiMsg = error?.response?.data?.error?.message;
  if (apiMsg) return apiMsg;
  if (error?.response?.status === 413) return "O arquivo excede o tamanho máximo permitido.";
  if (error?.code === "ECONNABORTED") return "A requisição demorou mais que o esperado. Tente novamente.";
  if (error?.message === "Network Error") return "Não foi possível conectar ao servidor.";
  if (error?.message && !/^Request failed with status code \d+$/i.test(error.message)) {
    return error.message;
  }
  return "Erro inesperado ao processar solicitação.";
}

const apiClient = axios.create({
  baseURL: env.apiBaseUrl,
  timeout: 30000,
});

let nextTaskSeq = 0;

function classifyRequest(config) {
  if (config._skipLoadingOverlay) {
    return null;
  }
  const url = config.url || "";
  const method = (config.method || "get").toLowerCase();

  if (method === "get" && url === "/notifications") {
    return null;
  }
  if (url.includes("/invoices/parse-preview")) {
    return { kind: "upload", label: "Analisando documento fiscal (PDF/XML)..." };
  }
  if (method === "post" && url === "/invoices/batch") {
    return { kind: "upload", label: "Importando lote de documentos fiscais..." };
  }
  if (method === "post" && (url === "/invoices" || /\/invoices\/[^/]+\/files/.test(url))) {
    return { kind: "upload", label: "Importando documento fiscal..." };
  }
  if (method === "post" && url.includes("/reports/export")) {
    return { kind: "generation", label: "Gerando pacote contábil..." };
  }
  if (url.includes("/download")) {
    return { kind: "download", label: "Baixando arquivo..." };
  }
  return { kind: "request", label: "Carregando dados..." };
}

apiClient.interceptors.request.use((config) => {
  const { accessToken } = getStoredTokens();
  if (accessToken) {
    config.headers.Authorization = `Bearer ${accessToken}`;
  }

  if (!config._loadingTaskId) {
    const meta = classifyRequest(config);
    if (meta) {
      const taskId = `api-${++nextTaskSeq}`;
      config._loadingTaskId = taskId;
      loadingTracker.startTask(taskId, meta);

      if (meta.kind === "upload") {
        const prevUpload = config.onUploadProgress;
        config.onUploadProgress = (evt) => {
          if (evt.total) {
            const pct = Math.round((evt.loaded * 100) / evt.total);
            loadingTracker.updateTask(taskId, {
              progress: pct,
              label:
                pct < 100
                  ? `${meta.label} (${pct}%)`
                  : "Processando arquivo no servidor...",
            });
          }
          prevUpload?.(evt);
        };
      }

      if (meta.kind === "download") {
        const prevDownload = config.onDownloadProgress;
        config.onDownloadProgress = (evt) => {
          if (evt.total) {
            const pct = Math.round((evt.loaded * 100) / evt.total);
            loadingTracker.updateTask(taskId, { progress: pct });
          }
          prevDownload?.(evt);
        };
      }
    }
  }
  return config;
});

let refreshPromise = null;

apiClient.interceptors.response.use(
  (response) => {
    if (response.config?._loadingTaskId) {
      loadingTracker.finishTask(response.config._loadingTaskId);
    }
    return response;
  },
  async (error) => {
    const originalRequest = error.config;
    if (
      error?.response?.status === 401 &&
      !originalRequest?._retry &&
      !originalRequest?.url?.includes("/auth/login") &&
      !originalRequest?.url?.includes("/auth/refresh") &&
      !originalRequest?.url?.includes("/auth/logout")
    ) {
      const { refreshToken } = getStoredTokens();
      if (!refreshToken) {
        if (originalRequest?._loadingTaskId) {
          loadingTracker.finishTask(originalRequest._loadingTaskId);
        }
        clearStoredTokens();
        window.dispatchEvent(new Event("kmkc:unauthorized"));
        return Promise.reject(error);
      }

      originalRequest._retry = true;
      try {
        if (!refreshPromise) {
          refreshPromise = axios
            .post(`${env.apiBaseUrl}/auth/refresh`, { refresh_token: refreshToken })
            .then((res) => {
              setStoredTokens({
                accessToken: res.data.access_token,
                refreshToken: res.data.refresh_token,
              });
              return res.data.access_token;
            })
            .finally(() => {
              refreshPromise = null;
            });
        }
        const newAccessToken = await refreshPromise;
        originalRequest.headers.Authorization = `Bearer ${newAccessToken}`;
        return apiClient(originalRequest);
      } catch (refreshError) {
        if (originalRequest?._loadingTaskId) {
          loadingTracker.finishTask(originalRequest._loadingTaskId);
        }
        clearStoredTokens();
        window.dispatchEvent(new Event("kmkc:unauthorized"));
        return Promise.reject(refreshError);
      }
    }
    if (originalRequest?._loadingTaskId) {
      loadingTracker.finishTask(originalRequest._loadingTaskId);
    }
    return Promise.reject(error);
  }
);

export default apiClient;
