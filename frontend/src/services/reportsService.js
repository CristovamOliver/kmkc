import apiClient from "./apiClient";

export const reportsService = {
  async getSummary(params) {
    const { data } = await apiClient.get("/reports/summary", { params });
    return data;
  },
  async generateExport(payload, { skipOverlay = false } = {}) {
    const { data } = await apiClient.post("/reports/export", payload, {
      _skipLoadingOverlay: skipOverlay,
    });
    return data;
  },
  async getReportStatus(reportId, { skipOverlay = true } = {}) {
    const { data } = await apiClient.get(`/reports/${reportId}`, {
      _skipLoadingOverlay: skipOverlay,
    });
    return data;
  },
  async downloadReport(reportId, { skipOverlay = false } = {}) {
    const response = await apiClient.get(`/reports/${reportId}/download`, {
      responseType: "blob",
      _skipLoadingOverlay: skipOverlay,
    });
    return response;
  },
};
