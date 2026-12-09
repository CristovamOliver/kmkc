import apiClient from "./apiClient";

export const MAX_UPLOAD_FILES = 10;
export const MAX_UPLOAD_SIZE_MB = 60;
export const MAX_UPLOAD_SIZE_BYTES = MAX_UPLOAD_SIZE_MB * 1024 * 1024;

export const invoicesService = {
  async getDashboard() {
    const { data } = await apiClient.get("/invoices/dashboard");
    return data;
  },
  async listInvoices(params) {
    const { data } = await apiClient.get("/invoices", { params });
    return data;
  },
  async getInvoiceDetail(invoiceId) {
    const { data } = await apiClient.get(`/invoices/${invoiceId}`);
    return data;
  },
  async parsePreview(file, { skipOverlay = false } = {}) {
    const formData = new FormData();
    formData.append("file", file);
    const { data } = await apiClient.post("/invoices/parse-preview", formData, {
      timeout: 120000,
      _skipLoadingOverlay: skipOverlay,
    });
    return data;
  },
  async uploadInvoice(formData) {
    const { data } = await apiClient.post("/invoices", formData, {
      timeout: 180000,
    });
    return data;
  },
  async uploadInvoicesBatch(formData) {
    const { data } = await apiClient.post("/invoices/batch", formData, {
      timeout: 180000,
    });
    return data;
  },
  async attachFile(invoiceId, file) {
    const formData = new FormData();
    formData.append("file", file);
    const { data } = await apiClient.post(`/invoices/${invoiceId}/files`, formData, {
      timeout: 180000,
    });
    return data;
  },
  async updateInvoice(invoiceId, payload, { skipOverlay = false } = {}) {
    const { data } = await apiClient.patch(`/invoices/${invoiceId}`, payload, {
      _skipLoadingOverlay: skipOverlay,
    });
    return data;
  },
  async updateStatus(invoiceId, { status, reason }) {
    const { data } = await apiClient.patch(`/invoices/${invoiceId}/status`, {
      status,
      reason: reason || null,
    });
    return data;
  },
  async deleteInvoice(invoiceId) {
    const { data } = await apiClient.delete(`/invoices/${invoiceId}`);
    return data;
  },
  async viewPdf(invoiceId) {
    const response = await apiClient.get(`/invoices/${invoiceId}/files/PDF/view`, {
      responseType: "blob",
      timeout: 120000,
      _skipLoadingOverlay: true,
    });
    return response;
  },
  async downloadFile(invoiceId, fileType) {
    const response = await apiClient.get(`/invoices/${invoiceId}/files/${fileType}/download`, {
      responseType: "blob",
    });
    return response;
  },
};
