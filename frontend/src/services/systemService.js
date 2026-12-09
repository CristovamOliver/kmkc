import apiClient from "./apiClient";

export const systemService = {
  async getOverview() {
    const { data } = await apiClient.get("/system/overview");
    return data;
  },
  async getContainerLogs(containerId, tail = 200) {
    const { data } = await apiClient.get(`/system/containers/${containerId}/logs`, {
      params: { tail },
    });
    return data;
  },
};
