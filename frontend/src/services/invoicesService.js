import apiClient from "./apiClient";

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
  async parsePreview(file) {
    const formData = new FormData();
    formData.append("file", file);
    const { data } = await apiClient.post("/invoices/parse-preview", formData);
    return data;
  },
  async uploadInvoice(formData) {
    const { data } = await apiClient.post("/invoices", formData);
    return data;
  },
  async attachFile(invoiceId, file) {
    const formData = new FormData();
    formData.append("file", file);
    const { data } = await apiClient.post(`/invoices/${invoiceId}/files`, formData);
    return data;
  },
  async updateStatus(invoiceId, { status, reason }) {
    const { data } = await apiClient.patch(`/invoices/${invoiceId}/status`, {
      status,
      reason: reason || null,
    });
    return data;
  },
  async downloadFile(invoiceId, fileType) {
    const response = await apiClient.get(`/invoices/${invoiceId}/files/${fileType}/download`, {
      responseType: "blob",
    });
    return response;
  },
};
