import axios from "axios";
import { env } from "../config/env";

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
  if (error?.message === "Network Error") return "Não foi possível conectar ao servidor.";
  return error?.message || "Erro inesperado ao processar solicitação.";
}

const apiClient = axios.create({
  baseURL: env.apiBaseUrl,
  timeout: 30000,
});

apiClient.interceptors.request.use((config) => {
  const { accessToken } = getStoredTokens();
  if (accessToken) {
    config.headers.Authorization = `Bearer ${accessToken}`;
  }
  return config;
});

let refreshPromise = null;

apiClient.interceptors.response.use(
  (response) => response,
  async (error) => {
    const originalRequest = error.config;
    if (
      error?.response?.status === 401 &&
      !originalRequest?._retry &&
      !originalRequest?.url?.includes("/auth/login") &&
      !originalRequest?.url?.includes("/auth/refresh")
    ) {
      const { refreshToken } = getStoredTokens();
      if (!refreshToken) {
        clearStoredTokens();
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
        clearStoredTokens();
        window.dispatchEvent(new Event("kmkc:unauthorized"));
        return Promise.reject(refreshError);
      }
    }
    return Promise.reject(error);
  }
);

export default apiClient;
