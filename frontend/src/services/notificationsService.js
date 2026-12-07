import apiClient from "./apiClient";

export const notificationsService = {
  async list(limit = 15) {
    const { data } = await apiClient.get("/notifications", { params: { limit } });
    return data;
  },
  async markRead(id) {
    const { data } = await apiClient.post(`/notifications/${id}/read`);
    return data;
  },
  async markAllRead() {
    const { data } = await apiClient.post("/notifications/read-all");
    return data;
  },
};
