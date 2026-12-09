import apiClient from "./apiClient";

export const authService = {
  async login({ username, password, rememberMe }) {
    const { data } = await apiClient.post("/auth/login", {
      username,
      password,
      remember_me: rememberMe,
    });
    return data;
  },
  async getMe() {
    const { data } = await apiClient.get("/auth/me");
    return data;
  },
  async logout(refreshToken) {
    if (!refreshToken) return;
    await apiClient.post("/auth/logout", { refresh_token: refreshToken });
  },
  async changePassword({ currentPassword, newPassword }) {
    const { data } = await apiClient.post("/auth/change-password", {
      current_password: currentPassword,
      new_password: newPassword,
    });
    return data;
  },
};
