import apiClient from "./apiClient";

export const usersService = {
  async getMetadata() {
    const { data } = await apiClient.get("/users/metadata");
    return data;
  },
  async getSummary() {
    const { data } = await apiClient.get("/users/summary");
    return data;
  },
  async listUsers(params) {
    const { data } = await apiClient.get("/users", { params });
    return data;
  },
  async createUser(payload) {
    const { data } = await apiClient.post("/users", payload);
    return data;
  },
  async updateUser(userId, payload) {
    const { data } = await apiClient.patch(`/users/${userId}`, payload);
    return data;
  },
  async deactivateUser(userId) {
    const { data } = await apiClient.post(`/users/${userId}/deactivate`);
    return data;
  },
};
