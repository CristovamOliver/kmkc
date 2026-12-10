import apiClient from "./apiClient";

export const clientsService = {
  async listClients(params) {
    const { data } = await apiClient.get("/clients", { params });
    return data;
  },
  async listClientOptions() {
    const { data } = await apiClient.get("/clients/options");
    return data;
  },
};
